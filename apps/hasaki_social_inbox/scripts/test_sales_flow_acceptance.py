"""Native browser + real HTTP acceptance; an owned independent DEMO site only.

No Meta/SMTP credentials or real sends. Unique TEST fixtures and evidence are
listed in private reports; never run this tool against crm.localhost.
"""
import argparse,json,subprocess,uuid,concurrent.futures,re,time
from pathlib import Path
import requests
from playwright.sync_api import sync_playwright,expect
from bench_test_env import BASE_URL as BASE,CONTAINER,BENCH,SITE
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--browser');a=p.parse_args()
if SITE=='crm.localhost':raise RuntimeError('Independent DEMO site required')
session=requests.Session();session.trust_env=False
for attempt in range(45):
 try:
  if session.get(BASE+'/api/method/ping',timeout=2).status_code==200:break
 except requests.RequestException:pass
 time.sleep(1)
else:raise RuntimeError('Independent HTTP service unavailable')
out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);report={'checks':[],'page_errors':[],'orders':{},'live_messenger_tested':False,'smtp_tested':False}

def inside(code):
 init='import frappe,json,uuid\nfrom pathlib import Path\nfrappe.init(site='+repr(SITE)+');frappe.connect();frappe.set_user("Administrator")\n'
 script=init+'try:\n'+''.join(' '+line+'\n' for line in code.splitlines())+'finally:frappe.db.rollback();frappe.destroy()\n'
 result=subprocess.run(['docker','exec','-i','-w',BENCH+'/sites',CONTAINER,BENCH+'/env/bin/python','-'],input=script,capture_output=True,text=True,encoding='utf-8')
 if result.returncode:raise RuntimeError('Independent fixture/check failed: '+result.stderr[-1800:])
 return json.loads(next(line for line in reversed(result.stdout.splitlines()) if line.startswith('{')))

def private(name):
 return json.loads(subprocess.check_output(['docker','exec',CONTAINER,'cat',BENCH+'/sites/'+SITE+'/private/'+name],text=True,encoding='utf-8'))

def check(ok,label):
 if not ok:raise AssertionError(label)
 report['checks'].append(label);print(label,flush=True)

seed=inside("""assert frappe.conf.get('hasaki_handoff_demo_site') and frappe.conf.get('hasaki_messenger_sales_flow') and frappe.conf.get('hasaki_social_payment_simulation')
from hasaki_social_inbox import services as s,profiles
from hasaki_social_inbox.adapters import config
cfg=config('Facebook');assert not cfg.get('allow_live_send')
result={}
for mode in ('cod','banking','rollback','quotation'):
 peer='flow-ui-'+mode+'-'+uuid.uuid4().hex
 with s.inbound_transaction('Facebook'):
  row=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Xin chào TEST',demo=True)
  profiles.save(row['conversation'],{'facebook_name':'Facebook TEST '+mode,'avatar':''})
  result[mode]=row['conversation']
print(json.dumps({'fixtures':result}))""")
creds=private('crm02_demo_logins.json')
admin=subprocess.check_output(['docker','exec',CONTAINER,BENCH+'/env/bin/python','-c',"import os;print(os.environ.get('HASAKI_ADMIN_PASSWORD',''))"],text=True,encoding='utf-8').strip()
if not admin:raise RuntimeError('Private installer Administrator password unavailable')

# Exercise the real transaction boundary with a failure after Order insertion.
atomic=inside("""from unittest.mock import patch
from hasaki_social_inbox import services as s,sales_checkout as x,commerce as c
conv=frappe.get_doc(s.CONVERSATION,"""+repr(seed['fixtures']['rollback'])+""")
frappe.set_user(conv.assigned_to);original=frappe.db.get_value('CRM Lead',conv.lead,'first_name');before=frappe.db.count('HSK Order')
values=x.prepare(conv.name)['customer'];values.update(customer_name='TEST rollback',phone='0900000077',address_line1='TEST address',city='TEST city')
product=frappe.get_all('CRM Product',filters={'disabled':0,'standard_rate':['>',0]},pluck='name',limit=1)[0];items=[{'product':product,'qty':1}]
preview=x.preview(conv.name,items,values)
failed=False
try:
 with patch.object(c,'_create_pending_payment',side_effect=RuntimeError('acceptance injected failure')):x.confirm(conv.name,items,values,preview['preview_token'],uuid.uuid4().hex,customer_confirmed=1)
except RuntimeError:failed=True
conv.reload()
print(json.dumps({'failed_as_expected':failed,'orders_preserved':frappe.db.count('HSK Order')==before,'lead_restored':frappe.db.get_value('CRM Lead',conv.lead,'first_name')==original,'no_contact_or_deal':not(conv.customer or conv.deal)}))""")
check(all(atomic.values()),'Native rollback after injected Payment creation failure preserves original Lead and removes uncommitted Order/Contact/Deal/Address')

