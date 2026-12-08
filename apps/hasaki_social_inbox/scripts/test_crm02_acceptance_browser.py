"""Six isolated CRM02 scenarios over real HTTP sessions and native CRM UI.

Run only after installer creates private department logins. Evidence and ledger
stay outside source. DEMO does not contact Meta, a bank or a delivery carrier.
"""
import argparse,json,re,subprocess,time,uuid,requests
from pathlib import Path
from datetime import datetime,timedelta
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL,BENCH,SITE,CONTAINER,open_crm

p=argparse.ArgumentParser();p.add_argument('--browser',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--production-acceptance',action='store_true');args=p.parse_args()
if SITE=='crm.localhost' and not args.production_acceptance:raise SystemExit('Existing-site acceptance requires explicit approval and a private TEST grant')
args.output.mkdir(parents=True,exist_ok=True)
result={'scenarios':{},'steps':[],'screenshots':[],'page_errors':[],'provider_calls':0,
 'scope':'DEMO HTTP + actual native CRM UI; no live provider or SMTP evidence'}
ledger={'run':uuid.uuid4().hex,'site':SITE,'conversations':[],'records':[]}
step='private-logins';contexts={};pages={};pw=None;browser=None
def check(value,label):
    if not value:raise AssertionError(label)
    result['steps'].append(label)
def private_json(filename):
    r=subprocess.run(['docker','exec',CONTAINER,'cat',BENCH+'/sites/'+SITE+'/private/'+filename],capture_output=True,text=True,encoding='utf-8')
    if r.returncode:raise RuntimeError('Private installer logins unavailable')
    return json.loads(r.stdout)
def rpc(page,method,values=None,expect_error=False):
    method=method if method.startswith('frappe.') else 'hasaki_social_inbox.'+method
    response=page.evaluate('''async ({method,values})=>{
      const read=['workspace.detail','workspace.catalog','workspace.order_detail','frappe.client.get'].some(v=>method.endsWith(v));
      const query=new URLSearchParams(Object.entries(values||{}).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):String(v)]));
      const r=await fetch('/api/method/'+method+(read?'?'+query:''),{method:read?'GET':'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token||''},...(read?{}:{body:JSON.stringify(values||{})})});
      const v=await r.json();return {status:r.status,value:v.message,error:v.exc_type,server_messages:v._server_messages};
    }''',{'method':method,'values':values or {}})
    if expect_error:
        check(response['status']>=400 and response.get('error')=='ValidationError','backend validation rejects '+method.rsplit('.',1)[-1]);return response
    if response['status']>=400:
        (args.output/'http-failure.json').write_text(json.dumps({'method':method,**response},indent=2))
        raise RuntimeError(method+' returned '+str(response['status'])+' '+str(response.get('error')))
    return response['value']
def get(page,dt,name):return rpc(page,'frappe.client.get',{'doctype':dt,'name':name})
def save(page,doc,expect_error=False):return rpc(page,'frappe.client.save',{'doc':doc},expect_error)
def binary(page,method,values,magic):
    response=page.evaluate('''async ({method,values})=>{
      const r=await fetch('/api/method/hasaki_social_inbox.'+method,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token||''},body:JSON.stringify(values)});
      const bytes=new Uint8Array(await r.arrayBuffer());return {status:r.status,magic:Array.from(bytes.slice(0,8)),length:bytes.length};
    }''',{'method':method,'values':values})
    check(response['status']==200 and bytes(response['magic']).startswith(magic) and response['length']>100,'authenticated binary '+method)
def refresh(page,conv):return rpc(page,'workspace.detail',{'conversation':conv})
def view(page,conv,shot,workflow=True):
    open_crm(page,BASE_URL+'/crm/messenger?mode=Demo&conversation='+conv,wait_until='domcontentloaded')
    page.locator('.hsk-composer').wait_for(timeout=30000)
    if workflow:
        page.get_by_role('button',name='Thao tác hội thoại',exact=True).click()
        page.get_by_role('button',name='Hồ sơ & tiến trình',exact=True).click()
        page.get_by_text('Điều phối tư vấn',exact=True).wait_for(timeout=20000)
        if shot=='kh01-paid-awaiting-delivery':page.get_by_text('Kết quả giao nhận',exact=True).wait_for(timeout=20000)
        if shot=='kh06-delivery-exception':page.get_by_text('Kết quả giao nhận đã ghi nhận',exact=True).wait_for(timeout=20000)
    page.screenshot(path=str(args.output/(shot+'.png')),full_page=True);result['screenshots'].append(shot+'.png')
def inbound(page,peer,text):return rpc(page,'api.messenger.receive_demo',{'external_user':peer,'message_content':text,'event_id':uuid.uuid4().hex})
def contact(page,conv,text='TEST - DEMO: Hasaki đang tư vấn cho bạn.'):
    return rpc(page,'api.messenger.send',{'conversation':conv,'message_content':text,'request_id':uuid.uuid4().hex})
def stage(page,conv,kind,status,**extra):
    row=refresh(page,conv)['workflow'][kind]
    return rpc(page,'workflow.set_stage',{'conversation':conv,'kind':kind,'status':status,'modified':row['modified'],'version':row['version'],**extra})
def intake(code):
    page=pages['marketing'];peer='crm02-'+ledger['run']+'-'+code
    conv=inbound(page,peer,'TEST - DEMO '+code+': Tôi cần tư vấn.')['conversation'];ledger['conversations'].append(conv)
    saved=rpc(page,'workspace.save_customer',{'conversation':conv,'first_name':'TEST - DEMO CRM02 '+code+' '+ledger['run'][:8],
        'email':code.lower()+'.'+ledger['run']+'@hasaki.example','identity_confirmed':1,'action':'create_lead'})
    ledger['records'].append({'doctype':'CRM Lead','name':saved['lead']})
    check(saved['conversation_access'] is False,code+' Marketing hands conversation to native assigned consultant')
    data=refresh(pages['cskh'],conv)
    check(data['crm02']['acknowledged'] and data['conversation']['assigned_to']=='cskh.crm02@hasaki.example',code+' acknowledgement before Available assignment')
    return conv,peer
def customer_and_deal(conv,code):
    page=pages['cskh'];data=refresh(page,conv);lead=get(page,'CRM Lead',data['conversation']['lead'])
    saved=rpc(page,'workspace.save_customer',{'conversation':conv,'first_name':lead['first_name'],'email':lead['email'],'identity_confirmed':1,'action':'create_contact'})
    ledger['records'].append({'doctype':'Contact','name':saved['contact']})
    converted=rpc(page,'workflow.convert_lead',{'conversation':conv,'identity_confirmed':1});ledger['records'].append({'doctype':'CRM Deal','name':converted['deal']})
    return converted['deal']
def quote(page,conv,product,qty):
    items=[{'product':product,'qty':qty}]
    preview=rpc(page,'workflow.preview_quote',{'conversation':conv,'items':items,'identity_confirmed':1})
    saved=rpc(page,'workflow.save_quote',{'conversation':conv,'items':items,'preview_token':preview['preview_token'],'request_id':uuid.uuid4().hex,'identity_confirmed':1})
    ledger['records'].append({'doctype':'Comment','name':saved['quote']})
    binary(page,'workflow.download_quote',{'conversation':conv,'quote':saved['quote']},b'%PDF-')
    sent=rpc(page,'attachments.send_quote_pdf',{'conversation':conv,'quote':saved['quote'],'request_id':uuid.uuid4().hex,'identity_confirmed':1})
    check(sent['delivery_status']=='Sent','quotation PDF stored as DEMO outbound attachment')
    return saved
def order(page,conv,product):
    items=[{'product':product,'qty':1}]
    preview=rpc(page,'commerce.preview_order',{'conversation':conv,'items':items,'identity_confirmed':1})
    created=rpc(page,'workspace.checkout',{'conversation':conv,'items':items,'preview_token':preview['preview_token'],'request_id':uuid.uuid4().hex,'identity_confirmed':1})
    ledger['records'].extend([{'doctype':'HSK Order','name':created['order']},{'doctype':'HSK Payment','name':created['payment']}])
    return created
def handoff(page,conv,department,person,order=None):
    return rpc(page,'crm02.handoff',{'conversation':conv,'department':department,'user':person+'.crm02@hasaki.example','order':order})
def shipping(conv,order):
    page=pages['warehouse']
    for status in ('Processing','Shipping'):
        row=rpc(page,'workspace.order_detail',{'conversation':conv,'order':order})
        rpc(page,'workflow.track_order',{'conversation':conv,'order':order,'status':status,'modified':row['modified']})
def pay(conv,created,amount):
    return rpc(pages['cashier'],'payments.confirm_payment',{'conversation':conv,'order':created['order'],'payment':created['payment'],
        'amount':amount,'method':'COD','transaction_id':'TEST-'+uuid.uuid4().hex,'paid_at':datetime.now().isoformat(sep=' ',timespec='microseconds'),
        'request_id':uuid.uuid4().hex,'note':'TEST - DEMO reconciliation, no actual money','verified':1})
def delivered(conv,name,status):
    return rpc(pages['warehouse'],'crm02.record_delivery',{'conversation':conv,'order':name,'status':status,'request_id':uuid.uuid4().hex,
        'note':'TEST - DEMO delivery result, no actual shipment','confirmed':1})
try:
    if SITE=='crm.localhost':
        grant=private_json('crm02_acceptance_scope.json')
        check(grant.get('site')==SITE and re.fullmatch(r'crm02-[a-f0-9]{32}-',grant.get('peer_prefix','')),'operator private TEST scope matches this site')
        check(datetime.now()<datetime.fromisoformat(grant['expires_at']),'operator TEST scope is not expired')
        ledger['run']=grant['peer_prefix'][6:-1]
    step='wait-for-health'
    for attempt in range(25):
        try:
            if requests.get(BASE_URL+'/api/method/ping',timeout=2).status_code==200:break
        except requests.RequestException:pass
        time.sleep(1)
    else:raise RuntimeError('Independent test site is not healthy')
    logins={'manager':private_json('crm02_acceptance_manager.json' if SITE=='crm.localhost' else 'hasaki_demo_login.json'),**private_json('crm02_demo_logins.json')}
    pw=sync_playwright().start();browser=pw.chromium.launch(headless=True,executable_path=args.browser)
    for department,login in logins.items():
        step='login-'+department;ctx=browser.new_context(viewport={'width':1600,'height':1000},accept_downloads=True)
        response=ctx.request.post(BASE_URL+'/api/method/login',form={'usr':login['user'],'pwd':login['password']})
        check(response.status==200,'real login '+department);contexts[department]=ctx;page=ctx.new_page();pages[department]=page
        page.on('pageerror',lambda e:result['page_errors'].append(type(e).__name__))
        open_crm(page,BASE_URL+'/crm/messenger?mode=Demo',wait_until='domcontentloaded')
        page.locator('.hsk-inbox-list').wait_for(timeout=30000) if page.locator('.hsk-inbox-list').count() else page.locator('.hsk-workspace').wait_for(timeout=30000)
    step='KH01-intake';conv,peer=intake('KH01');cskh=pages['cskh'];sales=pages['sales'];manager=pages['manager']
    view(cskh,conv,'kh01-ack-assignment')
    contact(cskh,conv);inbound(cskh,peer,'TEST - DEMO: Da dầu, tôi đồng ý lưu hồ sơ tư vấn.')
    check(refresh(cskh,conv)['workflow']['lead']['status']=='Contacted','KH01 reply moves Lead to Contacted')
    view(cskh,conv,'kh01-contacted')
    # Exercise consent form in the accepted Messenger workflow modal.
    step='KH01-skin-form'
    cskh.get_by_role('button',name='Hồ sơ da khách hàng',exact=True).click();form=cskh.get_by_role('dialog').locator('form')
    form.get_by_label('Khách đồng ý lưu hồ sơ da',exact=True).check();form.locator('select').select_option('Oily')
    form.get_by_label('Tình trạng da',exact=True).fill('Thông tin giả lập: da dầu');form.get_by_label('Nhu cầu tư vấn',exact=True).fill('Thông tin giả lập: làm sạch dịu nhẹ')
    form.get_by_role('button',name='Lưu hồ sơ da',exact=True).click();cskh.get_by_text('Đã lưu hồ sơ da với sự đồng ý của khách.',exact=True).wait_for()
    cskh.screenshot(path=str(args.output/'kh01-skin-consent-saved.png'),full_page=True);result['screenshots'].append('kh01-skin-consent-saved.png')
    step='KH01-convert';deal=customer_and_deal(conv,'KH01');data=refresh(cskh,conv);check(data['crm02']['skin_profile']['deal']==deal,'skin profile retained across native conversion')
    view(cskh,conv,'kh01-converted')
    handoff(cskh,conv,'Sales','sales');catalog=rpc(sales,'workspace.catalog',{'conversation':conv});product=catalog[0]['name']
    view(sales,conv,'kh01-sales-products')
    stage(sales,conv,'deal','Demo/Making');q1=quote(sales,conv,product,1);contact(sales,conv,'TEST - DEMO: báo giá lần một')
    inbound(sales,peer,'TEST - DEMO: Nhờ điều chỉnh số lượng báo giá.');q2=quote(sales,conv,product,2)
    check(q1['quote']!=q2['quote'],'KH01 quotation revision preserves both snapshots');stage(sales,conv,'deal','Negotiation')
    view(sales,conv,'kh01-quotation-revised');stage(sales,conv,'deal','Ready to Close');created=order(sales,conv,product)
    row=rpc(sales,'workspace.order_detail',{'conversation':conv,'order':created['order']});check(row['payment_status']=='Pending','KH01 ready order remains unpaid')
    view(sales,conv,'kh01-order-pending')
    rpc(sales,'commerce.send_confirmation',{'conversation':conv,'order':created['order'],'request_id':uuid.uuid4().hex})
    handoff(sales,conv,'Cashier','cashier',created['order'])
    payment_request=rpc(pages['cashier'],'payments.create_request',{'conversation':conv,'order':created['order'],'method':'Bank Transfer','request_id':uuid.uuid4().hex})
    binary(pages['cashier'],'payments.download_qr',{'conversation':conv,'order':created['order'],'request':payment_request['request_id']},b'\x89PNG')
    rpc(pages['cashier'],'payments.send_request',{'conversation':conv,'order':created['order'],'request':payment_request['request_id']})
    view(pages['cashier'],conv,'kh01-cashier-payment-request')
    handoff(sales,conv,'Warehouse','warehouse',created['order']);shipping(conv,created['order'])
    row=get(manager,'HSK Order',created['order']);row['status']='Completed';save(manager,row,True)
    d=get(manager,'CRM Deal',deal);d['status']='Won';save(manager,d,True)
    step='KH01-cashier';pay(conv,created,row['grand_total']);view(pages['warehouse'],conv,'kh01-paid-awaiting-delivery')
    step='KH01-delivery';delivered(conv,created['order'],'Delivered');data=refresh(cskh,conv)
    check(data['workflow']['deal']['status']=='Won' and data['orders'][0]['status']=='Completed','KH01 two proofs complete Order and Deal')
    view(cskh,conv,'kh01-delivered-completed-won')
    view(cskh,conv,'kh01-aftercare');task=next(t for t in data['crm02']['tasks'] if t['purpose']=='aftercare')
    contact(cskh,conv,'TEST - DEMO: Hasaki cảm ơn bạn, sản phẩm sử dụng có phù hợp không?')
    inbound(cskh,peer,'TEST - DEMO: Đã nhận hàng; cần bộ phận xử lý khiếu nại tư vấn thêm.')
    rpc(cskh,'crm02.complete_task',{'conversation':conv,'task':task['name'],'outcome':'TEST feedback received; complaint handoff recorded for Nghi','complaint':1})
    check(refresh(cskh,conv)['crm02']['phase']=='Closed','KH01 outcome closes aftercare');result['scenarios']['KH01']='Passed HTTP + consent UI'
    view(cskh,conv,'kh01-aftercare-closed')
    step='KH02';conv,peer=intake('KH02');contact(cskh,conv);data=refresh(cskh,conv);deadline=data['crm02']['wait_until']
    view(cskh,conv,'kh02-waiting');result['scenarios']['KH02']='Waiting for real scheduler; ORM injected-clock cycle separately Passed';result['kh02']={'conversation':conv,'peer':peer,'deadline':deadline}
    step='KH03';conv,peer=intake('KH03');contact(cskh,conv);inbound(cskh,peer,'TEST - DEMO: Tôi chưa sẵn sàng mua.');stage(cskh,conv,'lead','Nurture');view(cskh,conv,'kh03-nurture');result['scenarios']['KH03']='Passed HTTP + actual UI'
    step='KH04';conv,peer=intake('KH04');stage(cskh,conv,'lead','Unqualified',lost_reason='Other',lost_notes='TEST không phù hợp nhu cầu');view(cskh,conv,'kh04-unqualified');result['scenarios']['KH04']='Passed HTTP + actual UI'
    step='KH05';conv,peer=intake('KH05');customer_and_deal(conv,'KH05');handoff(cskh,conv,'Sales','sales');quote(sales,conv,product,1);stage(sales,conv,'deal','Negotiation')
    stage(sales,conv,'deal','Lost',lost_reason='Other',lost_notes='TEST khách từ chối báo giá rõ ràng');view(sales,conv,'kh05-lost');result['scenarios']['KH05']='Passed HTTP + actual UI'
    step='KH06';conv,peer=intake('KH06');check(not rpc(cskh,'crm02.save_skin_profile',{'conversation':conv,'consent':0,'allergies':'Must not store'})['stored'],'KH06 declined consent stores nothing')
    customer_and_deal(conv,'KH06');handoff(cskh,conv,'Sales','sales');created=order(sales,conv,product);handoff(sales,conv,'Cashier','cashier',created['order']);handoff(sales,conv,'Warehouse','warehouse',created['order']);shipping(conv,created['order'])
    row=get(manager,'HSK Order',created['order']);pay(conv,created,row['grand_total']/2);delivered(conv,created['order'],'Failed')
    current=get(manager,'HSK Order',created['order']);check(current['status']=='Shipping' and current['payment_status']=='Pending','KH06 partial payment and failed delivery stay open')
    view(pages['warehouse'],conv,'kh06-delivery-exception');result['scenarios']['KH06']='Passed HTTP + actual UI'
    step='tracking';page=manager;open_crm(page,BASE_URL+'/crm/social-tracking',wait_until='domcontentloaded');page.locator('.hsk-kpi').first.wait_for(timeout=30000)
    page.get_by_role('button',name='Bộ lọc Tracking',exact=True).click();page.get_by_label(re.compile('^Dữ liệu')).select_option('demo')
    with page.expect_response(lambda response:'hasaki_social_inbox.tracking.dashboard' in response.url and 'scope=demo' in response.url) as tracking_response:
        page.get_by_role('button',name='Áp dụng',exact=True).click()
    metrics=tracking_response.value.json()['message'];check(metrics['current']['conversations']>=6 and metrics['current']['received']>=6,'DEMO Tracking counts completed scenario messages')
    page.get_by_role('button',name='Áp dụng',exact=True).wait_for(state='visible');page.wait_for_timeout(500)
    page.screenshot(path=str(args.output/'crm02-tracking.png'),full_page=True);result['screenshots'].append('crm02-tracking.png')
    step='KH02-real-scheduler-followup'
    pending=result['kh02'];conv=pending['conversation'];started=time.monotonic()
    while time.monotonic()-started<240:
        data=refresh(cskh,conv);tasks=[t for t in data['crm02']['tasks'] if t['purpose']=='followup' and t['status']!='Done']
        if data['crm02']['phase']=='Follow-up Due' and tasks:
            notices=rpc(cskh,'frappe.client.get_list',{'doctype':'CRM Notification','filters':{'reference_name':tasks[0]['name'],'message':'CRM02: đến lịch liên hệ lại'},'fields':['name']})
            if notices:break
        time.sleep(5)
    else:raise RuntimeError('Real scheduler did not create and remind KH02 follow-up within 240 seconds')
    check(len(tasks)==1 and len(notices)==1,'KH02 real cron creates one follow-up and one due notification')
    view(cskh,conv,'kh02-followup-due');contact(cskh,conv,'TEST - DEMO: Liên hệ lại theo lịch CRM02, lần duy nhất.')
    check(refresh(cskh,conv)['crm02']['followups']==1,'KH02 actual successful retry increments once')
    step='KH02-real-scheduler-nurture';started=time.monotonic()
    while time.monotonic()-started<180:
        data=refresh(cskh,conv)
        if data['crm02']['phase']=='Nurture':break
        time.sleep(5)
    else:raise RuntimeError('Real scheduler did not finish KH02 as Nurture within 180 seconds')
    check(data['workflow']['lead']['status']=='Nurture' and not [t for t in data['crm02']['tasks'] if t['purpose']=='followup' and t['status']!='Done'],'KH02 exhausted retry closes its task and retains Lead Nurture')
    view(cskh,conv,'kh02-nurture');result['scenarios']['KH02']='Passed real cron + HTTP retry + actual UI'
    check(not result['page_errors'],'no Vue runtime errors');result['status']='Partial' if 'Waiting' in result['scenarios']['KH02'] else 'Passed'
except Exception as e:
    result.update(status='Failed',step=step,error_type=type(e).__name__,reason=str(e)[:250] if isinstance(e,(RuntimeError,AssertionError)) else 'Transport/UI failure; sensitive transport details suppressed')
    try:pages.get('cskh',next(iter(pages.values()))).screenshot(path=str(args.output/'failure.png'),full_page=True)
    except Exception:pass
finally:
    (args.output/'ledger.json').write_text(json.dumps(ledger,indent=2,ensure_ascii=False));(args.output/'result.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
    if browser:browser.close()
    if pw:pw.stop()
print(json.dumps(result,ensure_ascii=False))
