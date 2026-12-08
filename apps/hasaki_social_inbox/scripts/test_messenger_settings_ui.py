
from bench_test_env import BASE_URL, bench_command, bench_init
import json,subprocess,http.client,sys,re,os
from pathlib import Path
import argparse,tempfile
parser=argparse.ArgumentParser(description='Local Messenger Settings UI/gateway tests; never starts a tunnel')
parser.add_argument('--browser',help='Chromium executable; otherwise Playwright default')
parser.add_argument('--output',default=str(Path(tempfile.gettempdir())/'hasaki-messenger-settings-tests'))
args=parser.parse_args()
OUTPUT=Path(args.output);OUTPUT.mkdir(parents=True,exist_ok=True)
from playwright.sync_api import sync_playwright
from urllib.parse import urlencode

def docker_python(code):
 init=bench_init()
 p=subprocess.run(bench_command(),input=init+code+"\nfrappe.db.rollback();frappe.destroy()\n",text=True,capture_output=True,check=True)
 return p.stdout

# Decrypt only in the trusted process; stdout is captured, never displayed or saved.
verify=json.loads(docker_python("from hasaki_social_inbox.messenger_settings import private_config\nprint(json.dumps({'verify':private_config()['verify_token']}))"))['verify']
cases=[]
def local_request(path,method='GET',body=None,headers=None):
 c=http.client.HTTPConnection('127.0.0.1',8787,timeout=20);c.request(method,path,body=body,headers=headers or {'Host':'untrusted.example'})
 r=c.getresponse();result=(r.status,r.read(),dict(r.headers));c.close();return result

challenge='0000987654321'
path='/webhooks/messenger?'+urlencode({'hub.mode':'subscribe','hub.verify_token':verify,'hub.challenge':challenge})
status,body,headers=local_request(path)
assert status==200 and body==challenge.encode() and headers['Content-Type'].startswith('text/plain')
cases.append('actual encrypted token: exact plaintext challenge through loopback gateway and fixed site Host')
bad='/webhooks/messenger?'+urlencode({'hub.mode':'subscribe','hub.verify_token':'wrong-token','hub.challenge':'1'})
assert local_request(bad)[0]==403;cases.append('wrong verify token rejected')
for path in ('/','/crm','/app','/hasaki-messenger-settings','/api/method/hasaki_social_inbox.messenger_settings.reveal_verify_token','/api/resource/User','/assets/frappe','/private/site_config.json'):
 assert local_request(path)[0]==404
cases.append('CRM/settings/RPC/resources/assets/private files blocked on actual gateway')
assert local_request('/webhooks/messenger','POST',b'{}',{'Content-Type':'application/json'})[0]==403
cases.append('unsigned POST rejected before upstream')

def session(user):
 code='''
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid
 self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Settings Test','user_type':'System User'})
 self.insert_session_record()
with patch.object(Session,'start',start):s=Session(user=USER,resume=False,user_type='System User')
frappe.db.commit()
print(json.dumps({'sid':s.sid}))
'''.replace('USER',repr(user))
 return json.loads(docker_python(code))['sid']

owned=[]
try:
 with sync_playwright() as pw:
  exe=Path(args.browser) if args.browser else None
  browser=pw.chromium.launch(headless=True,**({'executable_path':str(exe)} if exe else {}))
  base=BASE_URL
  sid=session('Administrator');owned.append(sid)
  ctx=browser.new_context();ctx.add_cookies([{'name':'sid','value':sid,'url':base,'httpOnly':True},{'name':'user_id','value':'Administrator','url':base}])
  page=ctx.new_page();page.set_default_timeout(20000)
  js_errors=[];page.on('pageerror',lambda e:js_errors.append(str(e)))
  response=page.goto(base+'/hasaki-messenger-settings',wait_until='networkidle')
  assert response.status==200 and 'no-store' in response.headers.get('cache-control','')
  page.get_by_role('heading',name='Messenger Settings',exact=True).wait_for()
  for label in ('Page ID','App ID','App Secret','Page Access Token'):
   assert page.get_by_label(label,exact=True).count()==1
  assert page.get_by_label('App Secret',exact=True).input_value()=='' and page.get_by_label('Page Access Token',exact=True).input_value()==''
  cases.append('Settings UI renders protected fields, empty secret inputs and no-store headers')
  with page.expect_response(lambda r:r.url.endswith('.reveal_verify_token')) as capture:
   page.get_by_role('button',name='Lấy Verify Token',exact=True).click()
  revealed=capture.value
  assert revealed.status==200 and 'no-store' in revealed.headers.get('cache-control','')
  assert page.get_by_label('Verify Token',exact=True).input_value()==verify
  assert page.get_by_label('Verify Token',exact=True).get_attribute('type')=='password'
  page.get_by_role('button',name='Ẩn token',exact=True).click()
  assert page.get_by_label('Verify Token',exact=True).count()==0
  cases.append('admin can reveal token by POST; response no-store; masked token can be hidden')
  denied=page.evaluate("async()=> (await fetch('/api/method/hasaki_social_inbox.messenger_settings.reveal_verify_token',{cache:'no-store'})).status")
  assert denied==403
  cases.append('GET cannot reveal verify token')
  page.goto(base+'/hasaki-messenger',wait_until='networkidle')
  page.get_by_role('link',name='Messenger Settings',exact=True).wait_for()
  cases.append('Messenger exposes Settings link for administrator')
  sid2=session('tuvan@hasaki.example');owned.append(sid2)
  staff=browser.new_context();staff.add_cookies([{'name':'sid','value':sid2,'url':base,'httpOnly':True}])
  staff_page=staff.new_page()
  r=staff_page.goto(base+'/hasaki-messenger-settings',wait_until='domcontentloaded');assert r.status==403
  status=staff_page.evaluate("async()=> (await fetch('/api/method/hasaki_social_inbox.messenger_settings.get_settings',{cache:'no-store'})).status")
  assert status==403
  cases.append('Sales User cannot access Settings page or settings API')
  assert not js_errors,js_errors
  browser.close()
except Exception as exc:
 # Playwright transport errors can contain Cookie headers. Do not print them.
 print('LOCAL_TEST_FAILED',type(exc).__name__,'completed_cases',len(cases))
 raise SystemExit(1) from None
finally:
 code='''
for sid in SIDS:
 frappe.db.delete('Sessions',{'sid':sid});frappe.cache.hdel('session',sid);frappe.cache.hdel('last_db_session_update',sid)
frappe.db.commit()
print('EPHEMERAL_SETTINGS_SESSIONS_REMOVED')
'''.replace('SIDS',repr(owned))
 print(docker_python(code).strip())
result={'passed':len(cases),'cases':cases,'tunnel_lifecycle_modified_by_suite':False,'external_callback_test':'Separate test_public_messenger_callback suite'}
(OUTPUT/'local_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