def rpc(page,module,method,args=None,post=False):
 return page.evaluate("""async ({module,method,args,post})=>{const q=new URLSearchParams(args||{});const r=await fetch('/api/method/hasaki_social_inbox.'+module+'.'+method+(post?'':'?'+q),{method:post?'POST':'GET',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token},...(post?{body:JSON.stringify(args||{})}:{})});const v=await r.json();return {status:r.status,value:v.message,error:v.exc_type};}""",{'module':module,'method':method,'args':args or {},'post':post})

def login(browser,role):
 ctx=browser.new_context(viewport={'width':1440,'height':1080});page=ctx.new_page();page.set_default_timeout(30000);page.on('pageerror',lambda e:report['page_errors'].append(type(e).__name__))
 page.goto(BASE+'/login',wait_until='networkidle');page.locator('#login_email').fill('Administrator' if role=='admin' else creds[role]['username']);page.locator('#login_password').fill(admin if role=='admin' else creds[role]['password']);page.locator('.for-login .btn-login').click();page.wait_for_url('**/crm/**');return ctx,page

def screenshot(page,name):page.screenshot(path=str(out/(name+'.png')),full_page=True)

def native_duplicate(body,cookies,csrf):
 session=requests.Session();session.trust_env=False
 for key,value in cookies.items():session.cookies.set(key,value)
 r=session.post(BASE+'/api/method/hasaki_social_inbox.sales_checkout.confirm',json=body,headers={'X-Frappe-CSRF-Token':csrf},timeout=60)
 v=r.json();return {'status':r.status_code,'value':v.get('message')}

