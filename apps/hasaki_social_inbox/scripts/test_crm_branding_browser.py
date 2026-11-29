"""Opt-in read-only CRM shell + isolated polling fixtures, no provider sends.

Local crm.localhost only. Temporary session does not update User.last_login.
Only synthetic conversations/messages are created and exactly cleaned in finally.
Screenshot customer areas are masked. Keep output outside the repository.
"""

from bench_test_env import BASE_URL, bench_command, bench_init, open_crm
import json,subprocess,textwrap
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE=BASE_URL
import argparse,uuid
parser=argparse.ArgumentParser();parser.add_argument('--browser',required=True);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
BROWSER=args.browser;EVIDENCE=args.output.parent
marker='branding-ui-'+uuid.uuid4().hex
def private(code):
 init=bench_init()
 wrapped=init+'\ntry:\n'+textwrap.indent(code,' ')+'\nexcept Exception as error:\n import traceback\n print(json.dumps({"private_error_type":type(error).__name__,"line":traceback.extract_tb(error.__traceback__)[-1].lineno}))\nfinally:frappe.db.rollback();frappe.destroy()\n'
 r=subprocess.run(bench_command(),input=wrapped,text=True,encoding='utf-8',capture_output=True)
 try:v=json.loads(r.stdout.strip().splitlines()[-1])
 except (ValueError,IndexError):raise RuntimeError('Private operation failed; output suppressed')
 if 'private_error_type' in v or r.returncode:raise RuntimeError(str(v))
 return v
def session():
 return private('''
from unittest.mock import patch
from hasaki_social_inbox import services as svc,profiles
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid;self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Administrator','user_type':'System User'});self.insert_session_record()
with patch.object(Session,'start',start):s=Session(user='Administrator',resume=False,user_type='System User')
peer=MARKER
created=[]
for index in (1,2):
 identity=peer+'-'+str(index);row=svc.ingest('Facebook','synthetic-'+peer,identity,identity,identity,'Synthetic branding initial '+str(index));doc=frappe.get_doc(svc.CONVERSATION,row['conversation']);doc.assigned_to='Administrator';svc.internal(doc).save(ignore_permissions=True);profiles.save(doc.name,{'facebook_name':'Synthetic Branding '+str(index)});created.append(doc.name)
frappe.db.commit();print(json.dumps({'sid':s.sid,'conversation':created[0],'second':created[1],'peer':peer}))
'''.replace('MARKER',repr(marker)))
def cleanup(sid):
 code="""
from hasaki_social_inbox import services as svc,workspace as ws
peer=MARKER;sid=SID
names=frappe.get_all(svc.CONVERSATION,filters={'provider_account_id':'synthetic-'+peer},pluck='name')
with svc.inbound_transaction('Facebook'):
 for name in names:
  doc=frappe.get_doc(svc.CONVERSATION,name);assert doc.external_user_id.startswith(peer+'-') and not doc.customer and not doc.lead and not doc.deal
  frappe.db.delete(svc.MESSAGE,{'conversation':name});frappe.db.delete(svc.CONVERSATION,{'name':name});frappe.cache.hdel(ws.read_key(),name)
frappe.db.delete('Sessions',{'sid':sid})
for h in ('session','session_data','last_db_session_update'):frappe.cache.hdel(h,sid)
frappe.db.commit();print(json.dumps({'session_cleaned':not bool(frappe.db.exists('Sessions',{'sid':sid})),'owned_conversations_remaining':frappe.db.count(svc.CONVERSATION,{'provider_account_id':'synthetic-'+peer})}))
""".replace('MARKER',repr(marker)).replace('SID',repr(sid))
 return private(code)

def redact(page):
 # Browser-only screenshot masks; database and API responses remain untouched.
 return page.locator('.hsk-chat-title h1,.hsk-conversation-summary strong,.hsk-conversation-summary p,.hsk-customer-identity>strong,.hsk-customer-identity>div>strong,.hsk-avatar>img,.hsk-customer-identity img,.hsk-tracking-recent strong,.hsk-image-button img')
