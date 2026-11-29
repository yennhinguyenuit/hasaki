import io,json,unittest,uuid
from contextlib import nullcontext
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime
from hasaki_social_inbox import workspace as ws, tracking as t, workflow as w, commerce as c, services as s
from hasaki_social_inbox.tests.test_workflow import WorkflowTests


class WorkspaceTests(unittest.TestCase):
    setUp=WorkflowTests.setUp
    tearDown=WorkflowTests.tearDown
    lead=WorkflowTests.lead
    deal=WorkflowTests.deal

    def fresh(self):
        self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True)

    def save_customer(self,**kwargs):
        args={'conversation':self.doc.name,'first_name':'TEST - DEMO UI '+self.peer,
            'email':self.peer+'@hasaki.example','identity_confirmed':1,'manual_owner':'Administrator'}
        args.update(kwargs)
        with patch.object(s,'inbound_transaction',return_value=nullcontext()):return ws.save_customer(**args)

    def checkout(self,**kwargs):
        preview=c.preview_order(self.doc.name,self.items,1)
        args={'conversation':self.doc.name,'items':self.items,'preview_token':preview['preview_token'],'request_id':'ui-checkout-request-001','identity_confirmed':1}
        args.update(kwargs)
        with patch.object(s,'inbound_transaction',return_value=nullcontext()):return ws.checkout(**args)

    def test_explicit_save_creates_and_links_one_contact_and_lead(self):
        self.fresh();contacts=frappe.db.count('Contact');leads=frappe.db.count('CRM Lead');result=self.save_customer();self.doc.reload()
        self.assertEqual(self.doc.customer,result['contact']);self.assertEqual(self.doc.lead,result['lead'])
        self.assertEqual(frappe.db.count('Contact'),contacts+1);self.assertEqual(frappe.db.count('CRM Lead'),leads+1)
        self.assertEqual(frappe.get_doc('CRM Lead',result['lead']).email,self.peer+'@hasaki.example')

    def test_customer_retry_is_idempotent(self):
        self.fresh();a=self.save_customer();b=self.save_customer();self.assertEqual(a['contact'],b['contact']);self.assertTrue(b['duplicate'])

    def test_customer_retry_changed_details_rejected(self):
        self.fresh();self.save_customer()
        with self.assertRaises(frappe.ValidationError):self.save_customer(first_name='Different customer')

    def test_customer_requires_identity_attestation(self):
        self.fresh()
        with self.assertRaises(frappe.ValidationError):self.save_customer(identity_confirmed=0)

    def test_contact_only_does_not_create_lead_and_can_be_edited(self):
        self.fresh();count=frappe.db.count('CRM Lead');result=self.save_customer(action='create_contact');self.doc.reload()
        self.assertFalse(self.doc.lead);self.assertEqual(frappe.db.count('CRM Lead'),count)
        contact=frappe.get_doc('Contact',result['contact'])
        self.save_customer(action='edit',contact=contact.name,contact_modified=str(contact.modified),first_name='TEST - DEMO Updated')
        contact.reload();self.assertEqual(contact.first_name,'TEST - DEMO Updated');self.assertEqual(frappe.db.count('CRM Lead'),count)

    def test_lead_only_does_not_create_contact(self):
        self.fresh();count=frappe.db.count('Contact');result=self.save_customer(action='create_lead');self.doc.reload()
        self.assertEqual(frappe.db.count('Contact'),count);self.assertTrue(result['lead']);self.assertFalse(self.doc.customer)

    def test_explicit_link_allows_contact_without_lead(self):
        contact=self.doc.customer;self.fresh();self.save_customer(action='link',contact=contact);self.doc.reload()
        self.assertEqual(self.doc.customer,contact);self.assertFalse(self.doc.lead)

    def test_unlinked_note_is_retained_and_idempotent_without_lead(self):
        self.fresh();count=frappe.db.count('CRM Lead')
        with patch.object(s,'inbound_transaction',return_value=nullcontext()):
            a=ws.add_consultation_note(self.doc.name,'Skin care note','ui-note-request-00001');b=ws.add_consultation_note(self.doc.name,'Skin care note','ui-note-request-00001')
        self.assertEqual(a['name'],b['name']);self.assertTrue(b['duplicate']);self.assertEqual(frappe.db.count('CRM Lead'),count)
        self.assertEqual(frappe.get_doc('Comment',a['name']).reference_name,self.doc.name)

    def test_lead_consultation_history_remains_visible_after_conversion(self):
        self.lead();w._add_note(self.doc.name,'Lead consultation before conversion','lead-note-request-00001');self.deal()
        self.assertTrue(any('Lead consultation before conversion' in r['text'] for r in ws.detail(self.doc.name)['notes']))

    def test_linked_customer_previous_orders_are_permission_scoped_and_read_only(self):
        sku=frappe.db.get_value('CRM Product',self.product,'product_code')
        order=frappe.get_doc({'doctype':'HSK Order','source_channel':'Manual','customer':self.doc.customer,'order_date':now_datetime(),'currency':'VND','status':'Pending','grand_total':100000,'items':[{'product':self.product,'sku':sku,'qty':1,'unit_price':100000,'line_total':100000,'cost_price':1}]}).insert()
        before=frappe.get_doc('HSK Order',order.name).as_dict();rows=ws.detail(self.doc.name)['customer_orders'];self.assertIn(order.name,[r.name for r in rows]);self.assertEqual(before,frappe.get_doc('HSK Order',order.name).as_dict());self.assertTrue(all('cost_price' not in r for r in rows))

    def test_duplicate_details_require_explicit_link(self):
        self.fresh();a=self.save_customer();self.doc.reload();self.doc.customer=None;self.doc.lead=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):self.save_customer()
        self.assertTrue(frappe.db.exists('Contact',a['contact']))

    def test_contact_lead_edit_updates_both_and_preserves_secondary_email(self):
        self.fresh();a=self.save_customer();self.doc.reload();contact=frappe.get_doc('Contact',a['contact']);contact.append('email_ids',{'email_id':self.peer+'-secondary@hasaki.example'});contact.save()
        lead=frappe.get_doc('CRM Lead',a['lead'])
        self.save_customer(action='edit',contact=contact.name,lead=lead.name,email=self.peer+'-new@hasaki.example',contact_modified=str(contact.modified),lead_modified=str(lead.modified))
        contact.reload();lead.reload();self.assertEqual(contact.email_id,lead.email);self.assertIn(self.peer+'-secondary@hasaki.example',[r.email_id for r in contact.email_ids])

    def test_contact_edit_stale_version_rejected(self):
        self.fresh();a=self.save_customer()
        with self.assertRaises(frappe.ValidationError):self.save_customer(action='edit',contact=a['contact'],lead=a['lead'],contact_modified='2000-01-01',lead_modified='2000-01-01')

    def test_converted_lead_not_silently_rewritten(self):
        self.fresh();a=self.save_customer();self.doc.reload();w._convert_lead(self.doc.name,1)
        contact=frappe.get_doc('Contact',a['contact']);lead=frappe.get_doc('CRM Lead',a['lead'])
        with self.assertRaises(frappe.ValidationError):self.save_customer(action='edit',contact=contact.name,lead=lead.name,contact_modified=str(contact.modified),lead_modified=str(lead.modified))

    def test_checkout_requires_lead(self):
        with self.assertRaises(frappe.ValidationError):self.checkout()

    def test_checkout_persists_contact_lead_deal_order_payment_links(self):
        self.deal();self.doc.reload();result=self.checkout();order=frappe.get_doc('HSK Order',result['order']);payment=frappe.get_doc('HSK Payment',result['payment'])
        self.assertEqual((order.customer,order.lead,order.deal),(self.doc.customer,self.doc.lead,self.doc.deal));self.assertEqual(payment.order,order.name)
        self.assertEqual(order.payment_status,'Pending');self.assertEqual(payment.status,'Pending');self.assertFalse(payment.paid_at)
        self.assertEqual(order.grand_total,sum(r.line_total for r in order.items));self.assertEqual(payment.amount,order.grand_total)

    def test_checkout_retry_does_not_duplicate_order_or_payment(self):
        self.lead();a=self.checkout();b=self.checkout();self.assertEqual((a['order'],a['payment']),(b['order'],b['payment']));self.assertTrue(b['duplicate'])

    def test_checkout_rejects_client_price(self):
        self.lead()
        with self.assertRaises(frappe.ValidationError):self.checkout(items=[{'product':self.product,'qty':1,'price':1}])

    def test_order_read_matches_conversation_and_existing_controller(self):
        self.lead();result=self.checkout();value=ws.order_record(result['order']);self.assertEqual(value['conversation'],self.doc.name);self.assertEqual(value['payments'][0]['name'],result['payment'])

    def test_other_staff_cannot_read_social_order_context(self):
        self.lead();result=self.checkout();frappe.set_user('tuvan@hasaki.example')
        with self.assertRaises(frappe.PermissionError):ws.order_record(result['order'])

    def test_guest_cannot_read_inbox_or_tracking(self):
        frappe.set_user('Guest')
        for fn in (ws.inbox,lambda:t.dashboard('2026-11-28','2026-11-28')):
            with self.assertRaises(frappe.PermissionError):fn()

    def test_unknown_scope_and_bad_date_range_rejected(self):
        for args in (('2026-12-01','2026-01-01','business'),('2020-01-01','2026-01-01','business'),('2026-01-01','2026-01-02','all')):
            with self.assertRaises(frappe.ValidationError):t.dashboard(*args)

    def test_catalog_image_available_without_cost_price(self):
        row=ws.catalog(self.doc.name)[0];self.assertIn('image',row);self.assertNotIn('custom_cost_price',row)

    def test_identity_card_uses_linked_database_contact(self):
        value=ws.customer_card(self.doc);self.assertTrue(value['linked']);self.assertEqual(value['name'],self.doc.customer)

    def test_tracking_excludes_test_by_default(self):
        self.fresh();self.save_customer();self.doc.reload()
        with patch.object(ws,'visible_conversations',return_value=[self.doc]),patch.object(ws,'list_projection',return_value=[]):
            self.assertEqual(t.dashboard(str(now_datetime().date()),str(now_datetime().date()))['current']['conversations'],0)

    def test_tracking_test_scope_reads_real_fixture(self):
        self.fresh();self.save_customer();self.doc.reload()
        with patch.object(ws,'visible_conversations',return_value=[self.doc]),patch.object(ws,'list_projection',return_value=[]):
            value=t.dashboard(str(now_datetime().date()),str(now_datetime().date()),scope='test');self.assertEqual(value['current']['received'],1);self.assertEqual(value['current']['leads'],1)

    def test_customer_search_uses_name_not_external_id(self):
        self.fresh();self.save_customer();self.doc.reload()
        result=ws.inbox(search=self.peer);self.assertIn(self.doc.name,[r.name for r in result['rows']])

    def test_read_marker_does_not_change_business_rows(self):
        before=frappe.get_doc(s.CONVERSATION,self.doc.name).as_dict();msg=frappe.db.get_value(s.MESSAGE,{'conversation':self.doc.name},'name')
        try:ws.mark_read(self.doc.name,msg);self.assertEqual(before,frappe.get_doc(s.CONVERSATION,self.doc.name).as_dict())
        finally:frappe.cache.hdel(ws.read_key(),self.doc.name)

    def test_unread_cannot_mark_other_conversation_message(self):
        other=s.ingest('Facebook','synthetic-workflow-page',self.peer+'x',self.peer+'x',self.peer+'x','Other')
        with self.assertRaises(frappe.PermissionError):ws.mark_read(self.doc.name,other['message'])


