"""Final UI/validation evidence for the exact synthetic six-scenario ledger.

Requires test_crm02_acceptance_browser.py evidence; refuses production. Secrets
are read from the installer-owned isolated site's private files, never printed.
"""
import argparse,json,re,subprocess,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL,BENCH,SITE,CONTAINER,open_crm

p=argparse.ArgumentParser();p.add_argument('--browser',required=True);p.add_argument('--prior-run',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--production-acceptance',action='store_true');args=p.parse_args()
if SITE=='crm.localhost' and not args.production_acceptance:raise SystemExit('Existing-site acceptance requires explicit approval and private TEST scope')
ledger=json.loads((args.prior_run/'ledger.json').read_text());assert ledger['site']==SITE and len(ledger['conversations'])==6
args.output.mkdir(parents=True,exist_ok=True);result={'checks':[],'screenshots':[],'page_errors':[],'provider_calls':0};step='private-logins';browser=None;pw=None
def check(ok,label):
    if not ok:raise AssertionError(label)
    result['checks'].append(label)
def private(name):
    r=subprocess.run(['docker','exec',CONTAINER,'cat',BENCH+'/sites/'+SITE+'/private/'+name],capture_output=True,text=True,encoding='utf-8')
    if r.returncode:raise RuntimeError('Isolated private logins unavailable')
    return json.loads(r.stdout)
def rpc(page,method,values):
    method=method if method.startswith('frappe.') else 'hasaki_social_inbox.'+method
    r=page.evaluate('''async ({method,values})=>{
      const read=method.endsWith('workspace.detail')||method.endsWith('workspace.order_detail')||method==='frappe.client.get';
      const params=new URLSearchParams(Object.entries(values).map(([k,v])=>[k,typeof v==='object'?JSON.stringify(v):String(v)]));
      const r=await fetch('/api/method/'+method+(read?'?'+params:''),{method:read?'GET':'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Frappe-CSRF-Token':window.csrf_token||''},...(read?{}:{body:JSON.stringify(values)})});
      const body=await r.json();return {status:r.status,error:body.exc_type,value:body.message};
    }''',{'method':method,'values':values})
    return r
def value(page,method,args):
    r=rpc(page,method,args);check(r['status']==200,'HTTP '+method);return r['value']
def workflow(page,conv):
    open_crm(page,BASE_URL+'/crm/messenger?mode=Demo&conversation='+conv,wait_until='domcontentloaded');page.locator('.hsk-composer').wait_for(timeout=30000)
    page.get_by_role('button',name='Thao tác hội thoại',exact=True).click();page.get_by_role('button',name='Hồ sơ & tiến trình',exact=True).click()
    page.get_by_text('Điều phối tư vấn',exact=True).wait_for(timeout=20000)
def shot(page,name):page.screenshot(path=str(args.output/name),full_page=True);result['screenshots'].append(name)
try:
    if SITE=='crm.localhost':
        grant=private('crm02_acceptance_scope.json');check(grant['site']==SITE and grant['peer_prefix']=='crm02-'+ledger['run']+'-','private grant matches exact TEST ledger')
    logins={'manager':private('crm02_acceptance_manager.json' if SITE=='crm.localhost' else 'hasaki_demo_login.json'),**private('crm02_demo_logins.json')}
    pw=sync_playwright().start();browser=pw.chromium.launch(headless=True,executable_path=args.browser);pages={}
    for role in ('manager','warehouse','cskh'):
        ctx=browser.new_context(viewport={'width':1600,'height':1150});login=logins[role]
        check(ctx.request.post(BASE_URL+'/api/method/login',form={'usr':login['user'],'pwd':login['password']}).status==200,'real role login '+role)
        pages[role]=ctx.new_page();pages[role].on('pageerror',lambda error:result['page_errors'].append(type(error).__name__))
    manager=pages['manager'];conv=ledger['conversations'][5];workflow(manager,conv)
    step='native-validation';data=value(manager,'workspace.detail',{'conversation':conv});order=data['orders'][0]['name']
    row=value(manager,'frappe.client.get',{'doctype':'HSK Order','name':order});check(row['status']=='Shipping' and row['payment_status']=='Pending','KH06 initial exception retained')
    row['status']='Completed';r=rpc(manager,'frappe.client.save',{'doc':row});check(r['status']>=400 and r['error']=='ValidationError','native HTTP Completed rejected by business validation')
    deal=value(manager,'frappe.client.get',{'doctype':'CRM Deal','name':data['conversation']['deal']});deal['status']='Won'
    r=rpc(manager,'frappe.client.save',{'doc':deal});check(r['status']>=400 and r['error']=='ValidationError','native HTTP Won rejected by business validation')
    step='warehouse-delivery-ui';warehouse=pages['warehouse'];workflow(warehouse,conv)
    warehouse.get_by_text('Kết quả giao nhận đã ghi nhận',exact=True).wait_for(timeout=30000)
    modal=warehouse.get_by_role('dialog');step='warehouse-select-result';modal.get_by_label(re.compile('^Kết quả')).select_option('Failed')
    note='TEST - DEMO: Warehouse UI confirmed failed delivery; no actual shipment.'
    step='warehouse-fill-result';modal.get_by_label('Ghi nhận bàn giao',exact=True).fill(note);modal.get_by_label(re.compile('^Đã xác nhận kết quả giao nhận')).check()
    with warehouse.expect_response(lambda r:'hasaki_social_inbox.crm02.record_delivery' in r.url) as response:
        modal.get_by_role('button',name='Lưu kết quả giao nhận',exact=True).click()
    check(response.value.status==200 and response.value.json()['message']['order_completed'] is False,'warehouse form submits failed delivery without completing order')
    warehouse.get_by_text('Đã lưu kết quả giao nhận. Hệ thống chỉ hoàn tất khi đã đối soát đủ tiền.',exact=True).wait_for()
    current=value(warehouse,'workspace.order_detail',{'conversation':conv,'order':order})
    check(current['status']=='Shipping' and current['payment_status']=='Pending' and current['delivery_result']['status']=='Failed','UI result agrees with persisted Order Payment and delivery')
    warehouse.get_by_text(note,exact=True).first.wait_for();shot(warehouse,'kh06-delivery-recorded-ui.png')
    step='skin-profile-ui';cskh=pages['cskh'];workflow(cskh,ledger['conversations'][0])
    labels=cskh.locator('.hsk-task').all_text_contents()
    check(any('Chăm sóc sau mua' in label for label in labels) and not any(re.search(r'\b[a-f0-9]{64}\b',label) for label in labels),'task labels show business purpose without opaque conversation hashes')
    cskh.get_by_role('button',name='Hồ sơ da khách hàng',exact=True).click()
    check(cskh.get_by_label('Khách đồng ý lưu hồ sơ da',exact=True).is_checked(),'consent preserved after Contact Deal Order and aftercare')
    check(cskh.get_by_role('dialog').locator('form select').input_value()=='Oily','saved skin type displayed after conversion');shot(cskh,'kh01-skin-profile-retained.png')
    step='product-quote-order-ui';conv=ledger['conversations'][0]
    open_crm(manager,BASE_URL+'/crm/messenger?mode=Demo&conversation='+conv,wait_until='domcontentloaded');manager.locator('.hsk-composer').wait_for(timeout=30000)
    manager.get_by_role('button',name='Chọn sản phẩm tư vấn',exact=True).click();manager.locator('.hsk-catalog-product').first.wait_for(timeout=20000)
    check(manager.locator('.hsk-catalog-product').count()>0,'native product picker displays existing CRM Products');shot(manager,'kh01-product-catalog-ui.png')
    manager.locator('.hsk-catalog-product').first.get_by_role('button',name='Thêm vào đơn',exact=True).click()
    manager.get_by_role('dialog').get_by_role('button',name='Đóng',exact=True).click()
    manager.locator('.hsk-order-builder').get_by_label('Đã xác nhận thông tin khách hàng',exact=True).check()
    check(manager.locator('.hsk-product-table tbody tr').count()==1,'native cart selects one Product without creating another Order')
    manager.get_by_role('button',name='Báo giá',exact=True).click();modal=manager.get_by_role('dialog')
    with manager.expect_response(lambda r:'hasaki_social_inbox.workflow.preview_quote' in r.url) as quote_response:
        modal.get_by_role('button',name=re.compile('^Lập báo giá từ')).click()
    check(quote_response.value.status==200,'quote preview UI uses server pricing without changing completed Deal')
    modal.get_by_role('button',name='Lưu báo giá vào cơ hội',exact=True).wait_for();shot(manager,'kh01-quote-preview-ui.png')
    quotes=modal.locator('select');quotes.wait_for();options=quotes.locator('option').evaluate_all('(nodes)=>nodes.map(n=>n.value).filter(Boolean)')
    check(len(options)==2,'two immutable quotation revisions remain available in UI');quotes.select_option(options[0])
    with manager.expect_download() as downloaded:modal.get_by_role('button',name='Tải PDF',exact=True).click()
    check(Path(downloaded.value.path()).read_bytes().startswith(b'%PDF-'),'quotation PDF downloads through native UI')
    modal.get_by_role('button',name='Đóng',exact=True).click()
    manager.locator('.hsk-customer-panel').get_by_role('button',name='Quản lý',exact=True).click()
    paymodal=manager.get_by_role('dialog',name='Thanh toán đơn hàng',exact=True)
    paymodal.get_by_role('button',name='Lịch sử & chứng từ',exact=True).click();paymodal.locator('.hsk-payment-row').first.wait_for(timeout=20000)
    shot(manager,'kh01-payment-history-ui.png');paymodal.get_by_role('button',name='Đóng',exact=True).click()
    data=value(manager,'workspace.detail',{'conversation':conv});order=data['orders'][0]['name']
    manager.locator('.hsk-customer-panel').get_by_role('button',name=order,exact=True).click()
    manager.get_by_role('heading',name=order,exact=True).wait_for(timeout=30000)
    manager.locator('.hsk-order-timeline li').first.wait_for(timeout=30000)
    check(manager.locator('.hsk-order-timeline li').count()>=4,'dedicated Order UI preserves native status history');shot(manager,'kh01-order-detail-ui.png')
    step='tracking-ui';open_crm(manager,BASE_URL+'/crm/social-tracking',wait_until='domcontentloaded');manager.locator('.hsk-kpi').first.wait_for(timeout=30000)
    manager.get_by_role('button',name='Bộ lọc Tracking',exact=True).click();manager.get_by_label(re.compile('^Dữ liệu')).select_option('demo')
    with manager.expect_response(lambda r:'hasaki_social_inbox.tracking.dashboard' in r.url and 'scope=demo' in r.url) as response:
        manager.get_by_role('button',name='Áp dụng',exact=True).click()
    metrics=response.value.json()['message'];check(metrics['current']['conversations']>=6 and metrics['current']['received']>=6,'Tracking real HTTP includes six scenarios')
    manager.wait_for_function("!document.querySelector('.hsk-tracking-filters .hsk-primary').disabled");shot(manager,'crm02-tracking-final.png')
    result['tracking_current']=metrics['current'];check(not result['page_errors'],'no Vue runtime errors');result['status']='Passed'
except Exception as error:
    result.update(status='Failed',step=step,error_type=type(error).__name__,reason=str(error)[:200] if isinstance(error,(RuntimeError,AssertionError)) else 'UI/transport details suppressed')
    try:
        page=pages.get('warehouse',manager);page.screenshot(path=str(args.output/'failure.png'),full_page=True)
        if step=='warehouse-delivery-ui':
            probe=rpc(page,'workspace.order_detail',{'conversation':conv,'order':order})
            result['order_detail_probe']={k:probe.get(k) for k in ('status','error')}
            if probe.get('value'):result['order_detail_projection_keys']=sorted(probe['value'])
    except Exception:pass
finally:
    (args.output/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    if browser:browser.close()
    if pw:pw.stop()
print(json.dumps(result,ensure_ascii=False))
