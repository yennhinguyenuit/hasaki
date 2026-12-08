"""Admin-only read operations. Never returns provider bodies or credentials."""
import re
import time
from urllib.parse import urlsplit
import requests
import frappe
from hasaki_social_inbox.messenger_settings import require_admin, guarded, private_config, read_storage, write_storage, no_store, invalid

REQUIRED = ('pages_messaging', 'pages_manage_metadata')
FIELDS = ('messages','message_echoes','message_deliveries','message_reads','message_edits','message_reactions','messaging_postbacks','messaging_referrals')


def read_graph(cfg, path, bearer, params=None):
    try:
        response=requests.get('https://graph.facebook.com/'+cfg['graph_version']+'/'+path,
            headers={'Authorization':'Bearer '+bearer},params=params or {},timeout=(5,15),allow_redirects=False)
        version=response.headers.get('facebook-api-version','')
        value=response.json()
        if 200<=response.status_code<300 and isinstance(value,dict) and not value.get('error'):
            return value, {'ok':True,'api_version':version}
        error=value.get('error',{}) if isinstance(value,dict) else {}
        return {}, {'ok':False,'http_status':response.status_code,'error_code':error.get('code') if isinstance(error.get('code'),int) else None,
            'error_subcode':error.get('error_subcode') if isinstance(error.get('error_subcode'),int) else None}
    except (requests.RequestException,ValueError,TypeError,AttributeError):
        return {}, {'ok':False,'code':'provider_unavailable'}


@frappe.whitelist(methods=['POST'])
@guarded
def check_capabilities():
    require_admin();no_store()
    cfg=private_config()
    if not all(cfg.get(k) for k in ('account_id','app_id','access_token','app_secret','graph_version')):
        return invalid('Lưu đầy đủ cấu hình trước khi kiểm tra quyền Meta.')
    if not re.fullmatch(r'v[0-9]+\.[0-9]+',cfg['graph_version']):
        return invalid('API version không hợp lệ.')
    identity,identity_status=read_graph(cfg,'me',cfg['access_token'],{'fields':'id'})
    # Meta's documented debug_token GET requires input_token. It is constructed
    # in memory only; neither request URLs nor provider error strings are logged.
    debug,debug_status=read_graph(cfg,'debug_token',cfg['app_id']+'|'+cfg['app_secret'],{'input_token':cfg['access_token']})
    data=debug.get('data') or {}
    scopes=data.get('scopes',[]) if isinstance(data.get('scopes',[]),list) else []
    granular={x.get('scope'):x.get('target_ids') for x in data.get('granular_scopes',[]) if isinstance(x,dict)}
    permissions={scope:scope in scopes and (not granular.get(scope) or cfg['account_id'] in [str(x) for x in granular[scope]]) for scope in REQUIRED+('leads_retrieval',)}
    if not debug_status['ok']:permissions={scope:None for scope in permissions}
    page,page_status=read_graph(cfg,cfg['account_id']+'/subscribed_apps',cfg['access_token'],{'fields':'id,subscribed_fields','limit':100})
    apps=[x for x in page.get('data',[]) if isinstance(x,dict) and str(x.get('id'))==cfg['app_id']]
    subscribed=apps[0].get('subscribed_fields',[]) if apps else []
    app,app_status=read_graph(cfg,cfg['app_id']+'/subscriptions',cfg['app_id']+'|'+cfg['app_secret'])
    subscriptions=[x for x in app.get('data',[]) if isinstance(x,dict) and x.get('object')=='page']
    app_fields={x.get('name'):x.get('version') for subscription in subscriptions for x in subscription.get('fields',[]) if isinstance(x,dict)}
    from frappe.utils import now
    result={'checked_at':now(),'graph_version':cfg['graph_version'],'page_identity_matches':str(identity.get('id'))==cfg['account_id'] if identity_status['ok'] else None,
        'token_valid':data.get('is_valid') is True if debug_status['ok'] else False if debug_status.get('error_code')==190 else None,
        'api_access_blocked':debug_status.get('error_code')==200 and debug_status.get('error_subcode')==5258005,
        'token_app_matches':str(data.get('app_id'))==cfg['app_id'] if debug_status['ok'] else None,
        'token_page_matches':str(data.get('profile_id',''))==cfg['account_id'] if data.get('profile_id') else None,
        'token_type':data.get('type') if data.get('type') in ('PAGE','USER','SYSTEM_USER','APP') else 'unknown',
        'expires_at':data.get('expires_at') if isinstance(data.get('expires_at'),int) else None,
        'data_access_expires_at':data.get('data_access_expires_at') if isinstance(data.get('data_access_expires_at'),int) else None,
        'granted_scopes':sorted(x for x in scopes if isinstance(x,str) and re.fullmatch(r'[a-z_]+',x)),
        'token_expired':bool(data.get('expires_at') and data['expires_at']<=time.time()),
        'data_access_expired':bool(data.get('data_access_expires_at') and data['data_access_expires_at']<=time.time()),
        'permissions':permissions,'page_app_subscribed':bool(apps) if page_status['ok'] else None,
        'subscribed_page_fields':sorted(subscribed),
        'subscribed_app_fields':sorted(app_fields),
        'missing_page_fields':[f for f in FIELDS if f not in subscribed] if page_status['ok'] else None,
        'app_subscription_active':any(x.get('active') is True for x in subscriptions),
        'missing_app_fields':[f for f in FIELDS if f not in app_fields],
        'app_field_versions':{f:app_fields.get(f) for f in FIELDS},
        'webhook_versions_match':all(app_fields.get(f)==cfg['graph_version'] for f in FIELDS),
        'callback_matches':any(x.get('callback_url')==cfg.get('public_callback_url') for x in subscriptions) if cfg.get('public_callback_url') else None,
        'requests':{'identity':identity_status,'debug_token':debug_status,'page_subscriptions':page_status,'app_subscriptions':app_status},
        'message_sent':False,'subscription_modified':False,
        'lead_form_import_enabled':False,'app_review_verified':False}
    result['ready']=bool(result['page_identity_matches'] and result['token_valid'] and result['token_app_matches'] and result['token_type']=='PAGE' and result['token_page_matches'] is not False and not result['token_expired'] and not result['data_access_expired'] and
        all(permissions[x] for x in REQUIRED) and result['page_app_subscribed'] and not result['missing_page_fields'] and
        result['app_subscription_active'] and not result['missing_app_fields'] and result['callback_matches'] and result['webhook_versions_match'])
    with frappe.cache.lock('hasaki-messenger-settings',timeout=15,blocking_timeout=5):
        saved=read_storage();saved['last_capability_check']=result;write_storage(saved)
    return result


def set_callback_url(url):
    require_admin()
    parsed=urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or not parsed.hostname.endswith('.trycloudflare.com') or parsed.username or parsed.password or parsed.port not in (None,443) or parsed.query or parsed.fragment or parsed.path!='/webhooks/messenger':
        raise ValueError('Invalid one-path Messenger callback')
    with frappe.cache.lock('hasaki-messenger-settings',timeout=15,blocking_timeout=5):
        data=read_storage();data['public_callback_url']=url;write_storage(data)
    return {'callback_registered_locally':True,'published_to_meta':False}
