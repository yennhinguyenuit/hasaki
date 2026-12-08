"""Optional Page post snapshots; never treats Messenger reactions as Page likes."""
import re
import frappe
from hasaki_social_inbox import services as s
from hasaki_social_inbox.messenger_settings import require_admin,private_config,read_storage,guarded
from hasaki_social_inbox.provider_health import sending_error
from hasaki_social_inbox.meta_checks import read_graph


def key(cfg):return 'hsk-page-engagement:'+s.key(cfg.get('app_id'),cfg.get('account_id'))


def cached():
    fallback={'available':False,'reason':'Not Available · Chưa đồng bộ Page engagement','reach':None,'impressions':None}
    try:
        cfg={k:v for k,v in read_storage().items() if k in ('app_id','account_id')}
        return frappe.cache.get_value(key(cfg),expires=True) or fallback
    except Exception:return fallback


@frappe.whitelist(methods=['POST'])
@guarded
def refresh():
    from hasaki_social_inbox import social_roles
    if social_roles.enabled(): social_roles.require_tracking()
    else: require_admin()
    cfg=private_config();cache_key=key(cfg)
    with frappe.cache.lock(cache_key+'-lock',timeout=30,blocking_timeout=2):
        previous=frappe.cache.get_value(cache_key,expires=True)
        if previous:return previous
        capability=cfg.get('last_capability_check') or {}
        if sending_error(cfg) or 'pages_read_engagement' not in capability.get('granted_scopes',[]):
            result={'available':False,'reason':'Not Available · Chưa xác minh pages_read_engagement','reach':None,'impressions':None}
        else:
            value,status=read_graph(cfg,cfg['account_id']+'/published_posts',cfg['access_token'],{'fields':'id,created_time,permalink_url,reactions.limit(0).summary(true),comments.limit(0).summary(true),shares','limit':10})
            if not status['ok']:
                result={'available':False,'reason':'Not Available · Meta chưa cho phép đọc Page posts','error_code':status.get('error_code'),'reach':None,'impressions':None}
            else:
                posts=[]
                for item in value.get('data',[]):
                    if not isinstance(item,dict) or not re.fullmatch(r'\d+_\d+',str(item.get('id',''))):continue
                    counts={k:((item.get(k) or {}).get('summary') or {}).get('total_count') for k in ('reactions','comments')}
                    counts['shares']=(item.get('shares') or {}).get('count',0)
                    if any(not isinstance(v,int) or v<0 for v in counts.values()):continue
                    posts.append({'id':item['id'],'created_time':str(item.get('created_time',''))[:40],**counts})
                result={'available':True,'posts':sorted(posts,key=lambda p:p['reactions']+p['comments']+p['shares'],reverse=True),'sample_size':len(posts),'sample_limit':10,'has_more':bool(value.get('paging',{}).get('next')),'reach':None,'impressions':None,'checked_at':str(frappe.utils.now_datetime()),'definition':'Lifetime snapshot của tối đa 10 bài mới nhất; không phải tổng Page hoặc tăng trưởng trong kỳ.'}
        frappe.cache.set_value(cache_key,result,expires_in_sec=900)
        return result
