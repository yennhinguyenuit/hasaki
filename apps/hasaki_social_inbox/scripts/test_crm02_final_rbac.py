"""Full rendered navigation + direct-denial browser audit on an owned DEMO site.

Five separate native login sessions; one additional manager->warehouse logout
cycle reuses cookies/storage. No Meta/SMTP messages. Artifacts remain --output.
"""
import argparse,json,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL as BASE,CONTAINER,BENCH,SITE
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--browser');a=p.parse_args()
if SITE=='crm.localhost':raise RuntimeError('Independent candidate only')
out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
creds=json.loads(subprocess.check_output(['docker','exec',CONTAINER,'cat',f'{BENCH}/sites/{SITE}/private/crm02_demo_logins.json'],text=True,encoding='utf8'))
expected={
'marketing':['Trang chủ','Messenger','Khách hàng tiềm năng','Công việc'],
'cskh':['Trang chủ','Messenger','Khách hàng tiềm năng','Liên hệ','Hồ sơ da','Sản phẩm','Đơn hàng','Công việc'],
'sales':['Trang chủ','Messenger','Liên hệ','Cơ hội bán hàng','Sản phẩm','Báo giá','Đơn hàng','Công việc'],
'warehouse':['Trang chủ','Đơn hàng','Giao hàng','Công việc'],
'manager':['Trang chủ','Messenger','Khách hàng tiềm năng','Liên hệ','Cơ hội bán hàng','Hồ sơ da','Sản phẩm','Báo giá','Đơn hàng','Giao hàng','Thanh toán','Công việc','Theo dõi hiệu quả','Báo cáo']}
result={'checks':[],'roles':{},'errors':[],'live_tested':False};pages={}
def check(value,label):
 if not value:raise AssertionError(label)
 result['checks'].append(label);print(label,flush=True)
def rpc(page,method,args=None,verb='GET'):
 return page.evaluate("""async ({method,args,verb})=>{const q=new URLSearchParams(Object.entries(args||{}).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):v]));const r=await fetch('/api/method/'+method+(verb==='GET'?'?'+q:''),{method:verb,headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token},...(verb==='GET'?{}:{body:JSON.stringify(args||{})})});let v;try{v=await r.json()}catch{}return {status:r.status,value:v?.message,error:v?.exc_type};}""",{'method':method,'args':args or {},'verb':verb})
def login(page,role):
 page.goto(BASE+'/login?redirect-to=/crm/',wait_until='networkidle');page.locator('#login_email').fill(creds[role]['username']);page.locator('#login_password').fill(creds[role]['password']);page.locator('.for-login .btn-login').click();page.locator('.hsk-owned-sidebar').wait_for();page.get_by_text('Không gian làm việc',exact=True).wait_for();page.wait_for_timeout(600)
