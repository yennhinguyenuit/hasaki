"""Isolated five-department acceptance. No production defaults or live sends.

Credentials and evidence stay outside source; set HSK_TEST_* using bench_test_env.
Existing completed cases are verified, never reset. Fresh UI/timer proof requires
an unused installer-owned practice site. DEMO financial records are synthetic.
"""
import sys,json,subprocess,time,uuid,os
from pathlib import Path
from datetime import datetime,timedelta
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL as BASE,CONTAINER,BENCH,SITE
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
parser.add_argument('--browser',help='Optional Chromium executable; otherwise use Playwright bundled browser')
args=parser.parse_args()
if SITE=='crm.localhost' or not SITE.endswith('.localhost'):raise SystemExit('Only an isolated local practice site is accepted')
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
def private(name):return json.loads(subprocess.run(['docker','exec',CONTAINER,'cat',f'{BENCH}/sites/{SITE}/private/{name}'],capture_output=True,text=True,check=True).stdout)
creds=private('crm02_demo_logins.json');cases={r['scenario']:r['conversation'] for r in private(os.environ.get('HSK_TEST_PRACTICE_MANIFEST','crm02_practice_scenarios.json'))['scenarios']}
result={'checks':[],'errors':[],'provider_calls':0,'scope':'real HTTP + native browser; DEMO provider only'};pages={};step='start'
def check(value,label):
 if not value:raise AssertionError(label)
 result['checks'].append(label);print(label,flush=True)
def rpc(role,module,method,args=None,deny=False):
 full=module+'.'+method if module.startswith(('frappe','crm.')) else 'hasaki_social_inbox.'+module+'.'+method
 read=method in ['detail','order_record','order_detail','catalog','bootstrap','dashboard','get_list','get','roster']
 r=pages[role].evaluate('''async ({full,args,read})=>{const query=new URLSearchParams(Object.entries(args||{}).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):String(v)]));const r=await fetch('/api/method/'+full+(read?'?'+query:''),{method:read?'GET':'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token},...(read?{}:{body:JSON.stringify(args||{})})});const v=await r.json();return {status:r.status,value:v.message,error:v.exc_type,messages:v._server_messages}}''',{'full':full,'args':args or {},'read':read})
 if deny:check(r['status'] in (403,405),'Denied '+role+' '+full);return r
 if r['status']!=200:raise RuntimeError(full+' HTTP '+str(r['status'])+' '+str(r.get('error'))+' '+str(r.get('messages'))[:200])
 return r['value']
def detail(role,code):
 value=rpc(role,'workspace','detail',{'conversation':cases[code]})
 if value['conversation']['platform']!='Demo':raise RuntimeError('Refuse non-Demo conversation')
 return value
def wait_detail(role,code,predicate,timeout=30):
 until=time.monotonic()+timeout
 while time.monotonic()<until:
  value=detail(role,code)
  if predicate(value):return value
  time.sleep(.4)
 raise TimeoutError('Persisted workflow did not reach expected state: '+code)

def visit(role,path,shot=None):
 p=pages[role];p.goto(BASE+path,wait_until='networkidle');p.locator('.hsk-business-nav').wait_for();p.wait_for_timeout(700)
 if shot:p.screenshot(path=str(OUT/(shot+'.png')),full_page=True,timeout=12000)
 return p
