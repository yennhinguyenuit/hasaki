"""Opt-in local browser scope check, exact unlinked fixture cleanup.
No real provider send, no CRM masters, no credentials or last_login changes.
Requires Playwright and a browser. Keep output/screenshots outside source.
"""

from bench_test_env import BASE_URL, bench_command, bench_init, open_crm
import json,subprocess,textwrap,re
from pathlib import Path
from playwright.sync_api import sync_playwright
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--browser',required=True);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
BASE=BASE_URL;BROWSER=args.browser
OUT=args.output.parent;OUT.mkdir(exist_ok=True,parents=True)
def private(code):
 source=bench_init()
 wrapped=source+'\ntry:\n'+textwrap.indent(code,' ')+'\nexcept Exception as e:\n print(json.dumps({"error_type":type(e).__name__}))\nfinally:frappe.db.rollback();frappe.destroy()\n'
 r=subprocess.run(bench_command(),input=wrapped,text=True,encoding='utf-8',capture_output=True)
 try:v=json.loads(r.stdout.strip().splitlines()[-1])
 except (ValueError,IndexError):raise RuntimeError('Private operation failed, output suppressed')
 if r.returncode or v.get('error_type'):raise RuntimeError('Private operation failed, output suppressed')
 return v
s=private('''
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
from hasaki_social_inbox import services as s
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid;self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Administrator','user_type':'System User'});self.insert_session_record()
with patch.object(Session,'start',start):session=Session(user='Administrator',resume=False,user_type='System User')
peer='tracking-browser-'+frappe.generate_hash(length=16);r=s.ingest('Facebook','synthetic-'+peer,peer,peer,peer,'Synthetic unlinked inbound');frappe.db.commit()
print(json.dumps({'sid':session.sid,'conversation':r['conversation'],'peer':peer}))
''')
result={'cases':[],'errors':[]};stage='start'
def check(ok,label):
 if not ok:raise AssertionError(label)
 result['cases'].append(label)
def masks(p):return p.locator('.hsk-avatar,.hsk-chat-title h1,.hsk-conversation-summary strong,.hsk-conversation-summary p,.hsk-customer-identity,.hsk-tracking-recent strong,.hsk-image-button img')
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(headless=True,executable_path=BROWSER);c=b.new_context(viewport={'width':1440,'height':900});c.add_cookies([{'name':'sid','value':s['sid'],'url':BASE,'httpOnly':True}]);p=c.new_page();p.set_default_timeout(20000);p.on('pageerror',lambda e:result['errors'].append(type(e).__name__))
  stage='unlinked-messenger';p.goto(BASE+'/crm/messenger?conversation='+s['conversation'],wait_until='networkidle');p.locator('.hsk-messages').get_by_text('Synthetic unlinked inbound',exact=True).wait_for();check(True,'unlinked customer inbound visible without CRM master')
  check(p.locator('.hsk-customer-panel a[href*="/leads/"]').count()==0 and p.locator('.hsk-customer-panel a[href*="/deals/"]').count()==0,'unlinked conversation does not require Lead Deal links')
  stage='tracking';p.goto(BASE+'/crm/social-tracking',wait_until='networkidle');p.get_by_label('Phạm vi dữ liệu Tracking',exact=True).wait_for();check('không phải thống kê toàn bộ' in p.get_by_label('Phạm vi dữ liệu Tracking',exact=True).inner_text(),'Tracking states webhook subset, not whole Page')
  check('Standard Access' in p.get_by_label('Phạm vi dữ liệu Tracking',exact=True).inner_text(),'Tracking discloses possible Meta access restriction');check(p.locator('.hsk-kpi').count()==9,'nine approved main KPI cards preserved')
  p.get_by_label('Bộ lọc Tracking',exact=True).click();check(len(p.get_by_label(re.compile('^Dữ liệu')).locator('option').all())==3,'business TEST Demo scopes preserved')
  for scope in ('business','test'):
   p.get_by_label(re.compile('^Dữ liệu')).select_option(scope)
   with p.expect_response(lambda r:r.url.find('tracking.dashboard')>=0) as response:p.get_by_role('button',name='Áp dụng',exact=True).click()
   data=response.value.json()['message'];check(data['period']['scope']==scope,'Tracking applies '+scope+' scope')
   check(data['data_scope']['includes_unlinked_customers'] and not data['data_scope']['all_page_customers_verified'],'scope notice metadata remains truthful for '+scope)
   if scope=='business':check(data['current']['unlinked_conversations']>=1,'business statistics include unlinked browser fixture')
  p.get_by_label(re.compile('^Trạng thái')).select_option('New')
  with p.expect_response(lambda r:'tracking.dashboard' in r.url) as response:p.get_by_role('button',name='Áp dụng',exact=True).click()
  check(response.value.status==200,'status filter works after scope changes')
  for w,h in [(1920,1080),(1440,900),(1366,768),(390,844)]:
   p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(400);check(not p.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'no page overflow at '+str(w));p.screenshot(path=str(OUT/('tracking-scope-'+str(w)+'.png')),full_page=True,mask=masks(p).all(),mask_color='#e2e8f0')
  stage='settings';p.set_viewport_size({'width':1440,'height':900});p.goto(BASE+'/hasaki-messenger-settings',wait_until='networkidle');p.get_by_label('Phạm vi dữ liệu Messenger',exact=True).wait_for();check('Standard Access' in p.get_by_label('Phạm vi dữ liệu Messenger',exact=True).inner_text(),'Settings discloses current data limitations')
  check(p.locator('input[type=password]').count()>=3,'Settings keeps credential inputs protected');p.screenshot(path=str(OUT/'settings-scope-1440.png'),full_page=True,mask=p.locator('section:has-text("Scope đã cấp")').all(),mask_color='#e2e8f0')
  check(not result['errors'],'no JavaScript runtime errors');c.close();b.close()
except Exception as e:result['failure']={'stage':stage,'type':type(e).__name__,'assertion':str(e) if isinstance(e,AssertionError) else None}
finally:
 result['cleanup']=private('''
from hasaki_social_inbox import services as s,workspace as ws
key=KEY;peer=PEER;sid=SID
if frappe.db.exists(s.CONVERSATION,key):
 doc=frappe.get_doc(s.CONVERSATION,key);assert doc.provider_account_id=='synthetic-'+peer and not(doc.customer or doc.lead or doc.deal)
 with s.inbound_transaction('Facebook'):
  for name in frappe.get_all(s.MESSAGE,filters={'conversation':key},pluck='name'):frappe.delete_doc(s.MESSAGE,name,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
  frappe.delete_doc(s.CONVERSATION,key,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
frappe.cache.hdel(ws.read_key(),key);frappe.db.delete('Sessions',{'sid':sid})
for h in ('session','session_data','last_db_session_update'):frappe.cache.hdel(h,sid)
frappe.db.commit();print(json.dumps({'owned_conversations_remaining':frappe.db.count(s.CONVERSATION,{'name':key}),'session_removed':not bool(frappe.db.exists('Sessions',{'sid':sid}))}))
'''.replace('KEY',repr(s['conversation'])).replace('PEER',repr(s['peer'])).replace('SID',repr(s['sid'])))
result['passed']=len(result['cases']);args.output.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
if result.get('failure'):raise SystemExit(1)
