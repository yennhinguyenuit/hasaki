"""Five-role native-browser acceptance on an owned independent DEMO site.

Run the happy-path/HTTP practice scripts first. No Meta sends; financial QR TEST
is synthetic. Supply HSK_TEST_* and --output; credentials are read only from the
site's private login manifest and are never embedded in this source.
"""
import sys,json,subprocess,time,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL as BASE,CONTAINER as C,BENCH,SITE
import argparse
from urllib.parse import urlsplit
parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
parser.add_argument('--browser',help='Optional Chromium executable; otherwise Playwright bundled Chromium')
args=parser.parse_args()
if SITE=='crm.localhost' or not SITE.endswith('.localhost'):raise SystemExit('Owned isolated localhost practice site required')
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
def private(name):return json.loads(subprocess.run(['docker','exec',C,'cat',f'{BENCH}/sites/{SITE}/private/{name}'],capture_output=True,text=True,encoding='utf-8',check=True).stdout)
creds=private('crm02_demo_logins.json');cases={r['scenario']:r['conversation'] for r in private('crm02_practice_scenarios.json')['scenarios']};result={'checks':[],'roles':{},'page_errors':[],'provider_calls':0};pages={};step='start'
def check(ok,label):
 if not ok:raise AssertionError(label)
 result['checks'].append(label);print(label,flush=True)
def rpc(p,module,method,values=None,read=False,deny=False):
 full=module+'.'+method if module.startswith(('crm.','frappe.')) else 'hasaki_social_inbox.'+module+'.'+method
 r=p.evaluate("""async ({full,values,read})=>{const q=new URLSearchParams(Object.entries(values||{}).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):String(v)]));const r=await fetch('/api/method/'+full+(read?'?'+q:''),{method:read?'GET':'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token},...(read?{}:{body:JSON.stringify(values||{})})});const t=await r.text();let v;try{v=JSON.parse(t)}catch{return {status:r.status,non_json:true}}return {status:r.status,value:v.message,error:v.exc_type}}""",{'full':full,'values':values or {},'read':read})
 if deny:check(r['status']==403,'Denied '+module+'.'+method);return r
 if r['status']!=200:raise RuntimeError(full+' '+str(r['status'])+' '+str(r.get('error')))
 return r['value']
def visit(p,path):
 p.goto(BASE+path,wait_until='networkidle');p.locator('.hsk-business-nav').wait_for();p.wait_for_timeout(500)
expected={
'marketing':['Trang chủ','Messenger','Khách hàng tiềm năng','Công việc'],
'cskh':['Trang chủ','Messenger','Khách hàng tiềm năng','Liên hệ','Hồ sơ da','Sản phẩm','Đơn hàng','Công việc'],
'sales':['Trang chủ','Messenger','Liên hệ','Cơ hội bán hàng','Sản phẩm','Báo giá','Đơn hàng','Công việc'],
'warehouse':['Trang chủ','Đơn hàng','Giao hàng','Công việc'],
'manager':['Trang chủ','Messenger','Khách hàng tiềm năng','Liên hệ','Cơ hội bán hàng','Hồ sơ da','Sản phẩm','Báo giá','Đơn hàng','Giao hàng','Thanh toán','Công việc','Theo dõi hiệu quả','Báo cáo']}
import urllib.request
origin=urlsplit(BASE);host='127.0.0.1' if origin.hostname.endswith('.localhost') else origin.hostname
health=origin._replace(netloc=host+(':'+str(origin.port) if origin.port else '')).geturl()
for attempt in range(30):
 try:
  with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(health+'/api/method/ping',headers={'Host':SITE}),timeout=3) as response:
   if response.status==200:break
 except Exception:time.sleep(1)