class MetricTests(unittest.TestCase):
    def msg(self,name,direction,time,status='Received',sender='Administrator'):
        return frappe._dict(name=name,conversation='fixture',direction=direction,sent_at='2026-11-28 '+time,creation='2026-11-28 '+time,delivery_status=status,sender=sender)
    def test_burst_uses_first_inbound_and_one_reply(self):
        rows=[self.msg('1','Inbound','10:00:00'),self.msg('2','Inbound','10:00:20'),self.msg('3','Outbound','10:01:00','Sent')]
        result=t.response_episodes(rows,*t.bounds('2026-11-28','2026-11-28'));self.assertEqual(len(result),1);self.assertEqual(result[0]['seconds'],60)
    def test_failed_or_pending_outbound_is_not_a_response(self):
        rows=[self.msg('1','Inbound','10:00:00'),self.msg('2','Outbound','10:01:00','Failed'),self.msg('3','Outbound','10:02:00','Pending')]
        result=t.response_episodes(rows,*t.bounds('2026-11-28','2026-11-28'));self.assertIsNone(result[0]['seconds'])
    def test_unanswered_episode_remains_in_denominator(self):
        rows=[self.msg('1','Inbound','10:00:00'),self.msg('2','Outbound','10:01:00','Read'),self.msg('3','Inbound','11:00:00')]
        start,end=t.bounds('2026-11-28','2026-11-28');value=t.period_summary([],rows,[],[],start,end);self.assertEqual(value['response_rate'],50);self.assertEqual(value['response_seconds'],60)
    def test_outside_period_reply_does_not_rewrite_period(self):
        rows=[self.msg('1','Inbound','23:59:00'),frappe._dict(name='2',conversation='fixture',direction='Outbound',sent_at='2026-11-29 00:01:00',delivery_status='Sent')]
        self.assertIsNone(t.response_episodes(rows,*t.bounds('2026-11-28','2026-11-28'))[0]['seconds'])
    def test_revenue_only_completed_paid_and_not_cancelled(self):
        start,end=t.bounds('2026-11-28','2026-11-28');orders=[frappe._dict(order_date='2026-11-28 12:00:00',status=status,payment_status=payment,grand_total=100) for status,payment in [('Completed','Paid'),('Completed','Pending'),('Pending','Paid'),('Cancelled','Paid'),('Completed','Refunded')]]
        value=t.period_summary([],[],orders,[],start,end);self.assertEqual(value['revenue'],'100');self.assertEqual(value['orders'],4);self.assertEqual(value['order_value'],'400')
    def test_empty_response_metrics_are_null_not_fake_zero(self):
        value=t.period_summary([],[],[],[],*t.bounds('2026-11-28','2026-11-28'));self.assertIsNone(value['response_rate']);self.assertIsNone(value['response_seconds'])


def run():
    stream=io.StringIO();suite=unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (WorkspaceTests,MetricTests)])
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors),'failed':len(result.failures),'errors':len(result.errors),'details':stream.getvalue()}
