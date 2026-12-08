"""Five-persona acceptance. Isolated, rollback-only; no Meta/SMTP/bank calls."""
import unittest,uuid,json
from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime,get_datetime,add_to_date
from hasaki_social_inbox import business as x,business_policy as p,crm02 as b,services as s,workflow as w,commerce as c,payments as pay,workspace,tracking

class BusinessFlowTests(unittest.TestCase):
    def setUp(self):
        if frappe.local.site=='crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site') or not p.enabled():raise RuntimeError('Isolated opted-in site required')
        self.actor=frappe.session.user;frappe.set_user('Administrator')
        self.patches=[patch('requests.sessions.Session.request',side_effect=AssertionError('Unexpected network access in offline VND/DEMO test')),patch.object(frappe,'enqueue'),patch.object(frappe.db,'commit'),patch.object(s,'inbound_transaction',side_effect=lambda *a,**k:nullcontext())]
        for item in self.patches:item.start()
        frappe.db.savepoint('business_case')
        self.users=json.loads(Path(frappe.get_site_path('private','crm02_username_logins.json')).read_text())['users']
        self.peer='refactor-KH01-'+uuid.uuid4().hex
        self.inbound=s.ingest('Facebook','demo-facebook',self.peer,self.peer,uuid.uuid4().hex,'Tôi cần tư vấn sản phẩm.',demo=True)
        x._process_inbound_intake(self.inbound['message'])
        self.doc=frappe.get_doc(s.CONVERSATION,self.inbound['conversation'])
        self.lead=frappe.get_doc('CRM Lead',self.doc.lead)
        self.items=[{'product':frappe.get_all('CRM Product',filters={'disabled':0,'standard_rate':['>',0]},pluck='name',limit=1)[0],'qty':1}]
    def tearDown(self):
        frappe.set_user('Administrator');frappe.db.rollback(save_point='business_case')
        for item in reversed(self.patches):item.stop()
        frappe.realtime.clear_realtime_log();frappe.set_user(self.actor)
    def login(self,key):frappe.set_user(self.users[key])
    def accept(self):
        self.login('marketing');result=x.accept_intake(self.doc.name,uuid.uuid4().hex);self.doc.reload();self.lead.reload();self.login('cskh');return result
    def consult(self):
        self.accept();s.send('Facebook',self.doc.name,'Bạn cần tư vấn sản phẩm nào?',uuid.uuid4().hex)
        self.login('manager');s.ingest('Facebook','demo-facebook',self.peer,self.peer,uuid.uuid4().hex,'Tôi có nhu cầu phù hợp.',demo=True);self.login('cskh')
    def qualify(self):
        self.consult();result=x.qualify(self.doc.name,uuid.uuid4().hex,1,1);self.doc.reload();self.login('sales');return result
    def order(self):
        self.qualify();preview=w.preview_quote(self.doc.name,self.items,1)
        quote=w._save_quote(self.doc.name,self.items,preview['preview_token'],uuid.uuid4().hex,1)
        self.sale=x.confirm_sale(self.doc.name,quote['quote'],uuid.uuid4().hex,1,1)
        self.row=frappe.get_doc('HSK Order',self.sale['order']);return self.row
    def ship(self):
        self.order();self.login('warehouse');x.fulfill(self.row.name,'confirm',uuid.uuid4().hex);x.fulfill(self.row.name,'ship',uuid.uuid4().hex);self.row.reload()
    def pay(self,amount=None):
        self.login('manager');self.row.reload()
        return pay.confirm_payment(self.doc.name,self.row.name,self.sale['payment'],str(amount or self.row.grand_total),'COD','TEST-'+uuid.uuid4().hex,str(now_datetime()),uuid.uuid4().hex,'Đối soát giả lập',1)
    def deliver(self,status='Delivered'):
        self.login('warehouse');return x.fulfill(self.row.name,'delivery',uuid.uuid4().hex,status=status,note='Giao nhận giả lập đã xác nhận',confirmed_result=1)
    def test_01_paid_then_delivered_and_aftercare(self):
        self.ship();self.pay();self.deliver();self.row.reload();self.doc.reload()
        self.assertEqual(self.row.status,'Completed');self.assertEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'status'),'Won')
        task=b.case(self.doc.lead)['aftercare_task'];self.login('cskh');b.complete_task(self.doc.name,task,'Khách hài lòng sau mua.')
        self.assertEqual(frappe.db.get_value('CRM Task',task,'status'),'Done')
    def test_01b_delivered_then_paid(self):
        self.ship();self.deliver();self.row.reload();self.assertEqual(self.row.status,'Shipping');self.pay();self.row.reload();self.assertEqual(self.row.status,'Completed')
    def test_02_no_reply_followup_then_nurture(self):
        self.accept();s.send('Facebook',self.doc.name,'Tư vấn sản phẩm.',uuid.uuid4().hex)
        real=frappe.get_all
        def scoped(dt,*a,**kw):
            filters=kw.get('filters') or {}
            if dt=='Comment' and filters.get('subject')==b.CASE_SUBJECT:kw['filters']={**filters,'reference_name':self.doc.lead}
            elif dt=='Comment' and filters.get('subject')==b.TASK_SUBJECT:return []
            return real(dt,*a,**kw)
        self.login('manager');state=b.case(self.doc.lead)
        with patch.object(frappe,'get_all',side_effect=scoped),patch.object(b,'now_datetime',return_value=get_datetime(state['wait_until'])):b.tick()
        state=b.case(self.doc.lead);self.assertTrue(state['followup_task'])
        at=add_to_date(get_datetime(state['task_due']),seconds=1)
        with patch.object(b,'now_datetime',return_value=at):b.contact_performed(state,'synthetic-contact-'+uuid.uuid4().hex,at)
        state=b.case(self.doc.lead)
        with patch.object(frappe,'get_all',side_effect=scoped),patch.object(b,'now_datetime',return_value=get_datetime(state['wait_until'])):b.tick()
        self.assertEqual(b.case(self.doc.lead)['phase'],'Nurture');self.assertEqual(frappe.db.get_value('CRM Lead',self.doc.lead,'status'),'Nurture')
    def test_03_not_ready_nurture(self):
        self.consult();lead=frappe.get_doc('CRM Lead',self.doc.lead);w._set_stage(self.doc.name,'lead','Nurture',str(lead.modified));self.assertEqual(b.case(lead.name)['phase'],'Nurture')
    def test_04_unsuitable_requires_reason(self):
        self.consult();lead=frappe.get_doc('CRM Lead',self.doc.lead)
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Unqualified',str(lead.modified))
        reason=frappe.get_all('CRM Lost Reason',pluck='name',limit=1)[0]
        w._set_stage(self.doc.name,'lead','Unqualified',str(lead.modified),reason,'Nhu cầu không phù hợp.');self.assertFalse(frappe.db.exists('CRM Deal',{'lead':lead.name}))
    def test_05_quote_rejected_lost(self):
        self.qualify();deal=frappe.get_doc('CRM Deal',self.doc.deal);reason=frappe.get_all('CRM Lost Reason',pluck='name',limit=1)[0]
        w._set_stage(self.doc.name,'deal','Lost',str(deal.modified),reason,'Khách từ chối báo giá.');self.assertFalse(frappe.db.exists('HSK Order',{'deal':deal.name}))
    def test_06_partial_and_delivery_failure(self):
        self.ship();self.pay(self.row.grand_total/2);self.deliver('Failed');self.row.reload()
        self.assertEqual(self.row.status,'Shipping');self.assertNotEqual(self.row.payment_status,'Paid');self.assertNotEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'status'),'Won');self.assertFalse(b.case(self.doc.lead).get('aftercare_task'))
    def test_replay_and_no_fake_contact_details(self):
        self.assertFalse(self.lead.email);self.assertFalse(self.lead.mobile_no);self.assertFalse(self.doc.customer)
        before=frappe.db.count('CRM Lead');x._process_inbound_intake(self.inbound['message']);self.assertEqual(frappe.db.count('CRM Lead'),before)
        self.order();again=x.confirm_sale(self.doc.name,self.sale['quote'],uuid.uuid4().hex,1,1)
        self.assertEqual(again['order'],self.row.name);self.assertEqual(frappe.db.count('HSK Payment',{'order':self.row.name}),1)
    def test_warehouse_snapshot_and_direct_access_denials(self):
        self.order();self.login('warehouse');row=workspace.order_record(self.row.name)
        self.assertTrue(row['fulfillment_only'])
        for key in ('conversation','customer','lead','deal','payments','skin_profile'):self.assertNotIn(key,row)
        for dt,name in [(s.CONVERSATION,self.doc.name),('CRM Lead',self.doc.lead),('CRM Deal',self.doc.deal),('Contact',self.doc.customer),('HSK Payment',self.sale['payment'])]:self.assertFalse(frappe.has_permission(dt,'read',name))
        with self.assertRaises(frappe.PermissionError):workspace.detail(self.doc.name)
    def test_marketing_foreign_link_does_not_break_detail(self):
        self.login('manager');foreign=frappe.get_doc({'doctype':'CRM Lead','first_name':'Khách riêng','lead_owner':self.users['sales'],'status':'New'}).insert()
        # Synthetic fixture linking, not changing a real customer's identity.
        self.doc.lead=foreign.name;s.internal(self.doc).save()
        self.login('marketing');self.assertFalse(frappe.has_permission('CRM Lead','read',foreign.name))
        detail=workspace.detail(self.doc.name);self.assertIsNone(detail['conversation']['lead']);self.assertIsNone(detail['workflow']['lead'])
    def test_capabilities_and_global_report_denial(self):
        from hasaki_social_inbox import business_dashboard
        for department in ('marketing','cskh','sales','warehouse'):
            self.login(department)
            with self.assertRaises(frappe.PermissionError):business_dashboard.get_total_leads()
            self.assertFalse(p.can('configure'));self.assertFalse(p.can('reconcile'))
        self.login('manager');self.assertTrue(p.can('tracking'));self.assertTrue(p.can('reconcile'));self.assertFalse(p.can('configure'))
    def test_no_premature_won_or_completed(self):
        self.ship();self.login('manager');self.row.status='Completed'
        with self.assertRaises(frappe.ValidationError):self.row.save()
        deal=frappe.get_doc('CRM Deal',self.doc.deal);deal.status='Won'
        with self.assertRaises(frappe.ValidationError):deal.save()
    def test_old_write_share_cannot_follow_handover(self):
        self.accept();self.assertFalse(frappe.has_permission('CRM Lead','write',self.doc.lead,user=self.users['marketing']))
        self.qualify() if not self.doc.deal else None
        self.assertFalse(frappe.has_permission('CRM Deal','write',self.doc.deal,user=self.users['cskh']))
    def test_consent_optional_and_profile_link_preserved(self):
        self.consult();self.assertFalse(b.save_skin_profile(self.doc.name,0)['stored'])
        name=b.save_skin_profile(self.doc.name,1,'Oily','Khách mô tả','Chống nắng',400000)['name']
        self.doc.reload();x.qualify(self.doc.name,uuid.uuid4().hex,1,1);self.doc.reload()
        self.assertEqual(frappe.db.get_value('HSK Skin Profile',name,'deal'),self.doc.deal)
    def test_failed_ack_not_assigned_to_care(self):
        self.login('manager');peer='refactor-noack-'+uuid.uuid4().hex
        row=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Tôi muốn mua sản phẩm',demo=True)
        with patch.object(b,'acknowledge_conversation',return_value={'ack_ref':None,'ack_at':None,'ack_channel':'Messenger'}):
            x._process_inbound_intake(row['message']);doc=frappe.get_doc(s.CONVERSATION,row['conversation']);self.login('marketing');result=x.accept_intake(doc.name,uuid.uuid4().hex)
        self.assertFalse(result['acknowledged']);self.assertNotEqual(p.persona(frappe.db.get_value(s.CONVERSATION,doc.name,'assigned_to')),'care')

    def test_no_available_care_keeps_acknowledged_queue(self):
        with patch.object(b,'users_for_rule',return_value=[]):result=self.accept()
        self.assertTrue(result['acknowledged']);self.assertTrue(result['queued']);self.assertNotEqual(p.persona(self.doc.assigned_to),'care')
    def test_waiting_sales_native_handover_retries(self):
        self.consult();original=x.available
        with patch.object(x,'available',side_effect=lambda role,doc=None:None if role=='sales' else original(role,doc)):
            result=x.qualify(self.doc.name,uuid.uuid4().hex,1,1)
        self.assertTrue(result['queued']);self.assertTrue(b.case(self.doc.lead)['pending_sales'])
        frappe.set_user('Administrator');x.assign_waiting_sales();self.doc.reload();self.assertEqual(p.persona(self.doc.assigned_to),'sales');self.assertFalse(b.case(self.doc.lead)['pending_sales'])
    def test_previous_staff_cannot_mutate_conversation(self):
        self.qualify()
        for department in ('marketing','cskh'):
            self.login(department)
            with self.assertRaises(frappe.PermissionError):s.update_conversation('Facebook',self.doc.name,status='Resolved')
    def test_client_document_flags_cannot_enroll_conversation(self):
        self.login('marketing')
        lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'Hồ sơ riêng','lead_owner':frappe.session.user,'source':'Facebook'})
        lead.flags.crm02_conversation=self.doc.name
        with self.assertRaises(frappe.PermissionError):lead.insert()
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,self.doc.name,'lead'),self.doc.lead)
    def test_confirmed_quote_financials_are_immutable(self):
        self.order();self.login('manager');self.row.grand_total+=1000;self.row.shipping_total+=1000
        with self.assertRaises(frappe.ValidationError):self.row.save()

    def test_cashier_open_work_is_transferred_before_disable(self):
        self.order();frappe.set_user('Administrator')
        email='cashier-fixture-'+uuid.uuid4().hex+'@example.invalid'
        user=frappe.get_doc({'doctype':'User','email':email,'first_name':'Nhân sự đối soát cũ','send_welcome_email':0,'enabled':1,'user_type':'System User','crm_availability':'Available','roles':[{'role':'Sales User'},{'role':b.CASHIER}]}).insert()
        from frappe.desk.form.assign_to import _add
        _add({'assign_to':[user.name],'doctype':'HSK Order','name':self.row.name,'notify':False})
        from hasaki_social_inbox.business_setup import migrate
        report=migrate()
        self.assertEqual(frappe.db.get_value('User',user.name,'enabled'),0)
        self.assertFalse(frappe.db.exists('ToDo',{'allocated_to':user.name,'status':'Open'}))
        receipt=b.read_record('RoleMigration',user.name)
        self.assertEqual(p.persona(receipt['to_user']),'manager');self.assertEqual(receipt['to_user'],self.users['manager'])
        self.assertTrue(frappe.db.exists('ToDo',{'allocated_to':receipt['to_user'],'status':'Open','reference_type':'HSK Order','reference_name':self.row.name}))

    def test_quote_revision_must_match_confirmed_order(self):
        self.qualify();preview=w.preview_quote(self.doc.name,self.items,1)
        first=w._save_quote(self.doc.name,self.items,preview['preview_token'],uuid.uuid4().hex,1)
        changed=[dict(self.items[0],qty=2)];preview=w.preview_quote(self.doc.name,changed,1)
        second=w._save_quote(self.doc.name,changed,preview['preview_token'],uuid.uuid4().hex,1)
        self.assertNotEqual(first['quote'],second['quote'])
        with self.assertRaises(frappe.ValidationError):x.confirm_sale(self.doc.name,first['quote'],uuid.uuid4().hex,1,1)
        sale=x.confirm_sale(self.doc.name,second['quote'],uuid.uuid4().hex,1,1)
        row=frappe.get_doc('HSK Order',sale['order']);deal=frappe.get_doc('CRM Deal',self.doc.deal)
        self.assertEqual(row.items[0].qty,2);self.assertEqual(row.grand_total,deal.deal_value)
    def test_sale_receipt_replay_after_completed_and_sales_terminal_readonly(self):
        self.ship();self.pay();self.deliver();self.login('sales')
        again=x.confirm_sale(self.doc.name,self.sale['quote'],uuid.uuid4().hex,1,1)
        self.assertEqual(again['order'],self.row.name);self.assertTrue(again['duplicate'])
        self.assertFalse(frappe.has_permission('CRM Deal','write',self.doc.deal))

    def test_unlinked_inbound_and_replay_are_counted_once(self):
        self.login('manager');today=str(now_datetime().date())
        before=tracking.dashboard(today,today,scope='demo')['current']
        peer='unlinked-'+uuid.uuid4().hex;event=uuid.uuid4().hex
        row=s.ingest('Facebook','demo-facebook',peer,peer,event,'Xin chào cửa hàng!',demo=True)
        x._process_inbound_intake(row['message']);doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
        self.assertFalse(doc.lead);self.assertFalse(doc.deal);self.assertFalse(doc.customer)
        after=tracking.dashboard(today,today,scope='demo')['current']
        self.assertEqual(after['received'],before['received']+1);self.assertEqual(after['conversations'],before['conversations']+1)
        self.assertEqual(after['leads'],before['leads'])
        replay=s.ingest('Facebook','demo-facebook',peer,peer,event,'Xin chào cửa hàng!',demo=True)
        self.assertFalse(replay['created']);again=tracking.dashboard(today,today,scope='demo')['current']
        self.assertEqual(again['received'],after['received']);self.assertEqual(again['conversations'],after['conversations'])

    def test_marketing_history_excludes_later_consultation_and_native_lead_share(self):
        self.qualify();message=s.send('Facebook',self.doc.name,'Nội dung tư vấn riêng sau bàn giao.',uuid.uuid4().hex)
        self.login('marketing')
        self.assertFalse(frappe.has_permission('CRM Lead','read',self.doc.lead))
        self.assertFalse(frappe.has_permission(s.MESSAGE,'read',message['name']))
        detail=workspace.detail(self.doc.name)
        self.assertNotIn(message['name'],{m['name'] for m in detail['messages']})
        self.assertIsNone(detail['conversation']['lead']);self.assertIsNone(detail['workflow']['lead'])

    def test_marketing_can_claim_unlinked_shared_queue_without_fake_email(self):
        self.login('manager');peer='shared-intake-'+uuid.uuid4().hex
        row=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Xin chào cửa hàng!',demo=True)
        doc=frappe.get_doc(s.CONVERSATION,row['conversation']);doc.assigned_to=None;s.internal(doc).save()
        self.login('marketing');result=x.accept_intake(doc.name,uuid.uuid4().hex)
        self.assertTrue(result['acknowledged']);doc.reload();lead=frappe.get_doc('CRM Lead',doc.lead)
        self.assertFalse(lead.email);self.assertFalse(lead.mobile_no);self.assertFalse(doc.customer)
        self.assertEqual(p.persona(doc.assigned_to),'care')

    def test_management_care_handover_preserves_sales_deal_ownership(self):
        self.order();sales=self.users['sales'];self.login('manager')
        b.handoff(self.doc.name,'CSKH',self.users['cskh'])
        self.assertEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'deal_owner'),sales)
        self.login('sales');self.assertEqual(workspace.order_record(self.row.name)['name'],self.row.name)

    def test_native_lead_without_conversation_preserves_owner_workflow(self):
        self.login('marketing');lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'Khách qua hotline','source':'Hotline','lead_owner':frappe.session.user,'status':'New'}).insert()
        lead.mobile_no='0900000001';lead.save();self.assertTrue(frappe.has_permission('CRM Lead','write',lead.name))
        frappe.set_user('Administrator');lead.lead_owner=self.users['cskh'];lead.save()
        self.login('cskh');lead.reload();lead.status='Contacted';lead.save()
        self.assertEqual(lead.status,'Contacted');self.assertFalse(frappe.db.exists(s.CONVERSATION,{'lead':lead.name}))
    def test_native_owned_contact_without_conversation_can_be_updated(self):
        self.login('cskh');contact=frappe.get_doc({'doctype':'Contact','first_name':'Liên hệ thực hành riêng'}).insert()
        contact.append('phone_nos',{'phone':'0900000002','is_primary_mobile_no':1});contact.save()
        self.assertTrue(frappe.has_permission('Contact','write',contact.name))

    def test_native_owner_change_cannot_share_a_lead_to_warehouse(self):
        self.accept();self.login('manager');lead=frappe.get_doc('CRM Lead',self.doc.lead)
        lead.lead_owner=self.users['warehouse']
        with self.assertRaises(frappe.PermissionError):lead.save()
        self.assertFalse(frappe.has_permission('CRM Lead','read',self.doc.lead,user=self.users['warehouse']))

    def test_native_conversion_and_contact_links_work_without_social_conversation(self):
        self.login('manager');lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'Khách tư vấn hotline','lead_owner':self.users['cskh'],'source':'Hotline','status':'Contacted'}).insert()
        self.login('cskh')
        from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
        deal_name=convert_to_deal(lead.name,if_converted='Return Existing')
        deal=frappe.get_doc('CRM Deal',deal_name);contact=deal.contacts[0].contact
        self.assertFalse(b.case(lead.name));self.assertTrue(frappe.has_permission('Contact','read',contact))
        self.login('manager');deal.deal_owner=self.users['sales'];deal.save()
        self.login('sales');self.assertTrue(frappe.has_permission('Contact','read',contact));self.assertTrue(frappe.has_permission('CRM Deal','read',deal.name));self.assertIn(contact,frappe.get_list('Contact',pluck='name'))
        self.login('cskh');self.assertTrue(frappe.has_permission('CRM Deal','read',deal.name))

    def test_assigned_woo_order_is_readonly_and_does_not_receive_social_rules(self):
        self.order();self.login('manager');row=frappe.copy_doc(self.row)
        row.source_channel='WooCommerce';row.source_store='Cửa hàng thử độc lập';row.customer=None;row.lead=None;row.deal=None;row.guest_full_name='Khách vãng lai thực hành';row.guest_phone='0900000003';row.external_order_id=uuid.uuid4().hex;row.integration_key='woo:'+row.source_store+':'+row.external_order_id;row.insert()
        from frappe.desk.form.assign_to import _add
        _add({'assign_to':[self.users['warehouse']],'doctype':'HSK Order','name':row.name,'notify':False})
        self.login('warehouse');snapshot=workspace.order_record(row.name)
        self.assertTrue(snapshot['fulfillment_only']);self.assertFalse(snapshot['can_fulfill']);self.assertNotIn('conversation',snapshot);self.assertEqual(snapshot['customer_info']['display_name'],'Khách vãng lai thực hành')
        self.assertFalse(frappe.has_permission('HSK Order','write',row.name))
    def test_department_order_views_require_their_own_capability(self):
        self.order();self.login('sales')
        for view in ('delivery','payments'):
            with self.assertRaises(frappe.PermissionError):workspace.order_list(view=view)
        self.login('warehouse')
        with self.assertRaises(frappe.PermissionError):workspace.order_list(view='payments')

    def test_sales_payment_request_after_shipping_is_not_reconciliation(self):
        self.ship();self.login('sales');rid=uuid.uuid4().hex
        request=pay.create_request(self.doc.name,self.row.name,'Bank Transfer',rid)
        self.assertEqual(request['payment'],self.sale['payment'])
        self.assertTrue(pay.create_request(self.doc.name,self.row.name,'Bank Transfer',rid)['duplicate'])
        payment=frappe.get_doc('HSK Payment',self.sale['payment'])
        self.assertEqual(payment.status,'Pending');self.assertEqual(payment.payment_method,'Bank Transfer')
        self.assertFalse(frappe.flags.get('hsk_payment_request_order'))
        self.assertFalse(frappe.has_permission('HSK Payment','write',payment.name))
        self.assertFalse(frappe.has_permission('HSK Order','write',self.row.name))
        with self.assertRaises(frappe.PermissionError):
            pay.confirm_payment(self.doc.name,self.row.name,payment.name,str(payment.amount),'COD','TEST-'+uuid.uuid4().hex,str(now_datetime()),uuid.uuid4().hex,verified=1)
        self.login('cskh')
        with self.assertRaises(frappe.PermissionError):pay.create_request(self.doc.name,self.row.name,'COD',uuid.uuid4().hex)

    def test_global_search_filters_each_document_before_returning_index_content(self):
        from hasaki_social_inbox import business_dashboard
        self.accept();self.login('manager')
        foreign=frappe.get_doc({'doctype':'CRM Lead','first_name':'Khách riêng khác phạm vi','lead_owner':self.users['sales'],'status':'New'}).insert()
        rows=[frappe._dict(doctype='CRM Lead',name=name,content='Synthetic indexed consultation',rank=1) for name in (self.doc.lead,foreign.name)]
        self.login('cskh')
        with patch('frappe.utils.global_search.search',return_value=rows):
            result=business_dashboard.search('consultation')
        self.assertEqual([r.name for r in result],[self.doc.lead])
        self.assertFalse(frappe.has_permission('CRM Lead','read',foreign.name))

    def test_same_currency_offline_and_foreign_delegation(self):
        from hasaki_social_inbox import business_dashboard as dashboard
        self.assertEqual(frappe.db.get_single_value('FCRM Settings','currency'),'VND')
        self.assertEqual(dashboard.get_exchange_rate('VND','VND'),1)
        with patch('crm.api.exchange_rate.get_exchange_rate',return_value=25000) as native:
            self.assertEqual(dashboard.get_exchange_rate('USD','VND'),25000)
            native.assert_called_once_with('USD','VND',None)
        self.order();deal=frappe.get_doc('CRM Deal',self.doc.deal)
        self.assertEqual(deal.currency,'VND');self.assertEqual(float(deal.exchange_rate),1)

    def test_home_metrics_scopes_and_care_navigation(self):
        from hasaki_social_inbox import business_dashboard as dashboard
        for role in ('marketing','cskh','sales','warehouse','manager'):
            self.login(role)
            live=dashboard.workspace('business');demo=dashboard.workspace('demo')
            self.assertEqual(live['scope'],'business');self.assertTrue(demo['metrics'])
            self.assertEqual(demo['currency'],'VND')
            if role=='warehouse':self.assertNotIn('revenue',{m['key'] for m in demo['metrics']})
        self.login('cskh');keys={n['key'] for n in p.capabilities()['navigation']}
        self.assertIn('products',keys);self.assertIn('order_read',keys)

    def test_warehouse_rejects_generic_payload_before_handler(self):
        from types import SimpleNamespace
        self.login('warehouse')
        previous=getattr(frappe.local,'request',None);form=frappe.local.form_dict
        try:
            for body in ({'doctype':'HSK Order'},{'doc':json.dumps({'doctype':'HSK Order','name':'never-written'})},{'docs':[{'doctype':'CRM Deal'}]}):
                frappe.local.request=SimpleNamespace(path='/api/method/frappe.client.set_value')
                frappe.local.form_dict=frappe._dict(body)
                with self.assertRaises(frappe.PermissionError):p.before_request()
        finally:frappe.local.request=previous;frappe.local.form_dict=form

    def test_live_customer_name_does_not_enable_demo_timing(self):
        with patch.object(frappe.db,'get_value',return_value='Facebook'):
            self.assertGreaterEqual(b.seconds({'lead':self.lead.name,'conversation':self.doc.name}),86400)

    def test_native_repeated_email_uid_timestamp_explained(self):
        from frappe.email.receive import InboundMail
        from types import SimpleNamespace
        frappe.set_user('Administrator')
        row=frappe.get_doc({'doctype':'Communication','communication_type':'Communication','communication_medium':'Email','sent_or_received':'Received','sender':'synthetic@example.invalid','recipients':'demo@example.invalid','subject':'Synthetic UID replay','content':'Synthetic audit content','uid':901,'message_id':'synthetic-'+uuid.uuid4().hex})
        row.insert()
        before=frappe.db.get_value('Communication',row.name,['*'],as_dict=True)
        mail=SimpleNamespace(uid=901,is_sender_same_as_receiver=lambda:False,is_exist_in_system=lambda:row,as_dict=lambda:{})
        returned=InboundMail.process(mail)
        after=frappe.db.get_value('Communication',row.name,['*'],as_dict=True)
        self.assertEqual(returned.name,row.name)
        self.assertEqual({k for k in before if before[k]!=after[k]},{'modified'})
        self.assertEqual(before['uid'],after['uid'])

    def test_care_foreign_same_role_profile_is_not_readable(self):
        self.accept();self.login('manager')
        other='care-'+uuid.uuid4().hex+'@example.invalid'
        frappe.set_user('Administrator')
        frappe.get_doc({'doctype':'User','email':other,'first_name':'Synthetic colleague','send_welcome_email':0,'roles':[{'role':'Sales User'},{'role':'CSKH Hasaki'}]}).insert()
        self.login('manager');foreign=frappe.get_doc({'doctype':'CRM Lead','first_name':'Synthetic private customer','lead_owner':other,'source':'Hotline'}).insert()
        self.login('cskh');self.assertFalse(frappe.has_permission('CRM Lead','read',foreign.name))
        self.assertFalse(frappe.get_list('CRM Lead',filters={'name':foreign.name},pluck='name'))
        self.login('manager');self.doc.lead=foreign.name;s.internal(self.doc).save()
        self.login('cskh');projection=workspace.detail(self.doc.name)
        self.assertIsNone(projection['workflow']['lead']);self.assertIsNone(projection['conversation']['lead'])

    def test_completed_customer_reply_does_not_reopen_or_duplicate(self):
        self.ship();self.pay();self.deliver();self.doc.reload()
        before={dt:frappe.db.count(dt) for dt in ('CRM Lead','CRM Deal','HSK Order','HSK Payment','CRM Task')}
        frappe.set_user('Administrator');mid=uuid.uuid4().hex
        new=s.ingest('Facebook','demo-facebook',self.peer,self.peer,mid,'Tôi quay lại hỏi cách sử dụng.',demo=True)
        x._process_inbound_intake(new['message'])
        replay=s.ingest('Facebook','demo-facebook',self.peer,self.peer,mid,'Tôi quay lại hỏi cách sử dụng.',demo=True)
        self.assertFalse(replay['created']);self.assertEqual(before,{dt:frappe.db.count(dt) for dt in before})
        self.assertEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'status'),'Won')
        self.assertTrue(frappe.db.get_value('CRM Lead',self.doc.lead,'converted'))

    def test_home_reply_metric_uses_actual_last_message(self):
        from hasaki_social_inbox import business_dashboard as dashboard
        self.accept();before=dashboard.workspace('demo');old=int(next(m['value'] for m in before['metrics'] if m['key']=='reply'))
        frappe.set_user('Administrator');s.ingest('Facebook','demo-facebook',self.peer,self.peer,uuid.uuid4().hex,'Tôi muốn hỏi thêm.',demo=True)
        self.login('cskh');new=dashboard.workspace('demo');self.assertEqual(int(next(m['value'] for m in new['metrics'] if m['key']=='reply')),old+1)
        s.send('Facebook',self.doc.name,'Hasaki đã nhận yêu cầu.',uuid.uuid4().hex)
        new=dashboard.workspace('demo');self.assertEqual(int(next(m['value'] for m in new['metrics'] if m['key']=='reply')),old)

    def test_foreign_contact_link_does_not_grant_access(self):
        self.accept();frappe.set_user('Administrator')
        foreign=frappe.get_doc({'doctype':'Contact','first_name':'Synthetic private contact'}).insert()
        self.doc.reload();self.doc.customer=foreign.name;s.internal(self.doc).save()
        self.login('cskh');self.assertFalse(frappe.has_permission('Contact','read',foreign.name))
        self.assertFalse(frappe.has_permission('Contact','write',foreign.name))
        self.assertFalse(frappe.get_list('Contact',filters={'name':foreign.name},pluck='name'))
        projection=workspace.detail(self.doc.name);self.assertIsNone(projection['conversation']['customer'])

    def test_unscoped_native_dashboard_cannot_mix_demo_with_business(self):
        from hasaki_social_inbox import business_dashboard
        self.login('manager')
        with self.assertRaises(frappe.PermissionError):business_dashboard.get_total_leads()
        self.assertIsInstance(tracking.dashboard(str(now_datetime().date()),str(now_datetime().date()),scope='demo')['current'],dict)

    def test_native_inherited_note_call_and_company_access_is_scoped(self):
        self.accept();frappe.set_user('Administrator')
        foreign=frappe.get_doc({'doctype':'CRM Lead','first_name':'Synthetic private history','lead_owner':self.users['sales']}).insert()
        note=frappe.get_doc({'doctype':'FCRM Note','title':'Synthetic private note','content':'Synthetic content','reference_doctype':'CRM Lead','reference_docname':foreign.name}).insert()
        organization=frappe.get_doc({'doctype':'CRM Organization','organization_name':'Synthetic private company '+uuid.uuid4().hex[:8]}).insert()
        self.login('cskh');self.assertFalse(frappe.has_permission('FCRM Note','read',note.name));self.assertFalse(frappe.get_list('FCRM Note',filters={'name':note.name},pluck='name'))
        self.login('warehouse')
        for dt in ('FCRM Note','CRM Call Log','CRM Organization'):self.assertFalse(frappe.get_list(dt,pluck='name'))
        self.assertFalse(frappe.has_permission('CRM Organization','read',organization.name))

    def test_qualified_deal_identity_cannot_be_relinked_through_native_api(self):
        self.qualify();deal=frappe.get_doc('CRM Deal',self.doc.deal)
        self.login('manager');foreign=frappe.get_doc({'doctype':'CRM Lead','first_name':'Synthetic unrelated lead','lead_owner':self.users['marketing']}).insert()
        self.login('sales');deal.lead=foreign.name
        with self.assertRaises(frappe.ValidationError):deal.save()
        self.assertEqual(frappe.db.get_value('CRM Deal',deal.name,'lead'),self.doc.lead)

    def test_old_sales_native_contact_and_deal_are_readonly_after_handoff(self):
        self.order();self.login('manager');b.handoff(self.doc.name,'CSKH',self.users['cskh'])
        self.login('sales')
        for dt,key in [('Contact',self.doc.customer),('CRM Deal',self.doc.deal)]:
            self.assertTrue(frappe.has_permission(dt,'read',key));self.assertFalse(frappe.has_permission(dt,'write',key))

    def test_marketing_cannot_read_legacy_owned_contact(self):
        frappe.set_user('Administrator');contact=frappe.get_doc({'doctype':'Contact','first_name':'Synthetic old contact','owner':self.users['marketing']}).insert()
        self.login('marketing');self.assertFalse(frappe.has_permission('Contact','read',contact.name))

    def test_assigned_chat_is_independent_of_foreign_crm_links_in_both_modes(self):
        self.qualify();frappe.set_user('Administrator');self.doc.reload()
        # Only this rollback-owned fixture represents an older converted case
        # assigned to Marketing while its CRM documents belong to an admin.
        for dt,name,field in [('CRM Lead',self.doc.lead,'lead_owner'),('CRM Deal',self.doc.deal,'deal_owner')]:
            frappe.db.set_value(dt,name,{field:'Administrator','owner':'Administrator'},update_modified=False)
        self.doc.assigned_to=self.users['marketing'];s.internal(self.doc).save()
        original=frappe.conf.get('hasaki_crm02_refactor_enabled')
        try:
            for enabled in (0,1):
                frappe.conf.hasaki_crm02_refactor_enabled=enabled;self.login('marketing')
                self.assertTrue(frappe.has_permission(s.CONVERSATION,'write',self.doc))
                for dt,name in [('CRM Lead',self.doc.lead),('CRM Deal',self.doc.deal)]:
                    self.assertFalse(frappe.has_permission(dt,'read',name))
                view=workspace.detail(self.doc.name)
                self.assertTrue(view['can_write']);self.assertTrue(view['messages'])
                self.assertIsNone(view['workflow']['lead']);self.assertIsNone(view['workflow']['deal'])
                self.assertEqual(view['workflow']['quotes'],[])
        finally:frappe.conf.hasaki_crm02_refactor_enabled=original
