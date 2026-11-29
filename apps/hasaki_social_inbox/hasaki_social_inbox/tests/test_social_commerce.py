import io,json,unittest,uuid
from decimal import Decimal
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime,add_to_date
from hasaki_social_inbox import payments as p,fulfilment as f,tracking as t,page_engagement as pe,services as s
from hasaki_social_inbox.tests.test_payments import PaymentTests


class CommerceExtensionTests(unittest.TestCase):
    setUp=PaymentTests.setUp
    tearDown=PaymentTests.tearDown
    request=PaymentTests.request
    confirm=PaymentTests.confirm
    def test_shipping_stores_snapshot_and_preserves_master_customer(self):
        before=frappe.get_doc('Contact',self.doc.customer).as_dict()
        value=f.save(self.doc.name,self.order.name,'TEST - DEMO synthetic address','TEST delivery','no shipment')
        self.assertEqual(f.snapshot(self.order.name)['shipping_address'],'TEST - DEMO synthetic address');self.assertEqual(before,frappe.get_doc('Contact',self.doc.customer).as_dict());self.assertTrue(value['version'])
    def test_signed_shipping_cannot_be_copied_to_another_order(self):
        value=f.save(self.doc.name,self.order.name,'TEST address','TEST delivery');row=frappe.get_doc('Comment',p.ledger_name('Shipping',value['version']))
        with patch.object(frappe,'get_all',return_value=[frappe._dict(name=row.name,content=row.content)]):self.assertEqual(p.records('Shipping','different-order'),[])
    def test_signed_record_kind_cannot_be_reclassified(self):
        value=f.save(self.doc.name,self.order.name,'TEST address','TEST delivery');row=frappe.get_doc('Comment',p.ledger_name('Shipping',value['version']))
        with patch.object(frappe,'get_all',return_value=[frappe._dict(name=row.name,content=row.content)]):self.assertEqual(p.records('Proof',self.order.name),[])
    def test_shipping_stale_revision_rejected(self):
        f.save(self.doc.name,self.order.name,'TEST address','TEST delivery')
        with self.assertRaises(frappe.ValidationError):f.save(self.doc.name,self.order.name,'Changed address','TEST delivery')
    def test_shipping_update_retains_history(self):
        a=f.save(self.doc.name,self.order.name,'TEST address','TEST delivery');f.save(self.doc.name,self.order.name,'TEST updated address','TEST delivery',version=a['version']);self.assertEqual(len(p.records('Shipping',self.order.name)),2)
    def test_shipping_empty_rejected(self):
        with self.assertRaises(frappe.ValidationError):f.save(self.doc.name,self.order.name,'','TEST delivery')
    def test_shipping_after_dispatch_rejected(self):
        self.order.reload();self.order.status='Processing';self.order.save();self.order.status='Shipping';self.order.save()
        with self.assertRaises(frappe.ValidationError):f.save(self.doc.name,self.order.name,'TEST address','TEST delivery')
    def test_empty_paid_date_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(paid_at='')
    def test_real_bank_order_not_marked_paid_in_demo_collection_mode(self):
        from hasaki_social_inbox import commerce as c
        with patch.object(c,'test_order',return_value=False):
            with self.assertRaises(frappe.ValidationError):self.confirm(method='Bank Transfer')
    def test_cod_reconciliation_is_supported_without_a_bank_gateway(self):
        from hasaki_social_inbox import commerce as c
        with patch.object(c,'test_order',return_value=False):result=self.confirm(transaction_id='COD-synthetic-reference')
        self.assertFalse(result['is_test']);self.assertEqual(frappe.db.get_value('HSK Payment',result['receipt'],'status'),'Paid')
    def test_non_test_bank_qr_requires_separate_activation(self):
        from hasaki_social_inbox import commerce as c
        with patch.object(c,'test_order',return_value=False):
            with self.assertRaises(frappe.ValidationError):self.request('Bank Transfer')
    def test_confirmed_test_requires_test_transaction_prefix(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(transaction_id='bank-real-reference')
    def test_request_full_paid_rejected(self):
        self.confirm()
        with self.assertRaises(frappe.ValidationError):self.request()
    def test_refund_state_disables_unsupported_collection(self):
        row=frappe.get_doc('HSK Payment',self.payment);row.status='Refunded';row.save()
        with self.assertRaises(frappe.ValidationError):self.request()
    def test_dashboard_remaining_and_payment_counts_match_controller(self):
        self.confirm(amount=str(Decimal(str(self.order.grand_total))/2))
        today=str(now_datetime().date());value=t.dashboard(today,today,scope='test');self.assertGreaterEqual(value['current']['unpaid_orders'],1);self.assertGreaterEqual(Decimal(value['current']['outstanding']),Decimal(str(self.order.grand_total))/2)
    def test_funnel_uses_creation_cohort_not_all_active_conversations(self):
        from hasaki_social_inbox import workspace as ws
        rows=ws.visible_conversations('Live');before=len([d for d in rows if d.name==self.doc.name]);self.assertEqual(before,1)
        for row in rows:
            if row.name==self.doc.name:row.creation=add_to_date(now_datetime(),days=-20)
        with patch.object(ws,'visible_conversations',return_value=rows):
            today=str(now_datetime().date());value=t.dashboard(today,today,scope='test');self.assertGreaterEqual(value['current']['conversations'],1);self.assertLess(value['funnel']['conversations'],value['current']['conversations'])
    def test_funnel_five_stages_are_nested(self):
        today=str(now_datetime().date());value=t.dashboard(today,today,scope='test')['funnel'];steps=[value[k] for k in ('conversations','leads','deals','orders','paid')];self.assertEqual(steps,sorted(steps,reverse=True))
    def test_page_missing_permission_skips_graph(self):
        with patch.object(pe,'private_config',return_value={'app_id':uuid.uuid4().hex,'account_id':'synthetic','last_capability_check':{}}),patch.object(pe,'sending_error',return_value=None),patch.object(pe,'read_graph') as graph:
            self.assertFalse(pe.refresh()['available']);graph.assert_not_called()
    def test_page_failure_cached_no_repeated_graph(self):
        cfg={'app_id':uuid.uuid4().hex,'account_id':'synthetic','access_token':'SYNTHETIC','last_capability_check':{'granted_scopes':['pages_read_engagement']}}
        with patch.object(pe,'private_config',return_value=cfg),patch.object(pe,'sending_error',return_value=None),patch.object(pe,'read_graph',return_value=({},{'ok':False,'error_code':10})) as graph:
            self.assertFalse(pe.refresh()['available']);pe.refresh();self.assertEqual(graph.call_count,1)
    def test_page_totals_not_fabricated_for_missing_fields(self):
        cfg={'app_id':uuid.uuid4().hex,'account_id':'synthetic','access_token':'SYNTHETIC','last_capability_check':{'granted_scopes':['pages_read_engagement']}}
        response={'data':[{'id':'123_456','comments':{'summary':{'total_count':2}}}]}
        with patch.object(pe,'private_config',return_value=cfg),patch.object(pe,'sending_error',return_value=None),patch.object(pe,'read_graph',return_value=(response,{'ok':True})):
            result=pe.refresh();self.assertEqual(result['posts'],[]);self.assertIsNone(result['reach'])


def run():
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CommerceExtensionTests))
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors),'failed':len(result.failures),'errors':len(result.errors),'details':stream.getvalue()}