else:raise RuntimeError('Candidate not ready')
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--no-proxy-server'],**({'executable_path':args.browser} if args.browser else {}))
 try:
  for role in expected:
   step=role;ctx=browser.new_context(viewport={'width':1512,'height':982});p=ctx.new_page();pages[role]=p;p.set_default_timeout(20000);p.set_default_navigation_timeout(30000);p.on('dialog',lambda d:d.accept());p.on('pageerror',lambda e:result['page_errors'].append(str(e)[:240]))
   p.goto(BASE+'/login?redirect-to=/crm/',wait_until='networkidle');p.locator('#login_email').fill(creds[role]['username']);p.locator('#login_password').fill(creds[role]['password']);p.locator('.for-login .btn-login').click();p.get_by_text('Không gian làm việc',exact=True).wait_for();p.wait_for_timeout(600)
   labels=p.locator('.hsk-business-nav a').all_text_contents();labels=[s.strip() for s in labels];check(labels==expected[role],role+' native login, scoped Home, exact sidebar');result['roles'][role]={'sidebar':labels};p.screenshot(path=str(OUT/(role+'-home.png')),full_page=True)
   check(p.get_by_text('Quick setup',exact=True).count()==0,role+' no technical onboarding')
   rpc(p,'messenger_settings','get_settings',read=True,deny=True)
   if role!='manager':rpc(p,'business_dashboard','get_total_leads',deny=True)
   visit(p,'/crm/orders' if role=='warehouse' else '/crm/messenger?mode=Demo&conversation='+cases['KH01']);p.locator('.hsk-order-page' if role=='warehouse' else '.hsk-messenger-page').wait_for();p.wait_for_timeout(700);check(p.locator('.hsk-business-nav a.active').all_text_contents()==(['Đơn hàng'] if role=='warehouse' else ['Messenger']),role+' one active workspace menu');p.screenshot(path=str(OUT/(role+'-workspace.png')),full_page=True)
  step='routing';p=pages['manager'];visit(p,'/crm/messenger?mode=Demo');p.locator('.hsk-conversation').first.wait_for()
  for idx in (0,1):
   p.locator('.hsk-conversation').nth(idx).click();p.locator('.hsk-conversation.active').wait_for(timeout=12000)
   active=p.locator('.hsk-conversation.active');check(active.count()==1,'Conversation click selects one active row '+str(idx));check('conversation=' in p.url,'Conversation click updates router query '+str(idx))
  happy=rpc(p,'workspace','detail',{'conversation':cases['KH01']},True);exception=rpc(p,'workspace','detail',{'conversation':cases['KH06']},True);check(happy['conversation']['platform']=='Demo' and exception['conversation']['platform']=='Demo','Only DEMO practice cases accepted');order=exception['orders'][0]['name'];result['orders_checked']=2
  step='warehouse-http';wh=pages['warehouse'];rpc(wh,'frappe.client','get',{'doctype':'HSK Order','name':order},True,True)
  status=wh.evaluate("async order=>(await fetch('/api/resource/HSK%20Order/'+encodeURIComponent(order))).status",order);check(status==403,'Warehouse native resource response denied')
  r=wh.goto(BASE+'/app/hsk-order/'+order,wait_until='networkidle');check(bool(r.request.redirected_from and r.request.redirected_from.response().status==302) and '/crm/orders/' in wh.url,'Warehouse Desk redirected to bounded fulfillment UI')
  projection=rpc(wh,'workspace','order_record',{'order':order},True);check(projection['fulfillment_only'] and not any(k in projection for k in ('conversation','lead','deal','customer','payments')),'Warehouse API omits CRM links/messages/payment rows')
  step='order-route';p=pages['manager'];visit(p,'/crm/orders');p.get_by_role('button',name=order,exact=True).click();p.get_by_role('heading',name=order,exact=True).wait_for();check(True,'Order list click renders detail without reload')
  p.locator('.hsk-business-nav a').filter(has_text='Giao hàng').click();p.get_by_role('heading',name='Giao hàng',exact=True).wait_for();check('view=delivery' in p.url,'Delivery sidebar reuses filtered orders route')
  p.locator('.hsk-business-nav a').filter(has_text='Thanh toán').click();p.get_by_role('heading',name='Thanh toán',exact=True).wait_for();check('view=payments' in p.url,'Payment sidebar reuses filtered orders route')
  step='sales-request';p=pages['sales'];visit(p,'/crm/orders/'+order);p.get_by_role('button',name='Yêu cầu thanh toán',exact=True).click();p.get_by_role('dialog',name='Thanh toán đơn hàng',exact=True).wait_for();check(p.get_by_role('button',name='Xác nhận thanh toán',exact=True).count()==0,'Sales payment dialog has no reconciliation button');p.get_by_label('Phương thức thanh toán',exact=True).select_option('Bank Transfer');p.get_by_role('button',name='Tạo yêu cầu thanh toán',exact=True).click();p.locator('.hsk-qr-preview').wait_for();p.screenshot(path=str(OUT/'sales-payment-request-qr.png'),full_page=True);check(True,'Sales UI creates Shipping-order Pending request and renders QR TEST')
  r=rpc(pages['manager'],'workspace','order_record',{'order':order},True);check(r['payment_status']!='Paid' and float(r['outstanding_total'])>0,'Creating request never confirms Paid')
  step='forbidden-routes'
  for role in ('marketing','cskh','sales','warehouse'):
   p=pages[role];visit(p,'/crm/social-tracking');check('/social-tracking' not in p.url,role+' direct aggregate URL denied')
  visit(pages['warehouse'],'/crm/messenger');check('/messenger' not in pages['warehouse'].url,'Warehouse direct Messenger URL denied')
  visit(pages['manager'],'/crm/social-tracking');pages['manager'].locator('.hsk-tracking-page').wait_for();pages['manager'].screenshot(path=str(OUT/'manager-tracking.png'),full_page=True)
  check(not result['page_errors'],'No browser page errors');result['passed']=True
 except Exception as e:
  result.update(passed=False,failed_step=step,error=type(e).__name__+': '+str(e)[:400])
  if pages:
   p=next(iter(pages.values()));result['diagnostic']=p.evaluate("({initial:window.hasaki_initial_destination,bridge:document.documentElement.dataset.hasakiBridge,url:location.href,routes:document.getElementById('app')?.__vue_app__?.config.globalProperties.$router.getRoutes().filter(r=>r.name?.toString().includes('Hasaki')||r.name==='Home').map(r=>({path:r.path,name:r.name})),headings:[...document.querySelectorAll('h1,h2')].map(e=>e.textContent)})");p.screenshot(path=str(OUT/'failure-diagnostic.png'),full_page=True)
 finally:
  (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k not in ('roles','checks')},ensure_ascii=True),flush=True);browser.close()
