"""Browser test against the installed App with precisely owned local fixtures.

No provider config changes, no Meta send and no media download. Deletes only the
synthetic Page/peer and ephemeral browser session created by this run.
"""
import argparse
import json
import subprocess
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument('--browser',required=True)
parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args()
marker='ui-messenger-events-'+uuid.uuid4().hex

def docker(code):
    init="import os,json,frappe\nos.chdir('/home/frappe/frappe-bench/sites');frappe.init(site='crm.localhost');frappe.connect();frappe.set_user('Administrator')\n"
    result=subprocess.run(['docker','exec','-i','-w','/home/frappe/frappe-bench','crm-frappe-1','env/bin/python','-'],input=init+code+"\nfrappe.db.rollback();frappe.destroy()\n",text=True,encoding='utf-8',capture_output=True)
    if result.returncode:
        raise RuntimeError('Local fixture operation failed; sensitive output suppressed')
    return json.loads(result.stdout)

fixture=None;cases=[];error=None;step='fixture';diagnostic={}
try:
    fixture=docker('''
from hasaki_social_inbox import messenger_events as m,services as s
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
import time
marker=MARKER;account='test-'+marker;ts=int(time.time()*1000)
assert not frappe.db.exists(s.CONVERSATION,s.key('Facebook',account,marker))
def event(k,v,offset=0,page=False):
 return dict(sender={'id':account if page else marker},recipient={'id':marker if page else account},timestamp=ts+offset,**{k:v})
m.record_event(account,event('message',{'mid':'incoming','text':'Original <img src=x onerror=alert(1)>','attachments':[{'type':'image','payload':{'url':'https://scontent.synthetic.fbcdn.net/test-image.png'}}]}))
for mid,offset in [('sent',10),('delivered',20),('read',30)]:
 m.record_event(account,event('message',{'mid':mid,'text':'Fixture '+mid,'is_echo':True},offset,page=True))
m.record_event(account,event('delivery',{'mids':['delivered']},100))
# Read only the earliest outgoing timestamp, leaving later statuses independent.
m.record_event(account,event('delivery',{'mids':['read']},101))
read=m.message_by_mid(m.conversation(account,marker),'read');m.status(read,'Read',ts+102)
m.record_event(account,event('message_edit',{'mid':'incoming','text':'Edited synthetic content','num_edit':1},200))
m.record_event(account,event('reaction',{'mid':'incoming','action':'react','emoji':'👍'},201))
m.record_event(account,event('referral',{'source':'ADS','type':'OPEN_THREAD','ad_id':'123'},202))
m.record_event(account,event('postback',{'payload':'button-fixture'},203))
m.record_event(account,event('response_feedback',{'mid':'read','feedback':'Good response'},204))
doc=m.conversation(account,marker);s.internal(doc).assigned_to='tuvan@hasaki.example';s.internal(doc).save(ignore_permissions=True)
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid
 self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Synthetic UI Test','user_type':'System User'})
 self.insert_session_record()
with patch.object(Session,'start',start):session=Session(user='tuvan@hasaki.example',resume=False,user_type='System User')
frappe.db.commit()
print(json.dumps({'sid':session.sid,'conversation':doc.name,'account':account,'peer':marker}))
'''.replace('MARKER',repr(marker)))
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,executable_path=args.browser)
        base='http://crm.localhost:8000'
        context=browser.new_context()
        context.add_cookies([{'name':'sid','value':fixture['sid'],'url':base,'httpOnly':True}])
        page=context.new_page();page.set_default_timeout(20000)
        errors=[];requests=[]
        page.on('pageerror',lambda err:errors.append(type(err).__name__))
        page.on('request',lambda req:requests.append(req.url))
        step='page_render'
        page.goto(base+'/hasaki-messenger',wait_until='networkidle')
        page.get_by_role('heading',name='Messenger',exact=True).wait_for()
        step='switch_live'
        page.locator('.toolbar select').first.select_option('Live')
        page.get_by_role('button',name='Tìm / làm mới',exact=True).wait_for(state='visible')
        page.wait_for_function("!document.querySelector('.toolbar button').disabled")
        step='search_peer'
        page.get_by_label('Tìm mã khách',exact=True).fill(marker)
        page.get_by_role('button',name='Tìm / làm mới',exact=True).click()
        step='open_conversation'
        page.locator('button.conversation').filter(has_text=marker).click()
        step='edited_content'
        page.get_by_text('Edited synthetic content',exact=True).wait_for()
        cases.append('installed Messenger UI displays latest edit and edit marker')
        assert page.get_by_text('Đã chỉnh sửa · 1',exact=True).count()==1
        assert page.locator('.messages').get_by_text('Customer: 👍',exact=True).count()==1
        cases.append('customer reaction displayed')
        content=page.locator('.messages').inner_text()
        for status in ('Đã nhận','Đã gửi','Đã chuyển đến','Đã đọc'):
            assert status in content
        cases.append('received/sent/delivered/read labels displayed on actual message history')
        link=page.get_by_role('link',name='Mở tệp đính kèm trên Meta',exact=True)
        assert link.count()==1 and link.get_attribute('rel')=='noopener noreferrer' and link.get_attribute('referrerpolicy')=='no-referrer'
        assert link.get_attribute('href')=='https://scontent.synthetic.fbcdn.net/test-image.png'
        assert not any('scontent.synthetic' in url for url in requests)
        cases.append('attachment link is explicit, safe and never automatically downloaded')
        assert 'Nguồn: ADS' in page.locator('article').inner_text()
        assert 'Khách đã chọn nút tương tác' in page.locator('article').inner_text()
        cases.append('referral and button interaction displayed separately from messages')
        assert 'Phản hồi: Good response' in page.locator('.messages').inner_text()
        cases.append('documented response feedback displayed on outgoing message')
        assert not errors
        cases.append('no browser JavaScript errors')
        browser.close()
except Exception as exc:
    error=type(exc).__name__
    try:
        diagnostic={'alert_count':page.locator('[role=alert]').count(),'javascript_errors':errors}
    except Exception:
        pass
finally:
    cleanup=docker('''
from hasaki_social_inbox import services as s,messenger_events as m
marker=MARKER;account='test-'+marker
owned=frappe.get_all(s.CONVERSATION,filters={'platform':'Facebook','provider_account_id':account,'external_user_id':marker},pluck='name')
for c in owned:
 for mid in frappe.get_all(s.MESSAGE,filters={'conversation':c},pluck='name'):
  frappe.delete_doc(s.MESSAGE,mid,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
for eid in frappe.get_all(m.EVENT,filters={'provider_account_id':account},pluck='name'):
 frappe.delete_doc(m.EVENT,eid,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
for c in owned:frappe.delete_doc(s.CONVERSATION,c,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
for sid in SIDS:
 frappe.db.delete('Sessions',{'sid':sid});frappe.cache.hdel('session',sid);frappe.cache.hdel('last_db_session_update',sid)
frappe.db.commit()
print(json.dumps({'fixtures_removed':True,'remaining_events':frappe.db.count(m.EVENT,{'provider_account_id':account}),'remaining_conversations':frappe.db.count(s.CONVERSATION,{'provider_account_id':account})}))
'''.replace('MARKER',repr(marker)).replace('SIDS',repr([fixture['sid']] if fixture else [])))
result={'passed':error is None,'cases':cases,'error_type':error,'failed_step':step if error else None,'diagnostic':diagnostic,'cleanup':cleanup,'provider_called':False}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
if error:raise SystemExit(1)
