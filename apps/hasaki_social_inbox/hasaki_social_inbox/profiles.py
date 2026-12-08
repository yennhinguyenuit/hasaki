"""Opted-in Messenger profile metadata, never a CRM identity auto-match.

One signed Comment on the existing conversation persists the minimal profile and
staff alias without changing shared schemas. Redis bounds Graph reads to once a
day (failure cooldown one hour), keyed to the token so credential changes retry.
"""
import json,re,time
from html import escape,unescape
import requests
import frappe
from hasaki_social_inbox import services as s,commerce as c
from hasaki_social_inbox.adapters import config
from hasaki_social_inbox.provider_health import failure,cache_key,classify_response
from hasaki_social_inbox.messenger_events import media_url


def record_name(conversation):return 'hsk-profile-'+s.key(conversation)[:48]


def load(conversation):
    name=record_name(conversation)
    if not frappe.db.exists('Comment',name):return {}
    row=frappe.get_doc('Comment',name)
    if (row.reference_doctype,row.reference_name,row.subject)!=('HSK Social Conversation',conversation,'HSK Messenger Profile'):
        return {}
    try:
        match=re.fullmatch(r'<pre>(.*?)</pre>',row.content,re.S);value=json.loads(unescape(match.group(1)));sig=value.pop('signature')
        if value.get('conversation')!=conversation or not __import__('hmac').compare_digest(sig,c.signature(value,0)):return {}
        return value
    except (ValueError,KeyError,AttributeError,TypeError):return {}


def save(conversation,value):
    fields=('facebook_name','first_name','last_name','avatar','manual_name')
    previous=load(conversation)
    clean={f:value.get(f) or '' for f in fields};clean['conversation']=conversation
    if all(clean.get(f)==previous.get(f) for f in fields):return
    clean['signature']=c.signature(clean,0)
    name=record_name(conversation);content='<pre>'+escape(json.dumps(clean,ensure_ascii=False,sort_keys=True))+'</pre>'
    if frappe.db.exists('Comment',name):
        row=frappe.get_doc('Comment',name)
        if row.reference_doctype!='HSK Social Conversation' or row.reference_name!=conversation:frappe.throw('Profile record conflict')
        row.content=content;row.save(ignore_permissions=True)
    else:
        row=frappe.get_doc({'doctype':'Comment','name':name,'comment_type':'Comment','subject':'HSK Messenger Profile',
            'reference_doctype':'HSK Social Conversation','reference_name':conversation,'content':content})
        row.flags.name_set=True;row.insert(ignore_permissions=True)
    from hasaki_social_inbox.messenger_intake import sync_profile
    sync_profile(conversation)


def status_key(conversation,cfg):return 'hsk-profile-status:'+s.key(conversation,cache_key(cfg))


def status(conversation):
    cfg=config('Facebook');problem=failure(cfg)
    if problem:return problem
    value=frappe.cache.get_value(status_key(conversation,cfg),expires=True) or {}
    return value.get('status','not_loaded')


def schedule(doc,after_commit=False):
    if doc.platform!='Facebook' or not re.fullmatch(r'\d{1,40}',str(doc.external_user_id or '')):return False
    cfg=config('Facebook')
    if not cfg.get('enabled') or not cfg.get('access_token') or failure(cfg) or str(cfg.get('account_id'))!=doc.provider_account_id:return False
    key=status_key(doc.name,cfg)
    with frappe.cache.lock(key+'-schedule',timeout=5,blocking_timeout=2):
        if frappe.cache.get_value(key,expires=True):return False
        frappe.cache.set_value(key,{'status':'queued'},expires_in_sec=300)
        frappe.enqueue('hasaki_social_inbox.profiles.refresh_job',conversation=doc.name,enqueue_after_commit=after_commit,queue='short')
    return True


def on_conversation_insert(doc,method=None):schedule(doc,after_commit=True)


def refresh_job(conversation):
    old=frappe.session.user
    try:
        frappe.set_user('Administrator');refresh(conversation)
    finally:frappe.set_user(old)


def clean_name(value):
    return re.sub(r'[\x00-\x1f<>]','',value).strip()[:150] if isinstance(value,str) else ''


@frappe.whitelist(methods=['POST'])
def refresh(conversation,force=0):
    doc=s.get_conversation('Facebook',conversation)
    if doc.platform!='Facebook':c.fail('Profile lookup requires Messenger')
    cfg=config('Facebook');problem=failure(cfg);key=status_key(doc.name,cfg)
    if str(cfg.get('account_id'))!=doc.provider_account_id:frappe.throw('Provider account mismatch',frappe.PermissionError)
    result={'status':problem or 'unavailable','profile':load(doc.name),'message_sent':False}
    previous=frappe.cache.get_value(key,expires=True)
    force_due=str(force) in ('1','True','true') and time.time()-float((previous or {}).get('checked_at',0))>=60
    if previous and previous.get('status') not in ('queued',) and not force_due:
        result['status']=previous['status'];return result
    if not problem and cfg.get('enabled') and cfg.get('access_token'):
        try:
            response=requests.get('https://graph.facebook.com/'+cfg['graph_version']+'/'+str(doc.external_user_id),
                headers={'Authorization':'Bearer '+cfg['access_token']},params={'fields':'name,first_name,last_name,profile_pic'},timeout=(5,15),allow_redirects=False)
            if 200<=response.status_code<300:
                data=response.json()
                if data.get('id') and str(data['id'])!=doc.external_user_id:raise ValueError()
                first=clean_name(data.get('first_name'));last=clean_name(data.get('last_name'));name=clean_name(data.get('name')) or ' '.join(filter(None,(first,last)))
                if name:
                    result['profile'].update({'facebook_name':name,'first_name':first,'last_name':last,'avatar':media_url(data.get('profile_pic'))})
                    with frappe.cache.lock('hsk-profile-write-'+doc.name,timeout=20,blocking_timeout=5):
                        # A fresh manual label always takes precedence over a late Graph reply.
                        result['profile']['manual_name']=load(doc.name).get('manual_name','');save(doc.name,result['profile'])
                    result['status']='available'
            else:
                result['status']=classify_response(response,cfg)
                try:result['meta_error_code']=response.json().get('error',{}).get('code')
                except (ValueError,AttributeError):pass
        except (requests.RequestException,ValueError,TypeError,AttributeError):result['status']='provider_unavailable'
    frappe.cache.set_value(key,{'status':result['status'],'checked_at':time.time()},expires_in_sec=86400 if result['status']=='available' else 3600)
    return result


@frappe.whitelist(methods=['POST'])
def set_label(conversation,label):
    doc=s.get_conversation('Facebook',conversation)
    if not isinstance(label,str) or len(label)>150:c.fail('Display label must be at most 150 characters')
    with frappe.cache.lock('hsk-profile-write-'+doc.name,timeout=20,blocking_timeout=5):
        value=load(doc.name);value['manual_name']=clean_name(label);save(doc.name,value)
    return {'ok':True,'crm_customer_changed':False}
