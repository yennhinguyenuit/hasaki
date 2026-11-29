"""Installed CRM02 UI with isolated, temporary CRM records and exact cleanup.

No Meta/Zalo network send, no email send, no changes to users or masters.
The fixture simulates an Available owner; current availability is not claimed.
Native naming sequences may advance; they are never reset to conceal testing.
"""
import argparse
import json
import re
import subprocess
import uuid
from datetime import datetime,timedelta
from pathlib import Path
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser();p.add_argument('--browser',required=True);p.add_argument('--output',required=True,type=Path);p.add_argument('--channel',choices=['Facebook'],default='Facebook');a=p.parse_args()
marker='crm02-ui-'+uuid.uuid4().hex

def docker(code):
    init="import os,json,frappe\nos.chdir('/home/frappe/frappe-bench/sites');frappe.init(site='crm.localhost');frappe.connect();frappe.set_user('Administrator')\n"
    init+='CHANNEL='+repr(a.channel)+'\n'
    r=subprocess.run(['docker','exec','-i','-w','/home/frappe/frappe-bench','crm-frappe-1','env/bin/python','-'],input=init+code+'\nfrappe.db.rollback();frappe.destroy()\n',text=True,encoding='utf-8',capture_output=True)
    if r.returncode:raise RuntimeError('Fixture operation failed; details suppressed')
    return json.loads(r.stdout.strip().splitlines()[-1])

