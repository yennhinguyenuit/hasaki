"""Configured secret stays in memory. Synthetic loopback events, no Graph send.

Tracks exact event hashes and a run-owned peer for finally cleanup. Never
temporarily replaces active provider config, credentials or subscriptions.
"""
import hashlib
import hmac
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
import frappe
import requests
from hasaki_social_inbox import messenger_events as m, services as s
from hasaki_social_inbox.adapters import configured


def run():
    if frappe.local.site!='crm.localhost' and frappe.conf.get('hasaki_handoff_demo_site') not in (True,1):
        frappe.throw('Local HTTP tests only')
    cfg=configured('Facebook')
    account=str(cfg['account_id']);peer='signed-http-'+uuid.uuid4().hex;ts=int(time.time()*1000)
    ckey=s.key('Facebook',account,peer)
    assert not frappe.db.exists(s.CONVERSATION,ckey)
    owned_events=set();cases=[]
    # This suite runs INSIDE Docker; Windows loopback gateway is tested by the
    # separate public/gateway suites, without exposing another listener.
    site=frappe.local.site
    base='http://127.0.0.1:'+str(frappe.conf.get('webserver_port') or 8000)+'/api/method/hasaki_social_inbox.webhooks.messenger'
    def event(k,v,offset=0,page=False):
        return dict(sender={'id':account if page else peer},recipient={'id':peer if page else account},timestamp=ts+offset,**{k:v})
    def body(events,changes=None):
        for value in events:owned_events.add(m.digest([account,'messaging',None,value]))
        for value in changes or []:owned_events.add(m.digest([account,'changes',value['field'],value['value']]))
        return json.dumps({'object':'page','entry':[{'id':account,'messaging':events,'changes':changes or []}]},ensure_ascii=False,separators=(',',':')).encode()
    def post(raw,signature=None):
        sig='sha256='+hmac.new(cfg['app_secret'].encode(),raw,hashlib.sha256).hexdigest()
        return requests.post(base,data=raw,headers={'Content-Type':'application/json','X-Hub-Signature-256':signature or sig,'Host':site},timeout=30)
    def check(value,name):
        if not value:raise AssertionError(name)
        cases.append(name)
    def reload():frappe.db.rollback()
    frappe.db.rollback()
    try:
        first=body([event('read',{'watermark':ts+500},500),event('message_edit',{'mid':'incoming','text':'Edited fixture','num_edit':2},200),event('reaction',{'mid':'incoming','action':'react','emoji':'👍'},300),event('response_feedback',{'mid':'outgoing','feedback':'Good response'},400)])
        check(post(first).status_code==200,'signed out-of-order receipt/edit/reaction/feedback accepted')
        reload();check(not frappe.db.exists(s.CONVERSATION,ckey),'non-message events do not create conversation/Lead/message')
        raw=body([event('message',{'mid':'incoming','text':'Original fixture','attachments':[{'type':'file','payload':{'url':'https://scontent.synthetic.fbcdn.net/file.pdf'}}]}),event('message',{'mid':'outgoing','text':'Echo fixture','is_echo':True},10,page=True)])
        with ThreadPoolExecutor(max_workers=4) as pool:
            responses=list(pool.map(lambda _:post(raw),range(4)))
        check(all(r.status_code==200 and r.content==b'EVENT_RECEIVED' for r in responses),'four concurrent signed replays return HTTP 200 plaintext')
        reload();doc=m.conversation(account,peer)
        check(frappe.db.count(s.MESSAGE,{'conversation':ckey})==2,'concurrent replay produces one inbound and one outbound')
        incoming=m.message_by_mid(doc,'incoming');outgoing=m.message_by_mid(doc,'outgoing')
        check(incoming.message_content=='Original fixture' and incoming.edited_content=='Edited fixture','original preserved and pending edit replayed')
        check('👍' in incoming.reactions_json and 'file.pdf' in incoming.attachments_json,'attachment and pending reaction applied')
        check(outgoing.delivery_status=='Read' and 'Good response' in outgoing.feedback_json,'read watermark and feedback replayed on echo')
        reload()  # Release for_update inspection locks before the next HTTP call.
        raw=body([event('delivery',{'mids':['outgoing'],'watermark':ts+50},600),event('postback',{'payload':'demo-button'},700),event('referral',{'source':'ADS','type':'OPEN_THREAD','ref':'synthetic-campaign'},800),event('reaction',{'mid':'incoming','action':'unreact'},900)],changes=[{'field':'leadgen','value':{'page_id':account,'leadgen_id':'123','form_id':'456','fixture_run':peer}},{'field':'feed','value':{'private_data':'discard','fixture_run':peer}}])
        check(post(raw).status_code==200,'delivery/postback/referral/Lead Form/unsupported Page changes acknowledged')
        reload();doc=m.conversation(account,peer)
        check(m.message_by_mid(doc,'outgoing').delivery_status=='Read','late delivery does not downgrade read')
        check(json.loads(m.message_by_mid(doc,'incoming').reactions_json)['Customer']['action']=='unreact','reaction removal applied')
        check(frappe.db.count(s.MESSAGE,{'conversation':ckey})==2 and bool(doc.last_postback_json) and bool(doc.last_referral_json),'buttons/referrals/unknown changes do not become extra messages')
        check(post(raw,'sha256='+'0'*64).status_code==403,'invalid POST signature rejected at actual backend')
        check(post(raw+b' ','sha256='+hmac.new(cfg['app_secret'].encode(),raw,hashlib.sha256).hexdigest()).status_code==403,'tampered raw bytes rejected')
        return {'passed':len(cases),'cases':cases,'fixture_cleanup':'finally exact peer and event hashes','provider_config_changed':False,'graph_send_called':False}
    finally:
        frappe.db.rollback()
        with s.inbound_transaction('Facebook'):
            for mid in frappe.get_all(s.MESSAGE,filters={'conversation':ckey},pluck='name'):
                frappe.delete_doc(s.MESSAGE,mid,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
            for eid in owned_events:
                if frappe.db.exists(m.EVENT,eid):
                    frappe.delete_doc(m.EVENT,eid,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
            if frappe.db.exists(s.CONVERSATION,ckey):
                frappe.delete_doc(s.CONVERSATION,ckey,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
