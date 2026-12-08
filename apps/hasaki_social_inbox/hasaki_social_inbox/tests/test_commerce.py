import io
import json
import time
import unittest
import uuid
from unittest.mock import patch, Mock

import frappe
from hasaki_social_inbox import commerce as c, services as s
from hasaki_social_inbox.adapters import messenger as transport


class CommerceTests(unittest.TestCase):
    def setUp(self):
        self.user=frappe.session.user;frappe.set_user('Administrator');frappe.db.savepoint('commerce_case')
        self.peer='commerce-fixture-'+uuid.uuid4().hex
        result=s.ingest('Facebook','synthetic-commerce-page',self.peer,self.peer,self.peer,'Synthetic commerce test')
        self.doc=frappe.get_doc(s.CONVERSATION,result['conversation'])
        self.doc.customer=frappe.get_all('Contact',filters={'first_name':['not like','TEST%']},pluck='name',limit=1)[0]
        s.internal(self.doc).save(ignore_permissions=True)
        self.product=frappe.get_all('CRM Product',filters={'disabled':0},pluck='name',limit=1)[0]
        self.items=[{'product':self.product,'qty':2}]
        self.cfg={'graph_version':'v27.0','account_id':'123','access_token':'SYNTHETIC_ONLY'}

    def tearDown(self):
        frappe.db.rollback(save_point='commerce_case');frappe.set_user(self.user)
        frappe.realtime.clear_realtime_log()

    def preview(self):return c.preview_order(self.doc.name,self.items,1,20000)
    def create(self,request='fixture-request-000001',preview=None,items=None):
        return c._create_order(self.doc.name,items or self.items,(preview or self.preview())['preview_token'],request,1,20000)

    def test_catalog_reuses_master_and_hides_cost(self):
        rows=c.products(self.doc.name,'');self.assertTrue(rows)
        self.assertNotIn('custom_cost_price',rows[0])

    def test_preview_server_totals_no_cost_no_order(self):
        before=frappe.db.count('HSK Order');result=self.preview()
        price=frappe.db.get_value('CRM Product',self.product,'standard_rate')
        self.assertEqual(float(result['preview']['grand_total']),2*price+20000)
        self.assertNotIn('cost_price',result['preview']['items'][0]);self.assertEqual(frappe.db.count('HSK Order'),before)

    def test_identity_attestation_required(self):
        with self.assertRaises(frappe.ValidationError):c.preview_order(self.doc.name,self.items,0)

    def test_unlinked_contact_rejected(self):
        self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):self.preview()

    def test_cart_rejects_price_injection_and_duplicate(self):
        for items in ([{'product':self.product,'qty':1,'unit_price':1}],self.items+self.items):
            with self.assertRaises(frappe.ValidationError):c.cart_rows(items)

    def test_nonfinite_and_fractional_quantity_rejected(self):
        for qty in ('NaN','Infinity',0,-1,1.5,1001):
            with self.assertRaises(frappe.ValidationError):c.cart_rows([{'product':self.product,'qty':qty}])

    def test_changed_cart_rejected_by_signature(self):
        p=self.preview()
        with self.assertRaises(frappe.ValidationError):self.create(preview=p,items=[{'product':self.product,'qty':3}])

    def test_expired_preview_rejected(self):
        p=self.preview()
        with patch.object(c.time,'time',return_value=time.time()+601):
            with self.assertRaises(frappe.ValidationError):self.create(preview=p)

    def test_contact_change_invalidates_preview(self):
        p=self.preview();self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):self.create(preview=p)

    def test_order_uses_unchanged_a48_controller_and_no_payment(self):
        payments=frappe.db.count('HSK Payment');result=self.create();order=frappe.get_doc('HSK Order',result['order'])
        self.assertEqual(order.source_channel,'Manual');self.assertEqual(order.source_store,'Messenger')
        self.assertEqual(order.customer,self.doc.customer);self.assertEqual(order.payment_status,'Pending')
        self.assertEqual(order.status,'Pending');self.assertEqual(len(order.status_history),1)
        self.assertEqual(order.items[0].product,self.product);self.assertEqual(order.items[0].qty,2)
        self.assertEqual(order.grand_total,sum(r.line_total for r in order.items)+order.shipping_total)
        self.assertEqual(frappe.db.count('HSK Payment'),payments)

    def test_duplicate_order_retry_returns_same_order(self):
        a=self.create();b=self.create();self.assertEqual(a['order'],b['order']);self.assertTrue(b['duplicate'])

    def test_duplicate_request_with_different_cart_rejected(self):
        self.create()
        with self.assertRaises(frappe.ValidationError):self.create(items=[{'product':self.product,'qty':3}])

    def test_demo_does_not_create_real_order(self):
        result=s.ingest('Facebook','demo-facebook',self.peer,self.peer,'demo-'+self.peer,'Demo',demo=True)
        doc=frappe.get_doc(s.CONVERSATION,result['conversation']);doc.customer=self.doc.customer;s.internal(doc).save(ignore_permissions=True)
        p=c.preview_order(doc.name,self.items,1)
        with self.assertRaises(frappe.ValidationError):c._create_order(doc.name,self.items,p['preview_token'],'fixture-demo-00001',1)

    def test_cannot_attach_existing_customer_order(self):
        order=frappe.get_all('HSK Order',pluck='name',limit=1)[0]
        with self.assertRaises(frappe.PermissionError):c.linked_order(self.doc,order)

    def test_other_staff_cannot_read_unassigned_conversation(self):
        frappe.set_user('tuvan@hasaki.example')
        with self.assertRaises(frappe.PermissionError):c.products(self.doc.name)

    def test_actual_pdf_generated_in_memory(self):
        result=self.create();data=c.pdf_bytes(frappe.get_doc('HSK Order',result['order']))
        self.assertTrue(data.startswith(b'%PDF-'));self.assertGreater(len(data),1000)

    def test_pdf_download_response_requires_linked_order(self):
        result=self.create();old=frappe.local.response
        try:
            frappe.local.response=frappe._dict()
            c.download_confirmation(self.doc.name,result['order'])
            self.assertEqual(frappe.local.response.type,'pdf')
            self.assertTrue(frappe.local.response.filecontent.startswith(b'%PDF-'))
        finally:frappe.local.response=old

    def test_conflicting_deal_contact_rejected(self):
        # Native CRM 1.92 conversion uses the contacts child table. Create an
        # owned mismatched Deal in this case's rollback savepoint; no master edits.
        contact=frappe.get_all('Contact',filters={'name':['!=',self.doc.customer]},pluck='name',limit=1)[0]
        lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'TEST conflict '+self.peer,'source':'Facebook'}).insert()
        from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
        name=convert_to_deal(lead.name,existing_contact=contact,if_converted='Return Existing')
        deal=frappe.get_doc('CRM Deal',name)
        self.assertIn(contact,{r.contact for r in deal.contacts})
        self.doc.deal=deal.name;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):self.preview()

    def test_stale_inbound_blocks_send_window(self):
        with patch.object(c,'now_datetime',return_value=frappe.utils.add_to_date(frappe.utils.now_datetime(),days=2)):
            with self.assertRaises(frappe.ValidationError):c.require_window(self.doc)

    def test_recent_inbound_opens_send_window(self):c.require_window(self.doc)

    def test_pdf_transport_uploads_bytes_and_sends_attachment_id(self):
        responses=[Mock(status_code=200,json=Mock(return_value={'attachment_id':'987'})),Mock(status_code=200,json=Mock(return_value={'message_id':'mid'}))]
        with patch.object(transport.requests,'post',side_effect=responses) as post:
            result=transport.send_pdf(self.cfg,'peer',b'%PDF-fixture','test.pdf','metadata')
            self.assertEqual(result,{'status':'Sent','id':'mid'})
            self.assertEqual(post.call_count,2)
            self.assertEqual(post.call_args_list[0].kwargs['files']['filedata'][1],b'%PDF-fixture')
            self.assertNotIn(self.cfg['access_token'],post.call_args_list[0].args[0])
            self.assertEqual(post.call_args_list[1].kwargs['json']['message']['attachment']['payload']['attachment_id'],'987')

    def test_upload_rejection_never_sends(self):
        with patch.object(transport.requests,'post',return_value=Mock(status_code=400)) as post:
            self.assertEqual(transport.send_pdf(self.cfg,'peer',b'%PDF','t.pdf','m')['status'],'Failed')
            self.assertEqual(post.call_count,1)

    def test_unknown_provider_result_is_pending(self):
        import requests
        with patch.object(transport.requests,'post',side_effect=requests.Timeout):
            self.assertEqual(transport.send_pdf(self.cfg,'peer',b'%PDF','t.pdf','m')['status'],'Pending')

    def test_pending_pdf_request_is_reserved_and_never_resent(self):
        result=self.create()
        with patch('hasaki_social_inbox.adapters.configured',return_value=self.cfg),patch.object(c,'pdf_bytes',return_value=b'%PDF-fixture'),patch.object(transport,'send_pdf',return_value={'status':'Pending','error':'delivery_unknown'}) as send,patch.object(frappe.db,'commit'):
            first=c.send_confirmation(self.doc.name,result['order'],'fixture-pdf-00000001')
            second=c.send_confirmation(self.doc.name,result['order'],'fixture-pdf-00000001')
            self.assertEqual(first['name'],second['name']);self.assertTrue(second['duplicate'])
            self.assertEqual(send.call_count,1);self.assertEqual(second['delivery_status'],'Pending')

    def test_unexpected_pdf_error_is_sanitized(self):
        result=self.create();old=frappe.local.response
        try:
            frappe.local.response=frappe._dict()
            with patch('hasaki_social_inbox.adapters.configured',return_value=self.cfg),patch.object(c,'pdf_bytes',side_effect=RuntimeError('SYNTHETIC_SENSITIVE_DETAIL')),patch.object(frappe.db,'rollback') as rollback:
                value=c.send_confirmation(self.doc.name,result['order'],'fixture-pdf-error-00001')
                self.assertFalse(value['ok']);self.assertNotIn('SYNTHETIC_SENSITIVE_DETAIL',str(value))
                self.assertEqual(frappe.local.response.http_status_code,500);rollback.assert_called_once()
        finally:frappe.local.response=old

    def test_realtime_is_private_invalidation_after_commit(self):
        from hasaki_social_inbox.realtime import changed
        with patch.object(frappe,'publish_realtime') as publish:
            changed(self.doc)
            self.assertTrue(publish.call_count)
            for call in publish.call_args_list:
                self.assertTrue(call.kwargs['after_commit']);self.assertNotEqual(call.kwargs['user'],'Guest')
                self.assertEqual(call.args[1],{'channel':'Facebook'})


def run():
    stream=io.StringIO();frappe.db.rollback()
    try:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CommerceTests))
        return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'errors':len(result.errors),'failed':len(result.failures),'details':stream.getvalue()}
    finally:frappe.db.rollback()
