"""Admin-initiated User-token exchange; temporary User tokens are never stored."""
import re,time
import frappe
from frappe.utils import now
from frappe.utils.password import encrypt
from hasaki_social_inbox.messenger_settings import require_admin,guarded,private_config,read_storage,write_storage,no_store,invalid
from hasaki_social_inbox.meta_checks import read_graph


@frappe.whitelist(methods=['POST'])
@guarded
def connect_long_lived(user_access_token):
    require_admin();no_store()
    if not isinstance(user_access_token,str) or not re.fullmatch(r'[A-Za-z0-9._-]{20,8192}',user_access_token):return invalid('Nhập User Access Token mới, không dùng Page Token ở bước này.')
    cfg=private_config()
    if not all(cfg.get(k) for k in ('account_id','app_id','app_secret','graph_version')):return invalid('Lưu Page ID, App ID, App Secret và phiên bản Graph API trước.')
    bearer=cfg['app_id']+'|'+cfg['app_secret']
    debug,check=read_graph(cfg,'debug_token',bearer,{'input_token':user_access_token});data=debug.get('data') or {}
    if not check['ok'] or data.get('is_valid') is not True or data.get('type')!='USER' or str(data.get('app_id'))!=cfg['app_id']:
        return invalid('Cần User Access Token hợp lệ của đúng App. Token Page hiện tại không thể dùng thay cho User Token.')
    scopes=data.get('scopes') or []
    if not all(p in scopes for p in ('pages_show_list','pages_messaging','pages_manage_metadata')):return invalid('User Token cần pages_show_list, pages_messaging và pages_manage_metadata cho Page đã chọn.')
    exchange,check=read_graph(cfg,'oauth/access_token',bearer,{'grant_type':'fb_exchange_token','client_id':cfg['app_id'],'client_secret':cfg['app_secret'],'fb_exchange_token':user_access_token})
    long_user=exchange.get('access_token') if check['ok'] else None
    if not isinstance(long_user,str):return invalid('Meta chưa đổi được User Token. Tạo lại User Token và kiểm tra quyền trên Page.')
    pages,check=read_graph(cfg,'me/accounts',long_user,{'fields':'id,access_token,tasks','limit':100})
    match=next((p for p in pages.get('data',[]) if str(p.get('id'))==cfg['account_id']),None) if check['ok'] else None
    page_token=match.get('access_token') if match else None
    if not isinstance(page_token,str):return invalid('User Token không quản lý Page đã cấu hình. Kiểm tra vai trò/Page access trong Meta.')
    debug,check=read_graph(cfg,'debug_token',bearer,{'input_token':page_token});page=debug.get('data') or {}
    identity,status=read_graph(cfg,'me',page_token,{'fields':'id'})
    if not check['ok'] or page.get('is_valid') is not True or page.get('type')!='PAGE' or str(page.get('app_id'))!=cfg['app_id'] or str(identity.get('id'))!=cfg['account_id'] or not status['ok']:
        return invalid('Token Page mới chưa qua kiểm tra danh tính. Cấu hình hiện tại được giữ nguyên.')
    if not all(scope in (page.get('scopes') or []) for scope in ('pages_messaging','pages_manage_metadata')):return invalid('Token Page mới thiếu quyền Messenger cần thiết. Cấu hình hiện tại được giữ nguyên.')
    expires=page.get('expires_at')
    if not isinstance(expires,int) or expires<0 or (expires>0 and expires<time.time()+7*86400):return invalid('Meta vẫn trả token ngắn hạn. Kiểm tra lại quy trình cấp User Token và quyền Page; chưa thay token hiện tại.')
    granular={x.get('scope'):x.get('target_ids') for x in page.get('granular_scopes',[]) if isinstance(x,dict)}
    if any(granular.get(scope) and cfg['account_id'] not in [str(x) for x in granular[scope]] for scope in ('pages_messaging','pages_manage_metadata')):return invalid('Quyền của token mới chưa áp dụng cho Page đã cấu hình.')
    if page.get('data_access_expires_at') and page['data_access_expires_at']<=time.time():return invalid('Quyền truy cập dữ liệu của token mới đã hết hạn.')
    with frappe.cache.lock('hasaki-messenger-settings',timeout=15,blocking_timeout=5):
        saved=read_storage()
        if (saved.get('account_id'),saved.get('app_id'),saved.get('updated_at'))!=(cfg['account_id'],cfg['app_id'],cfg.get('updated_at')):return invalid('Cấu hình vừa thay đổi. Tải lại trước khi kết nối.')
        saved['access_token_encrypted']=encrypt(page_token);saved['updated_at']=now()
        saved.pop('last_capability_check',None);saved.pop('last_connection_check',None)
        saved['token_lifecycle']={'checked_at':now(),'type':'PAGE','expires_at':expires,
            'data_access_expires_at':page.get('data_access_expires_at'),'long_lived':True}
        write_storage(saved)
    return {'ok':True,'long_lived':True,'expires_at':expires,'data_access_expires_at':page.get('data_access_expires_at'),
        'message_sent':False,'verify_token_changed':False,'user_token_stored':False}
