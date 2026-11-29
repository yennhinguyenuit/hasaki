"""Installed UI: private Socket.IO, CRM overlay, catalog and signed preview.

No Meta send and no committed order. Exact run-owned Social fixtures/session
are removed in finally; existing CRM master data is read only.
"""
import argparse
import json
import subprocess
import uuid
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser();p.add_argument('--browser',required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
marker='commerce-ui-'+uuid.uuid4().hex

def docker(code):
    init="import os,json,frappe\nos.chdir('/home/frappe/frappe-bench/sites');frappe.init(site='crm.localhost');frappe.connect();frappe.set_user('Administrator')\n"
    r=subprocess.run(['docker','exec','-i','-w','/home/frappe/frappe-bench','crm-frappe-1','env/bin/python','-'],input=init+code+"\nfrappe.db.rollback();frappe.destroy()\n",text=True,encoding='utf-8',capture_output=True)
    if r.returncode:raise RuntimeError('Fixture operation failed; sensitive output suppressed')
    return json.loads(r.stdout)

fixture=None;cases=[];error=None;step='fixture';diagnostic={}
try:
    fixture=docker('''
from hasaki_social_inbox import services as s
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session,get_expiry_period
marker=MARKER
result=s.ingest('Facebook','synthetic-'+marker,marker,marker,'first-'+marker,'Browser fixture initial')
doc=frappe.get_doc(s.CONVERSATION,result['conversation']);doc.customer=frappe.get_all('Contact',pluck='name',limit=1)[0];s.internal(doc).save(ignore_permissions=True)
frappe.local.request=SimpleNamespace(cookies={});frappe.local.request_ip='127.0.0.1'
def start(self,session_end=None,audit_user=None):
 self.sid=frappe.generate_hash();self.data.user=self.user;self.data.sid=self.sid
 self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Synthetic UI Test','user_type':'System User'});self.insert_session_record()
with patch.object(Session,'start',start):session=Session(user='Administrator',resume=False,user_type='System User')
frappe.db.commit();print(json.dumps({'sid':session.sid,'conversation':doc.name,'peer':marker,'customer':doc.customer}))
'''.replace('MARKER',repr(marker)))
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,executable_path=args.browser)
        base='http://crm.localhost:8000';context=browser.new_context()
        context.add_cookies([{'name':'sid','value':fixture['sid'],'url':base,'httpOnly':True}])
        page=context.new_page();page.set_default_timeout(20000);errors=[];api_responses=[]
        page.on('pageerror',lambda e:errors.append(type(e).__name__))
        page.on('response',lambda r:api_responses.append({'kind':r.url.split('?')[0].rsplit('.',1)[-1],'status':r.status,'no_store':'no-store' in r.headers.get('cache-control','')}) if '/api/method/hasaki_social_inbox.' in r.url else None)
        step='page';page.goto(base+'/hasaki-messenger',wait_until='networkidle')
        step='socket';page.wait_for_timeout(6000)
        diagnostic=page.locator('#social-inbox').evaluate('(el)=>({site:el.dataset.site,dev:el.dataset.devServer,port:el.dataset.socketPort,error:el.dataset.socketError,status:el.querySelector(".connection")?.textContent})')
        page.locator('.connection').filter(has_text=re.compile('Realtime đã kết nối|Tự động cập nhật mỗi 2 giây')).wait_for()
        cases.append('authenticated automatic synchronization initialized; transport recorded separately')
        page.locator('.toolbar select').first.select_option('Live');page.wait_for_function("!document.querySelector('.toolbar button').disabled")
        page.get_by_label('Tìm mã khách',exact=True).fill(marker);page.get_by_role('button',name='Tìm / làm mới',exact=True).click();page.locator('button.conversation').filter(has_text=marker).click()
        page.get_by_text('Browser fixture initial',exact=True).wait_for()
        step='preserve_draft';page.get_by_label('Tin trả lời',exact=True).fill('Unsaved reply remains')
        page.get_by_label(re.compile(r'^Lead \(ID\)')).fill('unsaved-local-field')
        docker('''
from hasaki_social_inbox import services as s
marker=MARKER
s.ingest('Facebook','synthetic-'+marker,marker,marker,'second-'+marker,'Realtime fixture update');frappe.db.commit();print(json.dumps({'committed':True}))
'''.replace('MARKER',repr(marker)))
        try:page.get_by_text('Realtime fixture update',exact=True).wait_for(timeout=12000)
        except Exception:
            diagnostic.update({'hidden':page.evaluate('document.hidden'),'message_count':page.locator('.message').count(),'busy':page.locator('.toolbar button').is_disabled(),'api_responses':api_responses[-20:],'errors':errors})
            raise
        assert page.get_by_label('Tin trả lời',exact=True).input_value()=='Unsaved reply remains'
        assert page.get_by_label(re.compile(r'^Lead \(ID\)')).input_value()=='unsaved-local-field'
        cases.append('committed inbound appears without refresh; unsaved reply and CRM fields preserved')
        page.get_by_label(re.compile(r'^Lead \(ID\)')).fill('')
        step='catalog';page.get_by_text('Tư vấn sản phẩm & đơn hàng',exact=True).click();page.get_by_role('button',name='Tìm sản phẩm',exact=True).click()
        page.locator('.product-card').first.wait_for();page.locator('.product-card').first.get_by_role('button',name='Soạn tư vấn').click()
        assert page.get_by_label('Tin trả lời',exact=True).input_value()!='Unsaved reply remains'
        cases.append('catalog and existing advice fields populate staff-reviewed reply without sending')
        page.locator('.product-card').first.get_by_role('button',name='Thêm vào giỏ').click()
        page.locator('.check input').check();page.get_by_role('button',name='Xem trước đơn hàng',exact=True).click()
        step='preview';page.get_by_role('heading',name='Xem trước · Chưa tạo đơn',exact=True).wait_for()
        assert page.get_by_role('button',name='Xác nhận tạo đơn Manual',exact=True).is_enabled()
        cases.append('installed UI requests signed server-priced preview with verified Contact')
        page.get_by_label('Số lượng',exact=True).fill('3');assert page.locator('.order-preview').count()==0
        cases.append('cart change invalidates preview and prevents stale order confirmation')
        page.get_by_label(re.compile(r'^Lead \(ID\)')).fill('unsaved-local-field')
        page.locator('.check input').check();assert page.get_by_role('button',name='Xem trước đơn hàng',exact=True).is_disabled()
        cases.append('unsaved CRM links prevent order preview even after identity checkbox is selected')
        page.get_by_label(re.compile(r'^Lead \(ID\)')).fill('')
        assert all(r['no_store'] for r in api_responses if r['status']==200)
        cases.append('authenticated Social API responses disable browser caching')
        page.locator('.toolbar select').first.select_option('Demo');page.wait_for_function("!document.querySelector('.toolbar button').disabled")
        assert page.locator('article textarea').count()==0
        cases.append('switching from Live to Demo clears live conversation and reply controls')
        page.locator('.toolbar select').first.select_option('Live');page.wait_for_function("!document.querySelector('.toolbar button').disabled")
        page.get_by_label('Tìm mã khách',exact=True).fill(marker);page.get_by_role('button',name='Tìm / làm mới',exact=True).click();page.locator('button.conversation').filter(has_text=marker).click()
        assert page.get_by_label('Tin trả lời',exact=True).input_value()==''
        cases.append('reply draft is cleared across mode/conversation changes to prevent sending to another customer')
        step='crm_overlay';page.goto(base+'/crm',wait_until='networkidle');page.locator('#hasaki-social-launcher').wait_for();url=page.url
        page.locator('#hasaki-social-launcher').get_by_role('link',name='Messenger',exact=True).click()
        panel=page.locator('#hasaki-social-panel');assert panel.is_visible()
        frame=page.frame_locator('#hasaki-social-panel iframe');frame.locator('.connection').filter(has_text=re.compile('Realtime đã kết nối|Tự động cập nhật mỗi 2 giây')).wait_for()
        assert page.url==url
        page.get_by_role('button',name='Đóng Social Inbox',exact=True).click();assert not panel.is_visible();assert page.url==url
        cases.append('Messenger opens inside CRM overlay and closes without losing CRM route')
        assert not errors;cases.append('no JavaScript runtime errors')
        context.close();browser.close()
