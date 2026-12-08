"""Opt-in local signed HTTP to Tracking, exact synthetic-peer cleanup.

No Graph calls, master-data seeding, token writes or Meta role impersonation.
Synthetic PSIDs deliberately are nonnumeric so profile lookup cannot run.
"""
import hashlib,hmac,json,time,uuid
from unittest.mock import patch
import requests,frappe
from frappe.utils import now_datetime
from hasaki_social_inbox import services as s,messenger_events as m,workspace as ws,tracking as t
from hasaki_social_inbox.adapters import configured

def run():
    assert frappe.local.site=='crm.localhost' or frappe.conf.get('hasaki_handoff_demo_site') in (True, 1)
    cfg=configured('Facebook');account=str(cfg['account_id']);peer='tracking-http-'+uuid.uuid4().hex
    key=s.key('Facebook',account,peer);ts=int(time.time()*1000);owned=set();cases=[]
    assert not frappe.db.exists(s.CONVERSATION,key)
    masters={dt:frappe.db.count(dt) for dt in ('Contact','CRM Lead','CRM Deal','HSK Order','HSK Payment')}
    events=[{'sender':{'id':peer},'recipient':{'id':account},'timestamp':ts+i,
             'message':{'mid':peer+'-'+str(i),'text':'Synthetic unlinked tracking '+str(i)}} for i in range(2)]
    owned={m.digest([account,'messaging',None,event]) for event in events}
    raw=json.dumps({'object':'page','entry':[{'id':account,'messaging':events}]},separators=(',',':')).encode()
    signature='sha256='+hmac.new(cfg['app_secret'].encode(),raw,hashlib.sha256).hexdigest()
    def post(sig=signature):
        return requests.post('http://127.0.0.1:'+str(frappe.conf.get('webserver_port') or 8000)+'/api/method/hasaki_social_inbox.webhooks.messenger',data=raw,
            headers={'Host':frappe.local.site,'Content-Type':'application/json','X-Hub-Signature-256':sig},timeout=30)
    def check(ok,name):
        if not ok:raise AssertionError(name)
        cases.append(name)
    frappe.db.rollback()
    try:
        response=post();check(response.status_code==200 and response.content==b'EVENT_RECEIVED','signed HTTP envelope returns raw acknowledgement')
        frappe.db.rollback();doc=frappe.get_doc(s.CONVERSATION,key)
        check(not doc.customer and not doc.lead and not doc.deal,'conversation saved without Contact Lead Deal')
        check(doc.provider_account_id==account and doc.external_user_id==peer,'Page and PSID form the conversation identity')
        check(frappe.db.count(s.MESSAGE,{'conversation':key,'direction':'Inbound','delivery_status':'Received'})==2,'both inbound messages persisted')
        check(key in {r.name for r in ws.visible_conversations('Live')},'native permission query includes unlinked Live thread')
        today=str(now_datetime().date())
        with patch.object(ws,'visible_conversations',return_value=[frappe._dict(doc.as_dict())]):
            data=t.dashboard(today,today)
            check(data['current']['conversations']==1 and data['current']['received']==2 and data['current']['unlinked_conversations']==1,'Tracking counts unlinked thread and its two messages')
            check(data['current']['interactions']==2 and data['current']['leads']==0 and data['current']['deals']==0,'interactions independent of CRM links')
            check(data['customer_stages']['new']==1,'unlinked unanswered customer has new stage')
            check(t.dashboard(today,today,scope='test')['current']['conversations']==0,'unlinked real-format webhook is business not TEST')
        frappe.db.rollback();check(post().status_code==200,'signed replay acknowledged')
        frappe.db.rollback();check(frappe.db.count(s.MESSAGE,{'conversation':key})==2 and frappe.db.count(s.CONVERSATION,{'name':key})==1,'replay duplicates neither messages nor thread')
        check(post('sha256'+'='+'0'*64).status_code==403,'incorrect signature rejected')
        frappe.db.rollback();check(masters=={dt:frappe.db.count(dt) for dt in masters},'no Contact Lead Deal Order or Payment created')
        return {'passed':len(cases),'cases':cases,'graph_calls':0,'token_changed':False,'real_facebook_roles_tested':False,'cleanup':'finally exact peer and event hashes'}
    finally:
        frappe.db.rollback()
        with s.inbound_transaction('Facebook'):
            for name in frappe.get_all(s.MESSAGE,filters={'conversation':key},pluck='name'):
                frappe.delete_doc(s.MESSAGE,name,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
            for name in owned:
                if frappe.db.exists(m.EVENT,name):frappe.delete_doc(m.EVENT,name,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
            if frappe.db.exists(s.CONVERSATION,key):frappe.delete_doc(s.CONVERSATION,key,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