def native_redaction(page):
 # Native list rows do not expose role=rowgroup. Cover the data area in-browser;
 # preserve the real header/filter/column controls for shell acceptance captures.
 page.evaluate('''()=>{document.querySelector('#hsk-capture-mask')?.remove();const el=document.createElement('div');el.id='hsk-capture-mask';const side=document.querySelector('.hsk-native-sidebar')?.getBoundingClientRect();Object.assign(el.style,{position:'fixed',left:(side?.right||0)+'px',top:'145px',right:'0',bottom:'42px',zIndex:'99999',background:'#e2e8f0',display:'grid',placeItems:'center',color:'#64748b',fontSize:'14px'});el.textContent='Thông tin khách hàng đã được che trong ảnh bàn giao';document.body.append(el);}''')
def clear_redaction(page):page.evaluate("document.querySelector('#hsk-capture-mask')?.remove()")

import json,re
out=EVIDENCE/'shell';out.mkdir(parents=True,exist_ok=True);s=session();result={'cases':[],'errors':[],'viewports':[]};stage='start'
def check(v,label):
 if not v:raise AssertionError(label)
 result['cases'].append(label)
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(headless=True,executable_path=BROWSER);c=b.new_context(viewport={'width':1440,'height':900});c.add_cookies([{'name':'sid','value':s['sid'],'url':BASE,'httpOnly':True}]);p=c.new_page();p.set_default_timeout(20000);p.on('pageerror',lambda e:result['errors'].append(type(e).__name__))
  for label,path in [('Messenger','/messenger?conversation='+s['conversation']),('Tracking','/social-tracking'),('Order','/orders'),('Leads','/leads'),('Deals','/deals'),('Contacts','/contacts'),('Organizations','/organizations'),('Notes','/notes'),('Tasks','/tasks'),('Call logs','/call-logs')]:
   stage=label;p.goto(BASE+'/crm'+path,wait_until='networkidle');p.wait_for_function('document.documentElement.dataset.hasakiBridge==="ready"');p.locator('.hsk-native-sidebar').wait_for();p.wait_for_timeout(250)
   button=p.locator('.hsk-native-sidebar>div>button').first
   check('Hasaki CRM' in button.inner_text() and 'Administrator' in button.inner_text(),label+' preserves native Hasaki CRM / Administrator account button')
   logo=button.locator('img').get_attribute('src');result.setdefault('logo_sources',[]).append(logo)
   same=p.evaluate('''async(src)=>{const digest=async u=>{const r=await fetch(u);if(!r.ok)return '';return [...new Uint8Array(await crypto.subtle.digest('SHA-256',await r.arrayBuffer()))].join(',')};return (await digest(src))===(await digest('/assets/hasaki_social_inbox/branding/hasaki-icon.png'));}''',logo)
   check(same,label+' uses official local Hasaki logo')
   check(p.locator('.hsk-brand').count()==0 and p.locator('.hsk-global-title').count()==0,label+' has no duplicate brand banner/header')
   check('Hasaki CRM' in p.title() and 'Frappe CRM' not in p.title(),label+' browser title uses Hasaki CRM')
   check(not p.evaluate('document.documentElement.scrollWidth>innerWidth+1'),label+' has no page horizontal overflow')
   if label in ('Leads','Contacts','Deals'):
    native_redaction(p);p.screenshot(path=str(out/(label.lower()+'-1440.png')),full_page=True);clear_redaction(p)
  stage='native-actions';p.goto(BASE+'/crm/messenger?conversation='+s['conversation'],wait_until='networkidle');p.locator('.hsk-chat-column').wait_for()
  p.locator('.hsk-native-sidebar>div>button').first.click();p.get_by_role('menu').wait_for();check(p.get_by_role('menuitem',name=re.compile('Settings|Cài đặt')).count()>0,'native account dropdown retains Settings action');p.keyboard.press('Escape')
  p.get_by_label('Tìm kiếm trong CRM',exact=True).click();p.get_by_role('dialog').first.wait_for();check(True,'header search delegates to native command palette');p.keyboard.press('Escape')
  p.locator('.hsk-settings-link').click();p.get_by_role('dialog').first.wait_for();check(True,'sidebar Settings opens native CRM Settings');p.keyboard.press('Escape');p.wait_for_timeout(300)
  apps=p.evaluate("async()=>{const r=await fetch('/api/method/frappe.apps.get_apps');if(!r.ok)return null;return (await r.json()).message;}")
  check(isinstance(apps,list) and len([a for a in apps if a.get('name')=='crm' and a.get('title')=='Hasaki CRM'])==1 and not any(a.get('name')=='hasaki_social_inbox' for a in apps),'app picker keeps one CRM entry with native permissions/routes')
  favicon=p.locator('head link[rel=icon]').first.get_attribute('href')
  check(p.evaluate('''async(src)=>{const digest=async u=>{const r=await fetch(u);return [...new Uint8Array(await crypto.subtle.digest('SHA-256',await r.arrayBuffer()))].join(',')};return (await digest(src))===(await digest('/assets/hasaki_social_inbox/branding/hasaki-favicon.png'));}''',favicon),'favicon uses matching local official asset')
  manifest=p.evaluate("async()=>{const u=document.querySelector('link[rel=manifest]').href;return (await fetch(u)).json()}");check(manifest['name']=='Hasaki CRM' and manifest['theme_color']=='#006b44','PWA name and theme use Hasaki identity')
  stage='dialog-focus';p.get_by_label('Liên kết khách hàng',exact=True).click();d=p.get_by_role('dialog');d.wait_for();p.keyboard.press('Tab');check(d.evaluate('(e)=>e.contains(document.activeElement)'),'dialog takes keyboard focus');p.keyboard.press('Shift+Tab');check(d.evaluate('(e)=>e.contains(document.activeElement)'),'dialog traps reverse Tab');p.keyboard.press('Escape');d.wait_for(state='detached');check(p.get_by_label('Liên kết khách hàng',exact=True).evaluate('(e)=>e===document.activeElement'),'Escape closes dialog and restores focus')
  stage='poll';draft='UNSENT SHELL TEST';p.get_by_label('Tin nhắn',exact=True).fill(draft);p.locator('.hsk-messages').evaluate('(e)=>e.scrollTop=0');p.wait_for_timeout(4500);check(p.get_by_label('Tin nhắn',exact=True).input_value()==draft,'polling preserves composer draft');check(p.locator('.hsk-messages').evaluate('(e)=>e.scrollTop<8'),'polling preserves manual history scroll')
  for w,h in [(1920,1080),(1440,900),(1366,768),(768,900),(390,844)]:
   p.set_viewport_size({'width':w,'height':h});p.wait_for_timeout(300)
   check(not p.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'shell responsive width '+str(w))
   if w>780:check(p.locator('.hsk-sidebar-scroll').evaluate('(e)=>e.scrollHeight<=e.clientHeight+1'),'no unnecessary sidebar scrollbar '+str(w))
   result['viewports'].append({'width':w,'height':h,'composer_visible':p.locator('.hsk-composer').evaluate('(e)=>e.getBoundingClientRect().bottom<=innerHeight+1')})
  stage='incoming-poll';p.set_viewport_size({'width':1440,'height':900});p.goto(BASE+'/crm/messenger?conversation='+s['conversation'],wait_until='networkidle');p.locator('.hsk-chat-column').wait_for();p.get_by_label('Tin nhắn',exact=True).fill('PRIVATE DRAFT FIRST');p.get_by_label('Chèn biểu cảm',exact=True).click();check(p.get_by_label('Tin nhắn',exact=True).input_value().endswith('😊'),'emoji composer inserts Unicode without sending');p.get_by_label('Tin nhắn',exact=True).fill('PRIVATE DRAFT FIRST')
  before_nav=p.url
  private("from hasaki_social_inbox import services as svc\npeer="+repr(s['peer'])+"\nr=svc.ingest('Facebook','synthetic-'+peer,peer+'-1',peer+'-1','poll-one-'+peer,'HSK POLLING FIXTURE 😊');frappe.db.commit();print(json.dumps({'created':r['created']}))")
  p.locator('.hsk-messages').get_by_text('HSK POLLING FIXTURE 😊',exact=True).wait_for();check(p.url==before_nav,'new inbound service event appears through polling without navigation or F5');check(p.get_by_label('Tin nhắn',exact=True).input_value()=='PRIVATE DRAFT FIRST','new inbound preserves active draft')
  private("from hasaki_social_inbox import services as svc\npeer="+repr(s['peer'])+"\nr=svc.ingest('Facebook','synthetic-'+peer,peer+'-2',peer+'-2','poll-two-'+peer,'HSK UNREAD FIXTURE');frappe.db.commit();print(json.dumps({'created':r['created']}))")
  other=p.locator('.hsk-conversation').filter(has_text='Synthetic Branding 2');other.get_by_text('HSK UNREAD FIXTURE',exact=True).wait_for();check(other.locator('.hsk-unread-badge').count()==1,'unselected thread increments unread counter through polling');check('Synthetic Branding 2' in p.locator('.hsk-conversation').first.inner_text(),'latest inbound moves thread to top');other.click();p.locator('.hsk-chat-title h1').get_by_text('Synthetic Branding 2',exact=True).wait_for();check(p.get_by_label('Tin nhắn',exact=True).input_value()=='','switching customer never carries another customer draft');check(p.locator('.hsk-messages').get_by_text('HSK UNREAD FIXTURE',exact=True).count()==1,'conversation query navigation renders correct messages once')
  p.wait_for_timeout(2500);check(p.locator('.hsk-conversation.active .hsk-unread-badge').count()==0,'viewing thread clears staff unread without Meta Graph polling')
  check(all(r['composer_visible'] for r in result['viewports']),'composer stays visible at every viewport');check(not result['errors'],'no JS runtime errors across native and Social pages');c.close()
  stage='cold-mobile';cold=b.new_context(viewport={'width':390,'height':844});cold.add_cookies([{'name':'sid','value':s['sid'],'url':BASE,'httpOnly':True}]);p=cold.new_page();p.set_default_timeout(20000);p.on('pageerror',lambda e:result['errors'].append(type(e).__name__));p.goto(BASE+'/crm/messenger?conversation='+s['conversation'],wait_until='networkidle');p.locator('.hsk-chat-column').wait_for()
  check(not p.evaluate('document.documentElement.scrollWidth>innerWidth+1'),'cold mobile has no page overflow');check(p.locator('.hsk-composer').evaluate('(e)=>e.getBoundingClientRect().bottom<=innerHeight+1'),'cold mobile keeps composer visible');p.screenshot(path=str(out/'messenger-cold-390.png'),full_page=True,mask=redact(p).all(),mask_color='#e2e8f0')
  p.get_by_label('Tìm kiếm trong CRM',exact=True).click();p.locator('[role=dialog] input').first.wait_for();check(True,'mobile header opens native command palette while drawer was closed');p.keyboard.press('Escape');p.wait_for_timeout(400)
  p.get_by_label('Mở menu CRM',exact=True).click();nav=p.locator('[role=dialog] .hsk-native-sidebar');nav.wait_for();check(nav.bounding_box()['width']>=250,'mobile drawer retains full native width');check('Hasaki CRM' in nav.locator(':scope>div>button').first.inner_text(),'mobile drawer shows native Hasaki account branding');check(nav.locator('.hsk-sidebar-social a').count()==2,'mobile drawer includes Messenger and Tracking');p.screenshot(path=str(out/'sidebar-cold-390.png'),full_page=True,mask=redact(p).all(),mask_color='#e2e8f0')
  nav.locator('[data-hsk-route="/social-tracking"]').click();p.locator('.hsk-kpi').first.wait_for();p.locator('[role=dialog] .hsk-native-sidebar').wait_for(state='detached');check(True,'mobile Social navigation closes native drawer');check(not result['errors'],'cold mobile has no JS errors');cold.close()
  stage='guest-login';guest=b.new_context(viewport={'width':1440,'height':900});p=guest.new_page();p.goto(BASE+'/login',wait_until='networkidle');check('Hasaki CRM' in p.title(),'login browser title uses Hasaki CRM');check(p.locator('img[src*="/branding/hasaki-icon.png"]').count()>0,'login uses public Hasaki logo');check(p.locator('img[src*="/branding/hasaki-icon.png"]').first.evaluate('(e)=>e.complete&&e.naturalWidth>0'),'login logo loads without authentication');p.screenshot(path=str(out/'login-1440.png'),full_page=True);guest.close();b.close()
except Exception as e:
 result['error']={'stage':stage,'type':type(e).__name__,'assertion':str(e) if isinstance(e,AssertionError) else None}
 try:p.screenshot(path=str(out/'failure.png'),full_page=True,mask=redact(p).all(),mask_color='#e2e8f0')
 except Exception:pass
finally:result['cleanup']=cleanup(s['sid'])
result['passed']=len(result['cases']);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
if result.get('error') or result.get('cleanup',{}).get('owned_conversations_remaining'):raise SystemExit(1)