with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,**({'executable_path':a.browser} if a.browser else {}));pool=concurrent.futures.ThreadPoolExecutor(max_workers=2)
 try:
  sale_ctx,sale=login(browser,'sales');warehouse_ctx,warehouse=login(browser,'warehouse');manager_ctx,manager=login(browser,'manager');admin_ctx,admin_page=login(browser,'admin')
  # A new automatic Lead can still receive a quotation before any order.
  qconv=seed['fixtures']['quotation'];sale.goto(BASE+'/crm/messenger?conversation='+qconv+'&mode=Demo',wait_until='networkidle');sale.locator('.hsk-quick-order').wait_for()
  check(rpc(sale,'workspace','detail',{'conversation':qconv})['value']['conversation']['deal'] is None,'Quotation starts from auto Lead without Deal')
  sale.get_by_role('button',name='Thêm sản phẩm',exact=True).first.click();catalog=sale.get_by_role('dialog');catalog.locator('.hsk-catalog-product').first.get_by_role('button',name='Thêm vào đơn',exact=True).click();catalog.locator('header').get_by_role('button',name='Đóng',exact=True).click()
  sale.get_by_role('button',name='Báo giá',exact=True).click();quote_dialog=sale.get_by_role('dialog',name='Báo giá',exact=True);quote_dialog.get_by_label('Đã xác nhận thông tin khách hàng',exact=True).check();quote_dialog.get_by_role('button',name='Lập báo giá từ 1 sản phẩm',exact=True).click();quote_dialog.get_by_role('button',name='Lưu báo giá vào cơ hội',exact=True).wait_for();quote_dialog.get_by_role('button',name='Lưu báo giá vào cơ hội',exact=True).click()
  expect(quote_dialog.get_by_label('Báo giá đã lưu')).not_to_have_value('');qdetail=rpc(sale,'workspace','detail',{'conversation':qconv})['value']
  check(bool(qdetail['conversation']['deal'] and qdetail['conversation']['customer']),'Quotation reuses Lead and creates native Contact/Deal after staff confirmation')
  check(not qdetail['customer_info']['phone'] and not qdetail['customer_info']['email'],'Quotation does not invent customer contact information')
  check(not qdetail['orders'],'Quotation never creates an Order or Payment')
  quote_id=quote_dialog.get_by_label('Báo giá đã lưu').input_value();pdf=sale.evaluate("""async ({conv,quote})=>{let r=await fetch('/api/method/hasaki_social_inbox.workflow.download_quote',{method:'POST',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token},body:JSON.stringify({conversation:conv,quote})});let bytes=new Uint8Array(await r.arrayBuffer());return {status:r.status,pdf:String.fromCharCode(...bytes.slice(0,5))==='%PDF-'};}""",{'conv':qconv,'quote':quote_id})
  check(pdf['status']==200 and pdf['pdf'],'Native quotation PDF generates before checkout')
  quote_dialog.get_by_role('button',name='Xác nhận chốt đơn',exact=True).click();checkout=sale.get_by_role('dialog',name='Xác nhận chốt đơn',exact=True);expect(checkout.get_by_label('Họ tên khách hàng',exact=True)).to_have_value(qdetail['customer_info']['first_name']);check(True,'Saved quotation opens checkout with prefilled customer information');screenshot(sale,'quotation-before-order');checkout.locator('header').get_by_role('button',name='Đóng',exact=True).click()
  for mode in ('cod','banking'):
   conv=seed['fixtures'][mode];sale.goto(BASE+'/crm/messenger?conversation='+conv+'&mode=Demo',wait_until='networkidle');sale.wait_for_function('document.documentElement.dataset.hasakiBridge==="ready"');sale.locator('.hsk-quick-order').wait_for()
   detail=rpc(sale,'workspace','detail',{'conversation':conv})['value'];check(bool(detail['conversation']['lead']) and not detail['conversation']['deal'],'Automatic Lead exists before '+mode+' checkout')
   check(not detail['customer_info']['phone'] and not detail['customer_info']['email'],'No fabricated phone/email required for '+mode+' Lead')
   sale.locator('.hsk-customer-panel .customer-card').get_by_role('button',name='Chỉnh sửa',exact=True).click();dialog=sale.get_by_role('dialog',name='Thông tin khách hàng',exact=True)
   fields={'Họ tên khách hàng':'Người mua TEST '+mode,'Số điện thoại':'0900000055','Tên người nhận nếu khác người mua':'Người nhận TEST '+mode,'Điện thoại người nhận':'0900000066','Địa chỉ giao hàng':'Địa chỉ TEST không giao hàng','Tỉnh / Thành phố':'Thành phố TEST','Quốc gia':'Vietnam'}
   for label,value in fields.items():dialog.get_by_label(label,exact=True).fill(value)
   dialog.get_by_role('button',name='Lưu thông tin',exact=True).click();dialog.wait_for(state='hidden');sale.wait_for_timeout(400)
   updated=rpc(sale,'workspace','detail',{'conversation':conv})['value'];check(updated['customer_info']['facebook_name']=='Facebook TEST '+mode,'CRM rename preserves '+mode+' Facebook display identity')
   sale.get_by_role('button',name='Thêm sản phẩm',exact=True).first.click();catalog=sale.get_by_role('dialog');catalog.locator('.hsk-catalog-product').first.get_by_role('button',name='Thêm vào đơn',exact=True).click();catalog.locator('header').get_by_role('button',name='Đóng',exact=True).click()
   sale.get_by_role('button',name='Xác nhận chốt đơn',exact=True).click();dialog=sale.get_by_role('dialog',name='Xác nhận chốt đơn',exact=True)
   expect(dialog.get_by_label('Họ tên khách hàng',exact=True)).to_have_value(fields['Họ tên khách hàng'])
   check(dialog.get_by_label('Họ tên khách hàng',exact=True).input_value()==fields['Họ tên khách hàng'],'Checkout prefills '+mode+' customer information collected in Messenger')
   check(dialog.get_by_label('Tên người nhận nếu khác người mua',exact=True).input_value()==fields['Tên người nhận nếu khác người mua'],'Recipient stays separate from '+mode+' buyer')
   dialog.get_by_label('Phương thức thanh toán',exact=False).select_option('COD' if mode=='cod' else 'Bank Transfer');dialog.get_by_role('button',name='Kiểm tra thông tin và sản phẩm',exact=True).click();dialog.locator('.hsk-checkout-total').wait_for();screenshot(sale,mode+'-checkout')
   dialog.get_by_label('Khách đồng ý mua, thông tin người mua và giao nhận đã được xác nhận',exact=True).check()
   csrf=sale.evaluate('window.csrf_token');cookies={c['name']:c['value'] for c in sale_ctx.cookies()};duplicates=[]
   def intercept(route):
    body=route.request.post_data_json;duplicates.append(pool.submit(native_duplicate,body,cookies,csrf));route.continue_()
   sale.route('**/api/method/hasaki_social_inbox.sales_checkout.confirm',intercept)
   with sale.expect_response(lambda r:r.url.endswith('hasaki_social_inbox.sales_checkout.confirm')) as response:
    dialog.get_by_role('button',name='Xác nhận tạo đơn COD' if mode=='cod' else 'Xác nhận tạo đơn Banking',exact=True).click()
   value=response.value.json().get('message');check(response.value.status==200 and bool(value.get('order')),mode+' native browser checkout succeeds')
   order=value['order'];report['orders'][mode]=order;sale.unroute('**/api/method/hasaki_social_inbox.sales_checkout.confirm',intercept)
   duplicate=duplicates[0].result(timeout=70);check(duplicate['status']==200 and duplicate['value']['order']==order,mode+' concurrent HTTP confirm resolves to same Order')
   dialog.wait_for(state='hidden');sale.wait_for_timeout(700);screenshot(sale,mode+'-created')
   wh=rpc(warehouse,'workspace','order_record',{'order':order})
   check(wh['status']==(200 if mode=='cod' else 403),mode+' Warehouse access follows payment branch')
   denied=rpc(sale,'payment_events','simulate',{'order':order},True);check(denied['status']==403,'Sale cannot invoke '+mode+' payment simulator')
   if mode=='banking':
    admin_page.goto(BASE+'/hasaki-payment-simulator',wait_until='networkidle');admin_page.locator('#flow-order option').first.wait_for(state='attached');admin_page.locator('#flow-order').select_option(order)
    for scenario in ('partial','replay','wrong_order','failed','wrong_currency','full','replay'):
     admin_page.locator('#flow-scenario').select_option(scenario)
     with admin_page.expect_response(lambda r:r.url.endswith('payment_events.simulate')) as event_response:admin_page.locator('#flow-submit').click()
     event=event_response.value.json().get('message');check(event_response.value.status==200,'Simulator HTTP '+scenario)
     if scenario in ('wrong_order','failed','wrong_currency'):check(event['status']=='Rejected','Invalid '+scenario+' does not settle')
     if scenario=='partial':check(rpc(warehouse,'workspace','order_record',{'order':order})['status']==403,'Partial Banking still invisible to Warehouse')
     if scenario=='full':check(rpc(warehouse,'workspace','order_record',{'order':order})['status']==200,'Full Banking automatically releases to Warehouse')
     screenshot(admin_page,'banking-event-'+scenario)
   warehouse.goto(BASE+'/crm/orders/'+order,wait_until='networkidle');warehouse.locator('.hsk-order-page h1').wait_for();warehouse.get_by_role('button',name='Xác nhận đơn',exact=True).click();modal=warehouse.get_by_role('dialog',name='Cập nhật đơn hàng',exact=True);modal.get_by_role('button',name='Xác nhận',exact=True).click();modal.wait_for(state='hidden')
   warehouse.get_by_role('button',name='Cập nhật trạng thái',exact=True).click();modal=warehouse.get_by_role('dialog',name='Cập nhật đơn hàng',exact=True);modal.get_by_role('button',name='Xác nhận',exact=True).click();modal.wait_for(state='hidden')
   warehouse.get_by_role('button',name='Ghi nhận kết quả giao hàng',exact=True).click();modal=warehouse.get_by_role('dialog',name='Kết quả giao nhận',exact=True);modal.get_by_label('Ghi nhận bàn giao',exact=True).fill('Giao giả lập TEST, không vận chuyển thật');modal.get_by_label('Đã xác nhận kết quả giao nhận',exact=True).check();
   if mode=='cod':modal.get_by_label('Đã thu đủ số tiền COD',exact=True).check()
   modal.get_by_role('button',name='Lưu kết quả giao nhận',exact=True).click();modal.wait_for(state='hidden');screenshot(warehouse,mode+'-delivery')
   final=rpc(manager,'workspace','order_record',{'order':order})['value'];check(final['status']=='Completed' and final['payment_status']=='Paid',mode+' finishes only after delivered and fully paid')
  for role in ('marketing','cskh','sales','warehouse','manager'):
   ctx,page=login(browser,role);page.goto(BASE+'/crm/workspace',wait_until='networkidle');page.wait_for_function('document.documentElement.dataset.hasakiBridge==="ready"')
   capabilities=page.evaluate('window.hasaki_capabilities');check(capabilities.get('permissions_enabled'),'Server policy active for '+role)
   if role=='warehouse':
    check([n['key'] for n in capabilities['navigation']]==['home','order_read','fulfill','tasks'],'Warehouse has only Home, Orders, Delivery, Tasks')
    denied=rpc(page,'workspace','detail',{'conversation':seed['fixtures']['cod']});check(denied['status']==403,'Warehouse cannot open linked Messenger')
   if role=='sales':
    page.goto(BASE+'/crm/orders/'+report['orders']['cod'],wait_until='networkidle');page.locator('.hsk-order-page h1').wait_for()
    check(page.get_by_role('button',name='Ghi nhận kết quả giao hàng',exact=True).count()==0,'Sale has no delivery result action')
   if role=='marketing':
    check([n['key'] for n in capabilities['navigation']]==['home','tracking'],'Marketing only aggregate Tracking and Home')
    check(rpc(page,'workspace','order_record',{'order':report['orders']['cod']})['status']==403,'Marketing cannot read order detail')
   screenshot(page,'role-'+role);ctx.close()
  check(not report['page_errors'],'No browser JavaScript errors')
 finally:
  pool.shutdown(wait=True);browser.close();report['fixtures']=seed['fixtures'];(out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'checks':len(report['checks']),'page_errors':len(report['page_errors']),'live_messenger_tested':False,'smtp_tested':False}))