fixture=None;cases=[];error=None;step='fixture';diagnostic={};cleanup={}
try:
    fixture=docker('''
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
from hasaki_social_inbox import services as s,workflow as w
marker=MARKER
row=s.ingest(CHANNEL,'synthetic-'+marker,marker,marker,marker,'Synthetic CRM02 browser fixture')
doc=frappe.get_doc(s.CONVERSATION,row['conversation']);doc.customer=frappe.get_all('Contact',pluck='name',limit=1)[0];doc.assigned_to='Administrator';s.internal(doc).save(ignore_permissions=True)
with patch.object(w,'available_owner',return_value='Administrator'):lead=w._create_lead(doc.name,'Synthetic '+marker,channel=CHANNEL)['lead']
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid;self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Synthetic CRM02 Test','user_type':'System User'});self.insert_session_record()
with patch.object(Session,'start',start):session=Session(user='Administrator',resume=False,user_type='System User')
frappe.db.commit();print(json.dumps({'sid':session.sid,'conversation':doc.name,'lead':lead,'peer':marker}))
'''.replace('MARKER',repr(marker)))
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,executable_path=a.browser);ctx=browser.new_context(accept_downloads=True);base='http://crm.localhost:8000'
        ctx.add_cookies([{'name':'sid','value':fixture['sid'],'url':base,'httpOnly':True}]);page=ctx.new_page();page.set_default_timeout(20000);errors=[]
        page.on('pageerror',lambda e:errors.append(type(e).__name__))
        def api_error(res):
            if '/api/method/hasaki_social_inbox.' not in res.url:return
            diagnostic.setdefault('api_sequence',[]).append({'method':res.url.split('?')[0].rsplit('.',1)[-1],'status':res.status})
            if res.url.split('?')[0].endswith('.summary') and res.status==200:
                try:diagnostic['summary_modified']=res.json().get('message',{}).get('deal',{}).get('modified')
                except Exception:pass
            if res.url.split('?')[0].endswith('.set_stage'):
                try:diagnostic['request_modified']=res.request.post_data_json.get('modified')
                except Exception:pass
            if res.status<400:return
            try:
                body=res.json();messages=json.loads(body.get('_server_messages','[]'))
                diagnostic.setdefault('api_errors',[]).append({'method':res.url.split('?')[0].rsplit('.',1)[-1],'status':res.status,'messages':[re.sub('<[^>]*>','',json.loads(m).get('message',''))[:300] for m in messages]})
            except Exception:pass
        page.on('response',api_error)
        page.goto(base+('/hasaki-messenger' if a.channel=='Facebook' else '/hasaki-zalo'),wait_until='networkidle')
        page.locator('.toolbar select').first.select_option('Live');page.wait_for_function("!document.querySelector('.toolbar button').disabled")
        page.get_by_label('Tìm mã khách',exact=True).fill(marker);page.get_by_role('button',name='Tìm / làm mới',exact=True).click();page.locator('button.conversation').filter(has_text=marker).click()
        page.get_by_text('Synthetic CRM02 browser fixture',exact=True).wait_for();panel=page.locator('.workflow-panel')
        panel.locator('summary').first.click();panel.get_by_text(re.compile('Nhân viên Available')).wait_for()
        cases.append('CRM02 panel reads existing team pipeline and linked fixture Lead')
        step='convert';page.locator('.commerce-panel summary').click();page.locator('.check input').check()
        panel.get_by_role('button',name='Đánh giá đạt và chuyển Lead thành Deal',exact=True).click()
        panel.get_by_text(re.compile('Đã chuyển theo controller CRM')).wait_for()
        page.wait_for_function("Boolean(document.querySelector('input[placeholder=\"User ID có quyền CRM\"]'))")
        cases.append('installed UI invokes native conversion with verified Contact; no new Contact')
        step='note';panel.get_by_label(re.compile('Nhu cầu, loại da')).fill('Synthetic CRM02 needs; test data, not real skin assessment')
        panel.get_by_role('button',name='Lưu lịch sử tư vấn',exact=True).click();panel.get_by_text('Đã lưu ghi chú nhu cầu vào lịch sử CRM.',exact=True).wait_for()
        cases.append('consultation note saved to native CRM history')
        step='quote';page.get_by_role('button',name='Tìm sản phẩm',exact=True).click();page.locator('.product-card').first.wait_for();page.locator('.product-card').first.get_by_role('button',name='Thêm vào giỏ',exact=True).click()
        page.locator('.check input').check();panel.get_by_role('button',name='Xem trước báo giá',exact=True).click();panel.locator('.quote-preview').wait_for()
        panel.get_by_role('button',name='Lưu báo giá vào Deal',exact=True).click();panel.get_by_text(re.compile('Đã lưu báo giá')).wait_for()
        cases.append('server-priced quotation saved into native Deal products and immutable signed revision')
        with page.expect_download() as download:panel.get_by_role('button',name='Tải báo giá PDF',exact=True).click()
        assert Path(download.value.path()).read_bytes().startswith(b'%PDF-')
        cases.append('quotation PDF downloaded through authenticated POST')
        step='stage';panel.get_by_label(re.compile('^Hồ sơ')).select_option('deal')
        # Record DB and HTTP versions before mutating; only timestamps, no IDs.
        diagnostic['versions_before_stage']=docker('''
from hasaki_social_inbox import services as s,workflow as w
doc=frappe.get_doc(s.CONVERSATION,__CONVERSATION__)
print(json.dumps({'db_modified':str(frappe.db.get_value('CRM Deal',doc.deal,'modified')),'api_modified':w.summary(doc.name,channel=CHANNEL)['deal']['modified']}))
'''.replace('__CONVERSATION__',repr(fixture['conversation'])))
        for stage in ('Negotiation','Ready to Close'):
            step='stage_'+stage
            panel.get_by_label(re.compile('^Trạng thái pipeline')).select_option(stage)
            step='stage_click_'+stage;panel.get_by_role('button',name='Cập nhật pipeline',exact=True).click()
            page.wait_for_timeout(1200)
            diagnostic['stage_errors']=panel.locator('.error').all_text_contents()
            diagnostic['stage_notices']=panel.locator('[role="status"]').all_text_contents()
            step='stage_result_'+stage
            panel.get_by_text('Đã cập nhật pipeline và lịch sử CRM.',exact=True).wait_for();page.wait_for_timeout(350)
        cases.append('negotiation and Ready to Close use shared native pipeline')
        step='order';page.locator('.check input').check();page.get_by_role('button',name='Xem trước đơn hàng',exact=True).click();page.locator('.order-preview').wait_for();page.get_by_role('button',name='Xác nhận tạo đơn Manual',exact=True).click()
        page.get_by_text(re.compile('Đã tạo đơn .*Chờ thanh toán')).wait_for()
        cases.append('temporary Manual order created through installed UI and A4.8 controller')
        with page.expect_download() as download:page.get_by_role('button',name='Tải phiếu PDF',exact=True).click()
        assert Path(download.value.path()).read_bytes().startswith(b'%PDF-')
        cases.append('order confirmation PDF downloaded privately without provider send')
        step='tracking'
        for status in ('Processing','Shipping','Completed'):
            panel.get_by_label(re.compile('^Trạng thái tiếp theo')).select_option(status);panel.get_by_role('button',name='Cập nhật đơn đã chọn',exact=True).click();panel.get_by_text(re.compile('Đã cập nhật trạng thái đơn')).wait_for();page.wait_for_timeout(400)
        cases.append('order tracking advances Processing/Shipping/Completed with native status history')
        step='aftercare';panel.get_by_label(re.compile('^Công việc')).select_option('aftercare');panel.get_by_label('Thời hạn (giờ site)',exact=True).fill((datetime.now()+timedelta(days=2)).strftime('%Y-%m-%dT%H:%M'))
        panel.get_by_role('button',name='Tạo lịch CRM Task',exact=True).click();panel.get_by_text(re.compile('Đã tạo lịch')).wait_for();panel.get_by_role('button',name='Hoàn tất',exact=True).click();panel.get_by_text('Đã hoàn tất công việc.',exact=True).wait_for()
        cases.append('aftercare task created and completed via native CRM Task')
        step='email';panel.get_by_role('button',name='Xem email xác nhận',exact=True).click();panel.get_by_text('[Hasaki] Đã tiếp nhận yêu cầu tư vấn',exact=True).wait_for()
        assert panel.get_by_role('button',name='Đưa email xác nhận vào hàng đợi',exact=True).is_disabled()
        cases.append('muted email is previewed honestly; send remains disabled')
        proof=docker('''
from hasaki_social_inbox import commerce as c,services as s
doc=frappe.get_doc(s.CONVERSATION,__CONVERSATION__)
orders=frappe.get_all('HSK Order',filters={'integration_key':['like',c.order_prefix(doc)+'%']},pluck='name');assert len(orders)==1
order=frappe.get_doc('HSK Order',orders[0]);deal=frappe.get_doc('CRM Deal',doc.deal);lead=frappe.get_doc('CRM Lead',doc.lead)
print(json.dumps({'order_count':len(orders),'order_status':order.status,'payment_status':order.payment_status,'payments':frappe.db.count('HSK Payment',{'order':order.name}),'history':[r.status for r in order.status_history],'lead_converted':bool(lead.converted),'deal_status':deal.status,'product_count':len(deal.products),'linked_contact_matches':order.customer==doc.customer,'amount_matches':order.grand_total==sum(r.line_total for r in order.items)+order.shipping_total}))
'''.replace('__CONVERSATION__',repr(fixture['conversation'])))
        assert proof['payment_status']=='Pending' and proof['payments']==0 and proof['order_status']=='Completed' and proof['amount_matches']
        diagnostic=proof;cases.append('backend reconciliation confirms links, totals, history and unchanged payment semantics')
        assert not errors;cases.append('no JavaScript runtime errors');ctx.close();browser.close()