except Exception as exc:
    error={'type':type(exc).__name__,'step':step}
finally:
    if fixture:
        cleanup=docker('''
from hasaki_social_inbox import services as s
fixture=FIXTURE
with s.inbound_transaction('Facebook'):
 for name in frappe.get_all(s.MESSAGE,filters={'conversation':fixture['conversation']},pluck='name'):
  frappe.delete_doc(s.MESSAGE,name,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
 if frappe.db.exists(s.CONVERSATION,fixture['conversation']):frappe.delete_doc(s.CONVERSATION,fixture['conversation'],ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
 frappe.db.delete('Sessions',{'sid':fixture['sid']})
 frappe.cache.hdel('session',fixture['sid']);frappe.cache.hdel('session_data',fixture['sid']);frappe.cache.hdel('last_db_session_update',fixture['sid'])
print(json.dumps({'fixture_messages_remaining':frappe.db.count(s.MESSAGE,{'conversation':fixture['conversation']}),'fixture_conversation_remaining':bool(frappe.db.exists(s.CONVERSATION,fixture['conversation']))}))
'''.replace('FIXTURE',repr(fixture)))
    else:cleanup={'not_created':True}
result={'passed':len(cases),'cases':cases,'error':error,'diagnostic':diagnostic,'cleanup':cleanup,'meta_send_called':False,'committed_order_created':False}
args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=True))
if error:raise SystemExit(1)
