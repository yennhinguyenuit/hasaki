import io
import unittest
import uuid
from contextlib import nullcontext
from unittest.mock import patch

import frappe
from frappe.utils import add_to_date,now_datetime
from hasaki_social_inbox import workflow as w,commerce as c,services as s,crm02 as b


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.enqueue=patch.object(frappe,'enqueue');self.enqueue.start()
        self.user=frappe.session.user;frappe.set_user('Administrator');frappe.db.savepoint('workflow_case')
        # This legacy suite isolates provider transport; real DEMO acknowledgements
        # and native assignment are exercised in test_crm02, not claimed live here.
        self.ack=patch.object(b,'acknowledge_conversation',return_value={'ack_at':str(now_datetime()),'ack_ref':None,'ack_channel':'Messenger'});self.ack.start()
        self.peer='workflow-fixture-'+uuid.uuid4().hex
        row=s.ingest('Facebook','synthetic-workflow-page',self.peer,self.peer,self.peer,'CRM02 synthetic fixture')
        self.doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
        self.doc.customer=frappe.get_all('Contact',filters={'first_name':['not like','TEST%']},pluck='name',limit=1)[0]
        self.doc.assigned_to='Administrator';s.internal(self.doc).save(ignore_permissions=True)
        self.product=frappe.get_all('CRM Product',filters={'disabled':0},pluck='name',limit=1)[0]
        self.items=[{'product':self.product,'qty':2}]

    def tearDown(self):
        frappe.db.rollback(save_point='workflow_case');frappe.set_user(self.user);frappe.realtime.clear_realtime_log()
        self.ack.stop();self.enqueue.stop()

    def lead(self):
        result=w._create_lead(self.doc.name,'Synthetic CRM02 '+self.peer)
        self.doc.reload();return frappe.get_doc('CRM Lead',result['lead'])

    def deal(self):
        if not self.doc.lead:self.lead()
        result=w._convert_lead(self.doc.name,1);self.doc.reload()
        return frappe.get_doc('CRM Deal',result['deal'])

    def quote(self):
        if not self.doc.deal:self.deal()
        p=w.preview_quote(self.doc.name,self.items,1)
        return w._save_quote(self.doc.name,self.items,p['preview_token'],'workflow-quote-000001',1)

    def test_summary_uses_existing_pipeline(self):
        value=w.summary(self.doc.name)
        self.assertIn('Ready to Close',[r.name for r in value['deal_statuses']])
        self.assertEqual(value['available_staff_count'],len(w.eligible_users()))

    def test_no_available_user_queues_without_rule_mutation(self):
        rules=frappe.get_all('Assignment Rule',fields=['name','modified','last_user'])
        with patch.object(b,'users_for_rule',return_value=[]):
            result=w._create_lead(self.doc.name,'Synthetic lead')
        self.assertEqual(result['assignment_mode'],'Queued')
        self.assertEqual(rules,frappe.get_all('Assignment Rule',fields=['name','modified','last_user']))

    def test_lead_explicit_creation_and_conversation_dedup(self):
        value=self.lead();again=w._create_lead(self.doc.name,'Ignored on retry')
        self.assertEqual(again['lead'],value.name);self.assertTrue(again['duplicate'])
        self.assertEqual(value.source,'Facebook');self.assertEqual(value.status,'New')

    def test_native_todo_is_owner_writer(self):
        lead=self.lead()
        self.assertTrue(frappe.db.exists('ToDo',{'reference_type':'CRM Lead','reference_name':lead.name,
            'allocated_to':lead.lead_owner,'status':'Open'}))

    def test_duplicate_phone_does_not_auto_merge(self):
        value=self.lead();value.mobile_no='0987001234';value.save()
        self.doc.lead=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):w._create_lead(self.doc.name,'Other',mobile_no='0987001234')

    def test_native_convert_reuses_verified_contact_and_history(self):
        contacts=frappe.db.count('Contact');deal=self.deal();lead=frappe.get_doc('CRM Lead',self.doc.lead)
        self.assertEqual(frappe.db.count('Contact'),contacts);self.assertEqual(lead.converted,1)
        self.assertEqual(lead.status,'Converted');self.assertEqual(deal.lead,lead.name)
        self.assertIn(self.doc.customer,[r.contact for r in deal.contacts])
        self.assertTrue(w._convert_lead(self.doc.name,1)['duplicate'])

    def test_convert_requires_identity_confirmation(self):
        self.lead()
        with self.assertRaises(frappe.ValidationError):w._convert_lead(self.doc.name,0)

    def test_convert_does_not_create_organization(self):
        value=self.lead();value.organization='Synthetic non-existing organization';value.save()
        with self.assertRaises(frappe.ValidationError):w._convert_lead(self.doc.name,1)

    def test_stage_keeps_native_status_history(self):
        lead=self.lead();count=len(lead.status_change_log)
        result=w._set_stage(self.doc.name,'lead','Contacted',str(lead.modified))
        lead.reload();self.assertEqual(result['status'],'Contacted');self.assertGreater(len(lead.status_change_log),count)

    def test_stale_stage_update_rejected(self):
        lead=self.lead()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Contacted','2000-01-01')

    def test_cannot_mark_converted_without_native_conversion(self):
        lead=self.lead()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Converted',str(lead.modified))

    def test_lost_status_uses_native_required_reason(self):
        lead=self.lead()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Unqualified',str(lead.modified))

    def test_note_escapes_html_and_idempotency(self):
        self.lead();note='<img src=x onerror=alert(1)> Sensitive test text'
        a=w._add_note(self.doc.name,note,'workflow-note-000001');b=w._add_note(self.doc.name,note,'workflow-note-000001')
        self.assertEqual(a['name'],b['name']);self.assertTrue(b['duplicate'])
        self.assertNotIn('<img',frappe.get_doc('Comment',a['name']).content)

    def test_note_request_id_reuse_rejected(self):
        self.lead();w._add_note(self.doc.name,'First','workflow-note-000001')
        with self.assertRaises(frappe.ValidationError):w._add_note(self.doc.name,'Other','workflow-note-000001')

    def test_quote_requires_deal_and_verified_contact(self):
        self.lead()
        with self.assertRaises(frappe.ValidationError):w.preview_quote(self.doc.name,self.items,1)

    def test_quote_updates_native_deal_rows_and_signed_snapshot(self):
        result=self.quote();deal=frappe.get_doc('CRM Deal',self.doc.deal);snap=w.read_quote(self.doc,result['quote'])
        self.assertEqual(deal.products[0].product_code,self.product)
        self.assertEqual(deal.products[0].qty,2);self.assertEqual(deal.status,'Proposal/Quotation')
        self.assertEqual(deal.total,float(snap['grand_total']));self.assertEqual(deal.total,deal.net_total)
        self.assertNotIn('cost_price',snap['items'][0]);self.assertEqual(deal.products[0].amount,deal.total)

    def test_quote_retry_is_idempotent(self):
        a=self.quote();b=w._save_quote(self.doc.name,self.items,'expired-not-needed','workflow-quote-000001',1)
        self.assertEqual(a['quote'],b['quote']);self.assertTrue(b['duplicate'])

    def test_changed_deal_invalidates_quote_preview(self):
        deal=self.deal();p=w.preview_quote(self.doc.name,self.items,1);deal.next_step='Synthetic edit';deal.save()
        with self.assertRaises(frappe.ValidationError):w._save_quote(self.doc.name,self.items,p['preview_token'],'workflow-quote-000001',1)

    def test_changed_cart_invalidates_quote_preview(self):
        self.deal();p=w.preview_quote(self.doc.name,self.items,1)
        with self.assertRaises(frappe.ValidationError):w._save_quote(self.doc.name,[{'product':self.product,'qty':3}],p['preview_token'],'workflow-quote-000001',1)

    def test_quote_snapshot_cannot_cross_contact(self):
        value=self.quote();self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):w.read_quote(self.doc,value['quote'])

    def test_quote_pdf_is_actual_private_response(self):
        value=self.quote();old=frappe.local.response
        try:
            frappe.local.response=frappe._dict();w.download_quote(self.doc.name,value['quote'])
            self.assertEqual(frappe.local.response.type,'pdf');self.assertTrue(frappe.local.response.filecontent.startswith(b'%PDF-'))
        finally:frappe.local.response=old

    def test_followup_task_and_dedup(self):
        self.lead();s.send('Facebook',self.doc.name,'Synthetic actual contact',uuid.uuid4().hex) if self.doc.platform=='Demo' else b.contact_performed(b.case(self.doc.lead),'synthetic-performed-contact',now_datetime())
        due=str(add_to_date(now_datetime(),days=1))
        a=w._schedule_task(self.doc.name,'followup',due,'workflow-task-000001');again=w._schedule_task(self.doc.name,'followup',due,'workflow-task-000001')
        self.assertEqual(a['task'],again['task']);self.assertTrue(again['duplicate'])
        row=frappe.get_doc('CRM Task',a['task']);self.assertEqual(row.reference_docname,self.doc.lead)
        with self.assertRaises(frappe.ValidationError):w._complete_task(self.doc.name,a['task'])

    def test_task_rejects_past_date(self):
        self.lead()
        with self.assertRaises(frappe.ValidationError):w._schedule_task(self.doc.name,'followup','2000-01-01','workflow-task-000001')

    def test_task_cannot_modify_other_conversation_task(self):
        self.lead();task=frappe.get_all('CRM Task',pluck='name',limit=1)[0]
        with self.assertRaises(frappe.PermissionError):w._complete_task(self.doc.name,task)

    def test_muted_email_rejected_not_claimed_sent(self):
        self.lead();preview=w.acknowledgement_preview(self.doc.name)
        self.assertFalse(preview['sent'])
        with patch.dict(frappe.conf,{'mute_emails':1}):
            with self.assertRaises(frappe.ValidationError):w._send_acknowledgement(self.doc.name,'workflow-email-000001')

    def test_guest_and_other_staff_cannot_use_workflow(self):
        for user in ('Guest','tuvan@hasaki.example'):
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError):w.summary(self.doc.name)

    def test_removed_zalo_demo_rejected(self):
        with self.assertRaises(frappe.PermissionError):s.ingest('Zalo','demo-zalo',self.peer,self.peer,'demo-'+self.peer,'Demo',demo=True)

    def test_removed_zalo_workflow_and_commerce_rejected(self):
        for call in (lambda:c.products(self.doc.name,channel='Zalo'),lambda:w.summary(self.doc.name,channel='Zalo'),lambda:w.create_lead(self.doc.name,'Removed',channel='Zalo')):
            with self.assertRaises(frappe.PermissionError):call()

    def test_full_crm02_backend_scenario_rollback_no_provider_send(self):
        counts={dt:frappe.db.count(dt) for dt in ('HSK Payment','Contact','CRM Product')}
        self.lead();w._add_note(self.doc.name,'Synthetic needs: dry skin; consent recorded','workflow-crm02-note-0001')
        self.deal();self.quote();deal=frappe.get_doc('CRM Deal',self.doc.deal)
        for stage in ('Negotiation','Ready to Close'):
            w._set_stage(self.doc.name,'deal',stage,str(deal.modified));deal.reload()
        preview=c.preview_order(self.doc.name,self.items,1,20000)
        value=c._create_order(self.doc.name,self.items,preview['preview_token'],'workflow-crm02-order-0001',1,20000)
        order=frappe.get_doc('HSK Order',value['order']);self.assertTrue(c.pdf_bytes(order).startswith(b'%PDF-'))
        for stage in ('Processing','Shipping'):
            w._track_order(self.doc.name,order.name,stage,str(order.modified));order.reload()
        with self.assertRaises(frappe.ValidationError):w._track_order(self.doc.name,order.name,'Completed',str(order.modified))
        deal.reload()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'deal','Won',str(deal.modified))
        payment=c._create_pending_payment(self.doc.name,order.name,1)['payment']
        from hasaki_social_inbox.payments import confirm_payment
        with patch.object(s,'inbound_transaction',side_effect=lambda *a,**k:nullcontext()):
            confirm_payment(self.doc.name,order.name,payment,order.grand_total,'COD','TEST-'+uuid.uuid4().hex,str(now_datetime()),uuid.uuid4().hex,verified=1)
            b.record_delivery(self.doc.name,order.name,'Delivered',uuid.uuid4().hex,'Synthetic delivery proof',1)
            order.reload();deal.reload()
            self.assertEqual(order.status,'Completed');self.assertEqual(order.payment_status,'Paid');self.assertEqual(deal.status,'Won')
            task=b.case(self.doc.lead)['aftercare_task']
            self.assertEqual(b.complete_task(self.doc.name,task,'Synthetic aftercare outcome')['status'],'Done')
        self.assertEqual(counts['Contact'],frappe.db.count('Contact'))
        self.assertEqual(counts['CRM Product'],frappe.db.count('CRM Product'))
        self.assertEqual(counts['HSK Payment']+1,frappe.db.count('HSK Payment'))

    def test_order_tracking_rejects_skipped_status(self):
        p=c.preview_order(self.doc.name,self.items,1);value=c._create_order(self.doc.name,self.items,p['preview_token'],'workflow-track-order-0001',1)
        order=frappe.get_doc('HSK Order',value['order'])
        with self.assertRaises(frappe.ValidationError):w._track_order(self.doc.name,order.name,'Completed',str(order.modified))

    def test_pending_payment_is_explicit_and_idempotent(self):
        p=c.preview_order(self.doc.name,self.items,1);value=c._create_order(self.doc.name,self.items,p['preview_token'],'workflow-pending-order-0001',1)
        a=c._create_pending_payment(self.doc.name,value['order'],1);b=c._create_pending_payment(self.doc.name,value['order'],1)
        self.assertEqual(a['payment'],b['payment']);self.assertTrue(b['duplicate'])
        payment=frappe.get_doc('HSK Payment',a['payment'])
        self.assertEqual(payment.status,'Pending');self.assertFalse(payment.paid_at)
        self.assertEqual(frappe.db.get_value('HSK Order',value['order'],'payment_status'),'Pending')

    def test_pending_payment_cannot_use_old_customer_order(self):
        order=frappe.get_all('HSK Order',pluck='name',limit=1)[0]
        with self.assertRaises(frappe.PermissionError):c._create_pending_payment(self.doc.name,order,1)

    def test_test_customer_label_uses_explicit_test_name(self):
        contact=frappe.get_doc({'doctype':'Contact','first_name':'TEST - DEMO synthetic workflow'}).insert()
        self.assertTrue(c.test_customer(contact.name));self.assertFalse(c.test_customer(self.doc.customer))

    def test_manual_manager_assignment_without_changing_availability(self):
        before=frappe.db.get_value('User','Administrator','crm_availability')
        with self.assertRaises(frappe.ValidationError):
            w._create_lead(self.doc.name,'TEST - DEMO manual assignment',manual_owner='Administrator')
        self.assertEqual(frappe.db.get_value('User','Administrator','crm_availability'),before)

    def test_summary_uses_string_concurrency_token(self):
        self.deal();value=w.summary(self.doc.name)
        self.assertIsInstance(value['deal']['modified'],str)

    def test_signed_version_accepts_only_background_timestamp_change(self):
        lead=self.lead();modified=str(lead.modified);version=w.document_version(lead)
        frappe.db.set_value('CRM Lead',lead.name,'modified',add_to_date(now_datetime(),seconds=2),update_modified=False)
        w._set_stage(self.doc.name,'lead','Contacted',modified,version=version)
        self.assertEqual(frappe.db.get_value('CRM Lead',lead.name,'status'),'Contacted')

    def test_signed_version_rejects_changed_business_data(self):
        lead=self.lead();modified=str(lead.modified);version=w.document_version(lead)
        lead.first_name='Other staff synthetic edit';lead.save()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Contacted',modified,version=version)

    def test_forged_version_rejected(self):
        lead=self.lead()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'lead','Contacted','2000-01-01',version='0'*64)

    def test_quote_preview_survives_timestamp_only_native_job(self):
        deal=self.deal();p=w.preview_quote(self.doc.name,self.items,1)
        frappe.db.set_value('CRM Deal',deal.name,'modified',add_to_date(now_datetime(),seconds=2),update_modified=False)
        value=w._save_quote(self.doc.name,self.items,p['preview_token'],'workflow-quote-background-0001',1)
        self.assertFalse(value['duplicate'])

    def test_test_pdf_has_visible_test_and_no_collection_label(self):
        contact=frappe.get_doc({'doctype':'Contact','first_name':'TEST - DEMO synthetic workflow'}).insert()
        self.doc.customer=contact.name;s.internal(self.doc).save(ignore_permissions=True)
        p=c.preview_order(self.doc.name,self.items,1);value=c._create_order(self.doc.name,self.items,p['preview_token'],'workflow-test-label-0001',1)
        order=frappe.get_doc('HSK Order',value['order'])
        with patch('frappe.utils.pdf.get_pdf',return_value=b'%PDF-fixture') as render:
            c.pdf_bytes(order)
            self.assertIn('TEST – DEMO',render.call_args.args[0]);self.assertIn('KHÔNG GIAO HÀNG / KHÔNG THU TIỀN',render.call_args.args[0])

    def test_quotation_send_uses_provider_dedup_and_document_history(self):
        value=self.quote()
        cfg={'account_id':self.doc.provider_account_id}
        with patch('hasaki_social_inbox.adapters.configured',return_value=cfg),patch('hasaki_social_inbox.adapters.deliver',return_value={'status':'Sent','id':'synthetic-mid'}) as send,patch.object(frappe.db,'commit'),patch.object(s,'inbound_transaction',side_effect=lambda *a,**k:nullcontext()):
            a=w.send_quote(self.doc.name,value['quote'],'workflow-quote-send-0001',1)
            b=w.send_quote(self.doc.name,value['quote'],'workflow-quote-send-0001',1)
            self.assertTrue(b['duplicate']);self.assertEqual(send.call_count,1)
            msg=frappe.get_doc(s.MESSAGE,a['name']);self.assertEqual(msg.message_origin,'CRM Quote');self.assertIn(value['quote'],msg.attachments_json)


def run():
    stream=io.StringIO();frappe.db.rollback()
    try:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(WorkflowTests))
        return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'errors':len(result.errors),'failed':len(result.failures),'details':stream.getvalue()}
    finally:frappe.db.rollback()
