"""Credential-free provider health, keyed by the current token's digest.

Only Meta numeric error fields and debug_token metadata affect sending. Cached
errors never apply to a replacement token. No token or provider body is logged.
"""
import hashlib,time
import frappe

MESSAGES={
 'page_token_required':'Token đang lưu không phải Page Access Token. Dùng mục Kết nối Page Token dài hạn trong Cài đặt Messenger.',
 'token_identity_mismatch':'Token chưa khớp App hoặc Facebook Page đã cấu hình. Kiểm tra kết nối trước khi gửi.',
 'token_data_access_expired':'Quyền truy cập dữ liệu Meta đã hết hạn. Cần cấp lại quyền trong Cài đặt Messenger.',
 'provider_api_blocked':'Meta đang chặn truy cập API của App/tài khoản. Kiểm tra Alerts và Required actions trong Meta Developers; chưa có bằng chứng token hết hạn.',
 'token_expired':'Page Access Token đã hết hạn. Cập nhật token mới trong Cài đặt Messenger.',
 'token_invalid':'Page Access Token không còn hợp lệ. Kiểm tra và kết nối lại trong Cài đặt Messenger.',
 'provider_permission_denied':'Meta từ chối quyền gửi tin. Kiểm tra quyền pages_messaging và quyền trên Page.',
 'provider_http_rejected':'Meta từ chối yêu cầu gửi. Kiểm tra kết nối Messenger trước khi thử lại.',
 'delivery_unknown':'Chưa xác nhận được kết quả gửi. Kiểm tra lịch sử trước khi gửi lại.'}

def cache_key(cfg):
    return 'hasaki-token-health:'+hashlib.sha256((frappe.local.site+'\0'+str(cfg.get('access_token',''))).encode()).hexdigest()

def failure(cfg):
    cached=frappe.cache.get_value(cache_key(cfg),expires=True)
    if cached in ('token_expired','token_invalid'):return cached
    check=cfg.get('last_capability_check') or {}
    if check.get('api_access_blocked'):return 'provider_api_blocked'
    if check.get('token_valid') is True and check.get('token_type') not in (None,'PAGE'):return 'page_token_required'
    if any(check.get(field) is False for field in ('token_app_matches','page_identity_matches','token_page_matches')):return 'token_identity_mismatch'
    data_expires=check.get('data_access_expires_at')
    if isinstance(data_expires,int) and data_expires>0 and data_expires<=time.time():return 'token_data_access_expired'
    expires=check.get('expires_at')
    if isinstance(expires,int) and expires>0 and expires<=time.time():return 'token_expired'
    if check and check.get('token_valid') is False:return 'token_invalid'
    return None

def classify_response(response,cfg):
    try:
        body=response.json();error=body.get('error') or {}
        code=error.get('code');subcode=error.get('error_subcode')
    except (ValueError,TypeError,AttributeError):code=subcode=None
    if code==190:
        category='token_expired' if subcode==463 else 'token_invalid'
        frappe.cache.set_value(cache_key(cfg),category,expires_in_sec=3600)
        return category
    if code==200 and subcode==5258005:return 'provider_api_blocked'
    if code in (10,200):return 'provider_permission_denied'
    return 'provider_http_rejected'

def sending_error(cfg):
    code=failure(cfg)
    return {'code':code,'message':MESSAGES[code]} if code else None