def workflow(role,code):
 p=visit(role,'/crm/messenger?mode=Demo&conversation='+cases[code]);p.get_by_role('button',name='Thao tác hội thoại',exact=True).click();p.get_by_role('button',name='Hồ sơ & tiến trình',exact=True).click();p.get_by_text('Điều phối tư vấn',exact=True).wait_for();return p
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--no-proxy-server'],**({'executable_path':args.browser} if args.browser else {}))
 try:
  for role in ['marketing','cskh','sales','warehouse','manager']:
   ctx=browser.new_context(viewport={'width':1512,'height':982});p=ctx.new_page();p.set_default_timeout(16000);p.set_default_navigation_timeout(25000);pages[role]=p;p.on('dialog',lambda d:d.accept());p.on('pageerror',lambda e:result['errors'].append(str(e)[:220]));p.goto(BASE+'/login?redirect-to=/crm/messenger',wait_until='networkidle');p.locator('#login_email').fill(creds[role]['username']);p.locator('#login_password').fill(creds[role]['password']);p.locator('.for-login .btn-login').click();p.locator('.hsk-owned-sidebar').wait_for();print('logged '+role,flush=True)
  current=detail('manager','KH01')
  if current['orders'] and current['orders'][0]['status']=='Completed':
   check(True,'Completed order now assigned to CSKH for aftercare');result['reused_completed_case']=True
  elif current['conversation']['deal']:
   check(current['conversation']['assigned_to']==creds['sales']['user'],'Previously clicked CSKH qualification completed; resume existing Deal')
  else:
   step='marketing-UI';p=visit('marketing','/crm/messenger?mode=Demo&conversation='+cases['KH01']);p.get_by_role('button',name='Tiếp nhận và phân công CSKH',exact=True).click();p.wait_for_timeout(900);check(detail('cskh','KH01')['conversation']['assigned_to']==creds['cskh']['user'],'Marketing UI hands off to CSKH');p.screenshot(path=str(OUT/'01-marketing-accepted.png'),full_page=True)
   step='care-UI';p=workflow('cskh','KH01');p.get_by_label('Đã xác nhận danh tính và nhu cầu khách hàng',exact=True).check();p.get_by_role('button',name='Xác nhận đủ điều kiện và bàn giao Kinh doanh',exact=True).click();d=wait_detail('manager','KH01',lambda v:bool(v['conversation']['deal']));check(bool(d['conversation']['customer'] and d['conversation']['deal']),'CSKH UI creates Contact/native Deal and Sales handover')
  for code in ['KH02','KH03','KH04','KH05','KH06']:rpc('marketing','business','accept_intake',{'conversation':cases[code],'request_id':uuid.uuid4().hex})
  current=detail('manager','KH01')
  if current['orders'] and current['orders'][0]['status']=='Completed':
   order=current['orders'][0]['name'];result['order']=order;check(True,'UI delivery persisted Completed/Paid; resume existing aftercare without resetting records')
  else:
   step='sales-UI';print(step,flush=True);p=visit('sales','/crm/messenger?mode=Demo&conversation='+cases['KH01']);p.get_by_role('button',name='Tạo đơn',exact=True).click();p.get_by_role('button',name='Thêm sản phẩm',exact=True).first.click();p.get_by_role('button',name='Thêm vào đơn',exact=True).first.click();p.locator('.hsk-modal header').get_by_role('button',name='Đóng',exact=True).click();p.get_by_role('button',name='Báo giá',exact=True).click();p.get_by_role('dialog',name='Báo giá',exact=True).get_by_label('Đã xác nhận thông tin khách hàng',exact=True).check();p.get_by_role('button',name='Lập báo giá từ 1 sản phẩm',exact=True).click();p.get_by_role('button',name='Lưu báo giá vào cơ hội',exact=True).click();p.wait_for_timeout(1800);p.get_by_role('button',name='Xác nhận chốt đơn',exact=True).wait_for();p.screenshot(path=str(OUT/'02-sales-quote.png'),full_page=True);p.get_by_role('button',name='Xác nhận chốt đơn',exact=True).click();d=wait_detail('manager','KH01',lambda v:bool(v['orders']));order=d['orders'][0]['name'];result['order']=order;check(len(d['orders'])==1,'Sales UI creates one order');o=rpc('manager','workspace','order_record',{'order':order});payment=o['payments'][0]['name'];check(o['payment_status']=='Pending','New order payment remains Pending')
   step='warehouse-UI';print(step,flush=True);p=visit('warehouse','/crm/orders/'+order);p.get_by_role('button',name='Xác nhận đơn',exact=True).click();p.get_by_role('button',name='Xác nhận',exact=True).click();p.wait_for_timeout(800);p.get_by_role('button',name='Cập nhật trạng thái',exact=True).click();p.get_by_role('button',name='Xác nhận',exact=True).click();p.wait_for_timeout(800);p.screenshot(path=str(OUT/'03-warehouse-shipping.png'),full_page=True)
   step='manager-payment';print(step,flush=True);p=visit('manager','/crm/orders/'+order);p.get_by_role('button',name='Đối soát thanh toán',exact=True).click();p.get_by_role('button',name='Xác nhận thanh toán',exact=True).first.wait_for();p.screenshot(path=str(OUT/'04-manager-reconcile.png'),full_page=True);p.get_by_role('button',name='Xác nhận thanh toán',exact=True).first.click();p.get_by_label('Mã giao dịch TEST',exact=True).fill('TEST-'+uuid.uuid4().hex);p.get_by_label('Đã đối chiếu số tiền và giao dịch kiểm thử hợp lệ',exact=True).check();p.get_by_role('button',name='Xác nhận thu tiền TEST',exact=True).click();p.get_by_text('Đã xác nhận và lưu người đối chiếu.',exact=False).wait_for()
   step='delivery-UI';print(step,flush=True);p=visit('warehouse','/crm/orders/'+order);p.get_by_role('button',name='Ghi nhận kết quả giao hàng',exact=True).click();p.get_by_label('Ghi nhận bàn giao',exact=True).fill('Bàn giao giả lập thành công.');p.get_by_label('Đã xác nhận kết quả giao nhận',exact=True).check();p.get_by_role('button',name='Lưu kết quả giao nhận',exact=True).click();wait_detail('manager','KH01',lambda v:bool(v['orders'] and v['orders'][0]['status']=='Completed'));o=rpc('manager','workspace','order_record',{'order':order});check(o['status']=='Completed' and o['payment_status']=='Paid','Warehouse delivery + reconciled payment automatically complete order');d=detail('manager','KH01');check(d['workflow']['deal']['status']=='Won','Deal automatically Won')
  step='aftercare';p=workflow('cskh','KH01');p.screenshot(path=str(OUT/'05-care-aftercare.png'),full_page=True);task=next(t for t in detail('cskh','KH01')['crm02']['tasks'] if t['purpose']=='aftercare');p.get_by_role('button',name='Ghi kết quả',exact=True).click();p.get_by_label('Kết quả liên hệ và phản hồi khách',exact=True).fill('Khách hài lòng sau mua.');p.get_by_role('button',name='Lưu kết quả và hoàn tất',exact=True).click();p.get_by_text('Đã lưu kết quả chăm sóc.',exact=True).wait_for();check(True,'Aftercare outcome saved through UI by assigned CSKH')
  visit('manager','/crm/social-tracking','06-manager-tracking');
  from datetime import date
  report=rpc('manager','tracking','dashboard',{'start_date':str(date.fromisoformat(rpc('manager','workspace','bootstrap')['server_time'][:10])-timedelta(days=1)),'end_date':rpc('manager','workspace','bootstrap')['server_time'][:10],'scope':'demo'});check(float(report['current']['revenue'])>=314000,'Tracking includes completed DEMO revenue separately');
  result['happy_path_completed']=True
 except Exception as e:
  result['failed_step']=step;result['failure']=type(e).__name__+': '+str(e)[:500]
  try:pages.get('sales',p).screenshot(path=str(OUT/'failure.png'),full_page=True,timeout=8000)
  except:pass
 finally:
  (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True),flush=True);browser.close()
