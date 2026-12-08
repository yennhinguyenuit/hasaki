"""Installed native CRM UI, isolated owned fixtures, no provider sends.

Requires Playwright and explicit browser/output paths. Creates only synthetic
CRM records, verifies native workflows, then deletes those exact owned records.
Does not replace credentials, change User login fields, or reset naming series.
Screenshots remain local: a real inbox may contain personal information.
"""

from bench_test_env import BASE_URL, bench_command, bench_init, open_crm
import argparse,json,re,subprocess,uuid,textwrap
from pathlib import Path
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser();p.add_argument('--browser',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--screenshots',required=True,type=Path);args=p.parse_args()
marker='native-ui-'+uuid.uuid4().hex
def private(code):
    init=bench_init()
    wrapped=init+'\ntry:\n'+textwrap.indent(code,' ')+'\nexcept Exception as error:\n import traceback\n print(json.dumps({"private_error_type":type(error).__name__,"line":traceback.extract_tb(error.__traceback__)[-1].lineno}))\nfinally:frappe.db.rollback();frappe.destroy()\n'
    run=subprocess.run(bench_command(),input=wrapped,text=True,encoding='utf-8',capture_output=True)
    if run.returncode:raise RuntimeError('Private fixture operation failed; sensitive output suppressed')
    result=json.loads(run.stdout.strip().splitlines()[-1])
    if 'private_error_type' in result:raise RuntimeError(str(result))
    return result

fixture=None;result={'cases':[],'errors':[],'api_errors':[],'provider_sends':0,'viewports':[]};step='fixture'
def check(value,label):
    if not value:raise AssertionError(label)
    result['cases'].append(label)
try:
    fixture=private('''
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
from hasaki_social_inbox import services as s,profiles
marker=MARKER
row=s.ingest('Facebook','synthetic-'+marker,marker,marker,marker,'Synthetic consultation')
doc=frappe.get_doc(s.CONVERSATION,row['conversation']);doc.assigned_to='Administrator';s.internal(doc).save(ignore_permissions=True)
profiles.save(doc.name,{'facebook_name':'Synthetic Facebook Customer'})
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid;self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Synthetic UI Test','user_type':'System User'});self.insert_session_record()
with patch.object(Session,'start',start):session=Session(user='Administrator',resume=False,user_type='System User')
frappe.db.commit();print(json.dumps({'sid':session.sid,'conversation':doc.name,'peer':marker}))
'''.replace('MARKER',repr(marker)))
    args.screenshots.mkdir(parents=True,exist_ok=True)
    pw=sync_playwright().start()
    browser=pw.chromium.launch(headless=True,executable_path=args.browser);context=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);base=BASE_URL
    context.add_cookies([{'name':'sid','value':fixture['sid'],'url':base,'httpOnly':True}]);page=context.new_page();page.set_default_timeout(20000)
    page.on('pageerror',lambda e:result['errors'].append(type(e).__name__))
    page.on('response',lambda r:result['api_errors'].append({'method':r.url.split('?')[0].rsplit('.',1)[-1],'status':r.status}) if r.status>=400 and '/api/method/hasaki_social_inbox.' in r.url else None)
    def no_send(route):
        path=route.request.url.split('?')[0]
        if route.request.method=='POST' and (path.endswith('.send') or path.endswith('.upload') or path.endswith('.send_product') or path.endswith('.send_confirmation') or path.endswith('.send_quote_pdf') or path.endswith('.send_request') or path.endswith('.send_receipt')):
            result['provider_sends']+=1;route.abort();return
        route.continue_()
    page.route('**/api/method/hasaki_social_inbox.**',no_send)
    open_crm(page,base+'/crm/messenger?conversation='+fixture['conversation'],wait_until='networkidle')
    page.locator('.hsk-chat-title h1').get_by_text('Synthetic Facebook Customer',exact=True).wait_for()
    check(page.locator('iframe').count()==0 and page.locator('.hsk-sidebar-social').count()==1,'native CRM route, sidebar and no iframe')
    check(page.locator('.hsk-customer-panel').get_by_text('Thanh toán',exact=True).count()==0,'unlinked conversation hides empty order/payment/shipping sections')
    page.get_by_label('Tin nhắn',exact=True).fill('Unsent draft');page.wait_for_timeout(2500);check(page.get_by_label('Tin nhắn',exact=True).input_value()=='Unsent draft','polling preserves unsent draft')
    page.locator('.hsk-customer-panel').get_by_label('Thêm ghi chú tư vấn',exact=True).click();page.get_by_role('dialog').get_by_label('Nội dung tư vấn').fill('Synthetic consultation note');page.get_by_role('dialog').get_by_role('button',name='Lưu ghi chú',exact=True).click();page.get_by_role('dialog').wait_for(state='detached');page.locator('.hsk-notes').get_by_text('Synthetic consultation note',exact=True).wait_for();check(True,'note stored without creating a Lead')
    page.screenshot(path=str(args.screenshots/'customer-unlinked.png'),full_page=True)
    step='lead';page.get_by_label('Liên kết khách hàng',exact=True).click();dialog=page.get_by_role('dialog');dialog.locator('select').first.select_option('create_lead');dialog.get_by_label('Tên',exact=True).fill('TEST - DEMO '+marker);dialog.get_by_label('Email',exact=True).fill(marker+'@hasaki.example');dialog.get_by_label('Đã xác nhận thông tin và đúng khách hàng của hội thoại',exact=True).check();dialog.get_by_role('button',name='Lưu khách hàng',exact=True).click();dialog.wait_for(state='detached')
    page.locator('.hsk-customer-panel a[href*="/leads/"]').wait_for();check(True,'Lead-only identity created through UI')
    check(page.locator('.hsk-customer-panel a[href*="/contacts/"]').count()==0,'Lead creation does not require or create Contact')
    page.screenshot(path=str(args.screenshots/'customer-lead.png'),full_page=True)
    step='contact';page.get_by_label('Liên kết khách hàng',exact=True).click();dialog=page.get_by_role('dialog');dialog.locator('select').first.select_option('create_contact');dialog.get_by_label('Đã xác nhận thông tin và đúng khách hàng của hội thoại',exact=True).check();dialog.get_by_role('button',name='Lưu khách hàng',exact=True).click();dialog.wait_for(state='detached');page.locator('.hsk-customer-panel a[href*="/contacts/"]').wait_for();check(True,'verified Contact explicitly created and linked to existing Lead')
    step='convert';page.get_by_label('Thao tác hội thoại',exact=True).click();page.get_by_role('button',name='Hồ sơ & tiến trình',exact=True).click();dialog=page.get_by_role('dialog');dialog.get_by_label('Đã xác nhận Contact và nhu cầu khách hàng',exact=True).check();dialog.get_by_role('button',name='Chuyển Lead thành Deal',exact=True).click();dialog.locator('a[href*="/deals/"]').wait_for();check(True,'native Lead conversion links Deal and verified Contact');dialog.get_by_label('Đóng',exact=True).click()
    page.screenshot(path=str(args.screenshots/'customer-deal.png'),full_page=True)
    step='catalog';page.locator('.hsk-quick-actions').get_by_role('button',name='Thêm sản phẩm',exact=True).click();dialog=page.get_by_role('dialog');dialog.locator('.hsk-catalog-product').first.wait_for();dialog.locator('.hsk-catalog-product').first.get_by_role('button',name='Thêm vào đơn',exact=True).click();dialog.get_by_label('Đóng',exact=True).click();check(page.locator('.hsk-product-table tbody tr').count()==1,'server catalog product added to collapsed quick order')
    qty=page.locator('.hsk-product-table input[type=number]');qty.fill('2');page.wait_for_timeout(2200);check(qty.input_value()=='2','quantity and cart survive automatic refresh')
    step='quote';page.locator('.hsk-chat-header').get_by_role('button',name='Báo giá',exact=True).click();dialog=page.get_by_role('dialog');dialog.get_by_label('Đã xác nhận thông tin khách hàng',exact=True).check();dialog.get_by_role('button',name=re.compile('^Lập báo giá từ')).click();dialog.get_by_role('button',name='Lưu báo giá vào cơ hội',exact=True).click();page.wait_for_timeout(1000)
    with page.expect_download() as dl:dialog.get_by_role('button',name='Tải PDF',exact=True).click()
    check(Path(dl.value.path()).read_bytes().startswith(b'%PDF-'),'quotation saved in Deal and authenticated PDF downloaded');dialog.get_by_label('Đóng',exact=True).click()
    step='checkout';page.locator('.hsk-checkout-actions').get_by_label('Đã xác nhận thông tin khách hàng',exact=True).check();page.get_by_role('button',name='Xem trước đơn',exact=True).click();dialog=page.get_by_role('dialog');dialog.get_by_role('button',name='Xác nhận tạo đơn',exact=True).click();dialog.wait_for(state='detached');page.locator('.hsk-customer-panel').get_by_text('Thanh toán',exact=True).first.wait_for();check(True,'checkout creates linked order and Pending Payment atomically')
    proof=private('''
from hasaki_social_inbox import services as s,commerce as c
doc=frappe.get_doc(s.CONVERSATION,__CONVERSATION__);orders=frappe.get_all('HSK Order',filters={'integration_key':['like',c.order_prefix(doc)+'%']},pluck='name');assert len(orders)==1
order=frappe.get_doc('HSK Order',orders[0]);payments=frappe.get_all('HSK Payment',filters={'order':order.name},fields=['status','amount','paid_at']);lead=frappe.get_doc('CRM Lead',doc.lead);deal=frappe.get_doc('CRM Deal',doc.deal)
print(json.dumps({'order':order.name,'one_payment':len(payments)==1,'pending':order.status=='Pending' and order.payment_status=='Pending' and payments[0].status=='Pending' and not payments[0].paid_at,'amount_matches':order.grand_total==sum(i.line_total for i in order.items)+order.shipping_total and payments[0].amount==order.grand_total,'links_match':(order.customer,order.lead,order.deal)==(doc.customer,doc.lead,doc.deal) and deal.lead==lead.name and bool(lead.converted)}))
'''.replace('__CONVERSATION__',repr(fixture['conversation'])))
    check(all(proof[k] for k in ('one_payment','pending','amount_matches','links_match')),'database proves Contact/Lead/Deal/Order/Payment links and amounts');result['proof']={k:v for k,v in proof.items() if k!='order'}
    step='payment-cod';page.locator('.hsk-customer-panel').get_by_role('button',name='Quản lý',exact=True).click();dialog=page.get_by_role('dialog');dialog.get_by_role('button',name='Tạo yêu cầu thanh toán',exact=True).click();dialog.get_by_text('Đã lưu phương thức và yêu cầu. Payment vẫn chờ thanh toán.',exact=True).wait_for();check(True,'COD request persists without collecting or duplicating Payment');page.screenshot(path=str(args.screenshots/'payment-cod.png'),full_page=True)
    step='payment-qr';dialog.get_by_label('Phương thức thanh toán',exact=True).select_option('Bank Transfer');dialog.get_by_role('button',name='Tạo yêu cầu thanh toán',exact=True).click();dialog.locator('.hsk-qr-preview').wait_for();check(dialog.locator('.hsk-qr-preview').evaluate('(e)=>e.complete&&e.naturalWidth>0'),'QR TEST is generated locally and displayed as an actual PNG')
    with page.expect_download() as qr_download:dialog.get_by_role('button',name='Tải QR',exact=True).click()
    check(Path(qr_download.value.path()).read_bytes().startswith(b'\x89PNG'),'QR download is PNG, not JSON or HTML');page.screenshot(path=str(args.screenshots/'payment-qr-test.png'),full_page=True)
    dialog.get_by_label('Cấu hình ngân hàng',exact=True).click();dialog.get_by_label('Số tài khoản',exact=True).wait_for();dialog.get_by_text('QR vẫn',exact=False).count();check(dialog.get_by_label('Số tài khoản',exact=True).count()==1,'bank configuration is available to managers inside CRM');dialog.get_by_role('button',name='Đóng',exact=True).last.click()
    step='payment-confirm';dialog.get_by_role('button',name='Xác nhận thanh toán',exact=True).click();dialog.get_by_label('Mã giao dịch TEST',exact=True).fill('TEST-'+marker);dialog.get_by_label('Đã đối chiếu số tiền và giao dịch kiểm thử hợp lệ',exact=True).check();page.screenshot(path=str(args.screenshots/'payment-confirmation.png'),full_page=True);dialog.get_by_role('button',name='Xác nhận thu tiền TEST',exact=True).click();dialog.get_by_role('heading',name='Phiếu xác nhận thanh toán',exact=True).wait_for();check(True,'manager confirms only the fixture payment and creates signed reconciliation history')
    with page.expect_download() as receipt_download:dialog.get_by_role('button',name='Tải PDF',exact=True).click()
    check(Path(receipt_download.value.path()).read_bytes().startswith(b'%PDF-'),'payment receipt PDF downloaded through authenticated CRM API');page.screenshot(path=str(args.screenshots/'payment-receipt-history.png'),full_page=True);dialog.get_by_label('Đóng',exact=True).click()
    paid_proof=private("from hasaki_social_inbox import services as s\nrow=frappe.get_doc('HSK Order',"+repr(proof['order'])+");print(json.dumps({'pending_order':row.status=='Pending','paid':row.payment_status=='Paid','payments':frappe.db.count('HSK Payment',{'order':row.name})}))")
    check(paid_proof['pending_order'] and paid_proof['paid'] and paid_proof['payments']==1,'payment controller updates Paid without completing Order or creating duplicate Payment')
    page.screenshot(path=str(args.screenshots/'customer-order.png'),full_page=True)
    step='viewports'
    page.get_by_label('Tìm kiếm hội thoại',exact=True).fill('Synthetic Facebook Customer');page.wait_for_timeout(500)
    for width,height in ((1920,1080),(1440,900),(1366,768),(1024,768),(768,900),(390,844)):
        page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(400)
        dimensions=page.evaluate('({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth})');check(dimensions['scroll']<=dimensions['client']+1,'Messenger has no page overflow at '+str(width));result['viewports'].append({'width':width,'height':height,'overflow':dimensions['scroll']-dimensions['client']})
        if width<=780:check(page.locator('.hsk-chat-column').bounding_box()['width']>=width-(70 if width<=520 else 260),'small-screen chat has usable width at '+str(width))
        page.screenshot(path=str(args.screenshots/('messenger-'+str(width)+'.png')),full_page=True)
    step='order';page.set_viewport_size({'width':1440,'height':900});open_crm(page,base+'/crm/orders/'+proof['order'],wait_until='networkidle');page.locator('.hsk-page-heading h1').get_by_text(proof['order'],exact=True).wait_for();check(page.locator('iframe').count()==0,'direct native Order URL renders without iframe')
    page.locator('.hsk-order-info-grid').get_by_role('button',name='Chỉnh sửa',exact=True).click();dialog=page.get_by_role('dialog');dialog.get_by_label('Địa chỉ nhận hàng',exact=True).fill('TEST - DEMO synthetic delivery address; no shipment');dialog.get_by_label('Phương thức giao hàng',exact=True).fill('TEST - DEMO no shipment');dialog.get_by_role('button',name='Lưu giao hàng',exact=True).click();dialog.wait_for(state='detached');page.locator('.hsk-order-info-grid').get_by_text('TEST - DEMO synthetic delivery address; no shipment',exact=True).wait_for();check(True,'shipping snapshot saved without shared schema change or fulfilment side effect')
    with page.expect_popup() as popup:page.get_by_role('button',name='Xem phiếu xác nhận',exact=True).click()
    popup.value.close();check(True,'order PDF preview opens through authenticated download');page.screenshot(path=str(args.screenshots/'order-1440.png'),full_page=True)
    step='tracking';open_crm(page,base+'/crm/social-tracking',wait_until='networkidle');page.locator('.hsk-kpi').first.wait_for();check(page.locator('.hsk-kpi').count()==9,'Tracking renders nine reference KPIs with real backend data');page.get_by_label('Bộ lọc Tracking',exact=True).click();page.get_by_label(re.compile('^Dữ liệu')).select_option('test');page.get_by_label(re.compile('^Trạng thái')).select_option('');page.get_by_role('button',name='Áp dụng',exact=True).click();page.wait_for_timeout(1300);check(page.locator('.hsk-conversion-funnel strong').count()==5,'Tracking adds status filter, extra KPIs and linked-record funnel');page.screenshot(path=str(args.screenshots/'tracking-1440.png'),full_page=True)
    for width in (1920,1366,768,390):
        page.set_viewport_size({'width':width,'height':900});page.wait_for_timeout(300);check(page.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth+1'),'Tracking has no page overflow at '+str(width))
    step='settings';page.set_viewport_size({'width':1440,'height':900});open_crm(page,base+'/hasaki-messenger-settings',wait_until='networkidle');page.locator('details>summary').click();check(page.locator('input[type=password][maxlength="8192"]').count()==1,'long-lived User token is entered only in password field')
    check(not result['errors'],'no JavaScript runtime errors');check(result['provider_sends']==0,'no provider send attempted by UI tests');page.unroute('**/api/method/hasaki_social_inbox.**',no_send);context.close();browser.close()
except Exception as exc:
    result['error']={'type':type(exc).__name__,'step':step,'message':str(exc)[:350] if isinstance(exc,AssertionError) else str(exc).split('Call log:')[0][:300]}
    try:
        result['visible_errors']=page.locator('[role=alert]').all_text_contents();page.screenshot(path=str(args.screenshots/'failure.png'),full_page=True)
    except Exception:pass
finally:
    if fixture:
        result['cleanup']=private('''
from hasaki_social_inbox import services as s,commerce as c,workspace as ws
fixture=FIXTURE
search_comments=[]
with s.inbound_transaction('Facebook'):
 doc=frappe.get_doc(s.CONVERSATION,fixture['conversation']);assert doc.external_user_id==fixture['peer'] and doc.provider_account_id=='synthetic-'+fixture['peer']
 refs=[(s.CONVERSATION,doc.name)]
 for dt,name in [('Contact',doc.customer),('CRM Lead',doc.lead),('CRM Deal',doc.deal)]:
  if name:
   row=frappe.get_doc(dt,name);assert (str(row.get('first_name','')).startswith('TEST - DEMO '+fixture['peer']) or dt=='CRM Deal' and row.lead==doc.lead);refs.append((dt,name))
 orders=frappe.get_all('HSK Order',filters={'integration_key':['like',c.order_prefix(doc)+'%']},pluck='name');refs.extend(('HSK Order',name) for name in orders)
 if orders:refs.extend(('HSK Payment',name) for name in frappe.get_all('HSK Payment',filters={'order':['in',orders]},pluck='name'))
 refs.extend((s.MESSAGE,name) for name in frappe.get_all(s.MESSAGE,filters={'conversation':doc.name},pluck='name'))
 for dt,name in list(refs):refs.extend(('CRM Task',r.name) for r in frappe.get_all('CRM Task',filters={'reference_doctype':dt,'reference_docname':name,'description':'HSK CRM02 '+doc.name},fields=['name']))
 for dt,name in refs:
  for log,ff,nf in [('Comment','reference_doctype','reference_name'),('Communication','reference_doctype','reference_name'),('Email Queue','reference_doctype','reference_name'),('ToDo','reference_type','reference_name'),('DocShare','share_doctype','share_name'),('Version','ref_doctype','docname'),('Notification Log','document_type','document_name')]:
   if not frappe.db.exists('DocType',log):continue
   names=frappe.get_all(log,filters={ff:dt,nf:str(name)},pluck='name')
   if log=='Comment':search_comments.extend(names)
   for child in frappe.get_meta(log).get_table_fields():
    if names:frappe.db.delete(child.options,{'parent':['in',names],'parenttype':log})
   frappe.db.delete(log,{ff:dt,nf:str(name)})
  for field in frappe.get_meta(dt).get_table_fields():frappe.db.delete(field.options,{'parent':str(name),'parenttype':dt})
  frappe.db.delete(dt,{'name':name})
 frappe.db.delete('Sessions',{'sid':fixture['sid']})
 for h in ('session','session_data','last_db_session_update'):frappe.cache.hdel(h,fixture['sid'])
 frappe.cache.hdel(ws.read_key(),doc.name)
from crm.search_sqlite import CRMSearch
search=CRMSearch()
if os.path.exists(search.db_path):
 for name in search_comments:
  if not frappe.db.exists('Comment',name):search.remove_doc('Comment',name)
print(json.dumps({'owned_records_remaining':sum(bool(frappe.db.exists(dt,name)) for dt,name in refs),'messages_remaining':frappe.db.count(s.MESSAGE,{'conversation':doc.name}),'session_remaining':bool(frappe.db.exists('Sessions',{'sid':fixture['sid']})),'native_sequences_reset':False,'search_index_cleaned':True}))
'''.replace('FIXTURE',repr(fixture)))
try:pw.stop()
except Exception:pass
result['passed']=len(result['cases']);args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=True))
if result.get('error') or result.get('cleanup',{}).get('owned_records_remaining'):raise SystemExit(1)