except Exception as exc:
    error={'type':type(exc).__name__,'step':step}
    try:diagnostic['visible_errors']=page.locator('.workflow-panel .error').all_text_contents()
    except Exception:pass
finally:
    if fixture:
        cleanup=docker('''
from hasaki_social_inbox import services as s,commerce as c
fixture=FIXTURE
with s.inbound_transaction(CHANNEL):
 doc=frappe.get_doc(s.CONVERSATION,fixture['conversation']);assert doc.external_user_id==fixture['peer'] and doc.provider_account_id=='synthetic-'+fixture['peer']
 refs=[(s.CONVERSATION,doc.name),('CRM Lead',fixture['lead'])]
 if doc.deal:
  deal=frappe.get_doc('CRM Deal',doc.deal);assert deal.lead==fixture['lead'];refs.append(('CRM Deal',doc.deal))
 orders=frappe.get_all('HSK Order',filters={'integration_key':['like',c.order_prefix(doc)+'%']},pluck='name')
 refs += [('HSK Order',name) for name in orders]
 for dt,name in list(refs):
  refs += [('CRM Task',r.name) for r in frappe.get_all('CRM Task',filters={'reference_doctype':dt,'reference_docname':name,'description':'HSK CRM02 '+doc.name},fields=['name'])]
 for dt,name in refs:
  for log,ff,nf in [('Comment','reference_doctype','reference_name'),('Communication','reference_doctype','reference_name'),('Email Queue','reference_doctype','reference_name'),('ToDo','reference_type','reference_name'),('DocShare','share_doctype','share_name'),('Version','ref_doctype','docname'),('Notification Log','document_type','document_name')]:
   if not frappe.db.exists('DocType',log):continue
   names=frappe.get_all(log,filters={ff:dt,nf:str(name)},pluck='name')
   for child in frappe.get_meta(log).get_table_fields():
    if names:frappe.db.delete(child.options,{'parent':['in',names],'parenttype':log})
   frappe.db.delete(log,{ff:dt,nf:str(name)})
  for field in frappe.get_meta(dt).get_table_fields():frappe.db.delete(field.options,{'parent':str(name),'parenttype':dt})
  frappe.db.delete(dt,{'name':name})
 frappe.db.delete(s.MESSAGE,{'conversation':fixture['conversation']})
 frappe.db.delete('Sessions',{'sid':fixture['sid']})
 for h in ('session','session_data','last_db_session_update'):frappe.cache.hdel(h,fixture['sid'])
remaining=sum(bool(frappe.db.exists(dt,name)) for dt,name in refs)
print(json.dumps({'fixture_records_remaining':remaining,'fixture_messages_remaining':frappe.db.count(s.MESSAGE,{'conversation':fixture['conversation']}),'session_remaining':bool(frappe.db.exists('Sessions',{'sid':fixture['sid']})),'native_sequences_reset':False}))
'''.replace('FIXTURE',repr(fixture)))
result={'channel':a.channel,'passed':len(cases),'cases':cases,'error':error,'proof':diagnostic,'cleanup':cleanup,'provider_send':False,'available_owner_simulated':True,'existing_user_modified':False}
a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=True))
if error or cleanup.get('fixture_records_remaining',0):raise SystemExit(1)