def inspect(page,role):
 # ALL rendered navs, including native/injected/mobile menus, not one custom selector.
 links=page.locator('nav a:visible').evaluate_all('(els)=>els.map(e=>({label:e.innerText.trim(),href:e.getAttribute("href")}))')
 check([r['label'] for r in links]==expected[role],role+' ALL visible nav links match whitelist')
 check(page.locator('[role=menuitem]:visible').count()==0,role+' no residual native account menu')
 check(page.locator('nav button:visible').all_text_contents()==['Đăng xuất'],role+' only permitted account action')
 check(page.locator('nav a').count()==len(expected[role]),role+' forbidden native nav not rendered in DOM')
 all_links=page.locator('a:visible').evaluate_all('(els)=>els.map(e=>({label:e.innerText.trim(),href:e.getAttribute("href")}))')
 allowed={r['href'] for r in links}
 check(all(x['href'] in allowed or x['href'].startswith('/crm/tasks/') for x in all_links),role+' Home shortcuts match permitted routes')
 home=rpc(page,'hasaki_social_inbox.business_dashboard.workspace',{'scope':'demo'})
 check(home['status']==200 and len(home['value']['metrics'])>=3,role+' scoped real Home metrics')
 check(not page.locator('.hsk-inline-error:visible').count(),role+' Home has no API error')
 page.get_by_label('Phạm vi dữ liệu',exact=True).select_option('demo');page.wait_for_timeout(500)
 page.screenshot(path=str(out/(role+'-home-sidebar.png')),full_page=True)
 return {'visible_navigation':links,'all_home_links':all_links,'metrics':home['value']['metrics']}
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,args=['--no-proxy-server'],**({'executable_path':a.browser} if a.browser else {}))
 try:
  for role in expected:
   ctx=b.new_context(viewport={'width':1440,'height':900});page=ctx.new_page();pages[role]=page;page.set_default_timeout(25000);page.on('pageerror',lambda e:result['errors'].append(str(e)[:200]));login(page,role);result['roles'][role]=inspect(page,role)
  for role,path,allowed_create in [('cskh','/crm/leads/view/list',False),('sales','/crm/deals/view/list',False),('warehouse','/crm/tasks/view/list',False),('marketing','/crm/leads/view/list',True)]:
   page=pages[role];page.goto(BASE+path,wait_until='networkidle');page.locator('.hsk-owned-sidebar').wait_for();page.wait_for_timeout(800)
   count=page.get_by_role('button',name='Tạo',exact=True).count()
   check((count>0)==allowed_create,role+' native Create matches controller permission')
   check(not page.locator('a[href*=data-import]:visible').count(),role+' no technical import shortcut')
   page.screenshot(path=str(out/(role+'-native-actions.png')),full_page=True)
  for role,path,heading in [('cskh','/crm/products','Sản phẩm'),('cskh','/crm/skin-profiles','Hồ sơ da'),('sales','/crm/products','Sản phẩm')]:
   page=pages[role];page.goto(BASE+path,wait_until='networkidle');page.get_by_role('heading',name=heading,exact=True).wait_for();page.wait_for_timeout(600)
   check(not page.locator('.hsk-inline-error:visible').count(),role+' actual scoped directory '+path)
   check(page.locator('button:visible').all_text_contents()==(['Đăng xuất','Tìm kiếm'] if heading=='Sản phẩm' else ['Đăng xuất']),role+' directory has no master-data write controls')
   page.screenshot(path=str(out/(role+'-'+path.rsplit('/',1)[-1]+'.png')),full_page=True)
  for role,page in pages.items():
   tests=['hasaki_social_inbox.messenger_settings.get_settings']
   if role!='manager':tests+=['hasaki_social_inbox.business_dashboard.get_total_leads','hasaki_social_inbox.tracking.dashboard','frappe.desk.query_report.run','frappe.desk.reportview.export_query']
   for method in tests:
    args={'start_date':'2026-12-01','end_date':'2026-12-02','scope':'demo','report_name':'CRM Lead','doctype':'CRM Lead'}
    r=rpc(page,method,args)
    check(r['status']==403,role+' direct denial '+method)
  wh=pages['warehouse']
  for method,args in [('frappe.client.get_list',{'doctype':'HSK Order'}),('frappe.client.set_value',{'doctype':'HSK Order','name':'never-written','fieldname':'status','value':'Completed'}),('frappe.client.save',{'doc':{'doctype':'CRM Deal','name':'never-written','status':'Won'}}),('frappe.desk.form.save.savedocs',{'doc':json.dumps({'doctype':'HSK Order','name':'never-written'}),'action':'Save'})]:
   check(rpc(wh,method,args,'POST')['status']==403,'Warehouse generic payload denied before handler '+method)
  for path in ['/api/resource/HSK%20Order','/api/resource/Contact','/api/v2/doctype/CRM%20Deal']:
   check(wh.evaluate('async path=>(await fetch(path)).status',path)==403,'Warehouse REST denied '+path)
  for path in ['/crm/messenger','/crm/social-tracking','/crm/leads/view/list','/crm/deals/view/list','/crm/settings']:
   wh.goto(BASE+path,wait_until='networkidle');wh.locator('.hsk-owned-sidebar').wait_for();check('/crm/workspace' in wh.url,'Warehouse direct URL guard '+path);inspect(wh,'warehouse')
  manager=pages['manager'];manager.get_by_role('button',name='Đăng xuất',exact=True).click();manager.locator('#login_email').wait_for();login(manager,'warehouse');inspect(manager,'warehouse');check(manager.evaluate('window.hasaki_capabilities.role')=='warehouse','Same browser manager logout -> Warehouse drops old capabilities')
  manager.keyboard.press('Control+k');manager.wait_for_timeout(300);check(not manager.locator('[role=dialog]:visible').count(),'Forbidden native command palette not rendered after role switch')
  check(not result['errors'],'No browser page errors');result['passed']=True
 except Exception as e:result.update(passed=False,error=type(e).__name__+': '+str(e)[:500])
 finally:
  (out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':result.get('passed'),'checks':len(result['checks']),'error':result.get('error')}));b.close()
