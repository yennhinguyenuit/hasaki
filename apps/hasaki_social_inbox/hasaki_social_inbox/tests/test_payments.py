import io,json,unittest,uuid
from contextlib import nullcontext
from decimal import Decimal
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime,add_to_date
from hasaki_social_inbox import services as s,commerce as c,payments as p,workspace as ws
from hasaki_social_inbox.tests.test_workflow import WorkflowTests


class PaymentTests(unittest.TestCase):
    def setUp(self):
        WorkflowTests.setUp(self)
        contact=frappe.get_doc({'doctype':'Contact','first_name':'TEST - DEMO Payment '+self.peer}).insert()
        self.doc.customer=contact.name;s.internal(self.doc).save(ignore_permissions=True)
        preview=c.preview_order(self.doc.name,self.items,1)
        value=c._create_order(self.doc.name,self.items,preview['preview_token'],'payment-fixture-order-001',1)
        self.order=frappe.get_doc('HSK Order',value['order']);value=c._create_pending_payment(self.doc.name,self.order.name,1)
        self.payment=value['payment'];self.tx='TEST-'+uuid.uuid4().hex;self.rid=uuid.uuid4().hex
        self.transaction=patch.object(s,'inbound_transaction',return_value=nullcontext());self.transaction.start()
    def tearDown(self):
        self.transaction.stop();WorkflowTests.tearDown(self)
    def request(self,method='COD',rid=None):return p.create_request(self.doc.name,self.order.name,method,rid or self.rid)
    def confirm(self,**kwargs):
        args=dict(conversation=self.doc.name,order=self.order.name,payment=self.payment,amount=str(self.order.grand_total),method='COD',transaction_id=self.tx,paid_at=str(now_datetime()),request_id=self.rid,verified=1)
        args.update(kwargs);return p.confirm_payment(**args)
    def test_cod_pending_no_collection(self):
        self.request();self.assertEqual(frappe.db.get_value('HSK Payment',self.payment,'status'),'Pending');self.assertIsNone(frappe.db.get_value('HSK Payment',self.payment,'paid_at'));self.assertEqual(frappe.db.get_value('HSK Payment',self.payment,'payment_method'),'COD')
    def test_request_repeat_one_payment(self):
        a=self.request();b=self.request();self.assertTrue(b['duplicate']);self.assertEqual(a['payment'],b['payment']);self.assertEqual(frappe.db.count('HSK Payment',{'order':self.order.name}),1)
    def test_request_reused_method_rejected(self):
        self.request()
        with self.assertRaises(frappe.ValidationError):self.request('Bank Transfer')
    def test_multiple_requests_keep_one_payment(self):
        self.request();self.request('Bank Transfer',uuid.uuid4().hex);self.assertEqual(frappe.db.count('HSK Payment',{'order':self.order.name}),1)
    def test_qr_is_real_png_non_bank_payload(self):
        value=self.request('Bank Transfer');data=p.qr_bytes(value);self.assertTrue(data.startswith(b'\x89PNG'))
        import pyqrcode
        with patch.object(pyqrcode,'create',wraps=pyqrcode.create) as create:p.qr_bytes(value)
        payload=create.call_args.args[0];self.assertIn('NO_REAL_PAYMENT',payload);self.assertFalse(payload.startswith('000201'))
    def test_download_qr_binary(self):
        self.request('Bank Transfer');p.download_qr(self.doc.name,self.order.name,self.rid);self.assertEqual(frappe.local.response.content_type,'image/png')
    def test_cod_has_no_qr(self):
        self.request()
        with self.assertRaises(frappe.ValidationError):p.download_qr(self.doc.name,self.order.name,self.rid)
    def test_finance_only_confirmation(self):
        with patch('hasaki_social_inbox.crm02.finance',return_value=False):
            with self.assertRaises(frappe.PermissionError):self.confirm()
    def test_attestation_required(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(verified=0)
    def test_full_confirmation_uses_existing_controller(self):
        result=self.confirm();self.assertEqual(frappe.db.get_value('HSK Payment',result['receipt'],'status'),'Paid');self.order.reload();self.assertEqual(self.order.payment_status,'Paid');self.assertEqual(self.order.status,'Pending');self.assertEqual(result['confirmed_by'],'Administrator')
    def test_duplicate_confirmation_is_idempotent(self):
        at=str(now_datetime());a=self.confirm(paid_at=at);b=self.confirm(paid_at=at);self.assertTrue(b['duplicate']);self.assertEqual(a['receipt'],b['receipt']);self.assertEqual(frappe.db.count('HSK Payment',{'order':self.order.name}),1)
    def test_confirmation_id_reuse_rejected(self):
        at=str(now_datetime());self.confirm(paid_at=at)
        with self.assertRaises(frappe.ValidationError):self.confirm(paid_at=at,transaction_id='TEST-different-tx')
    def test_duplicate_transaction_rejected(self):
        other=frappe.get_doc({'doctype':'HSK Payment','order':self.order.name,'amount':0,'payment_method':'COD','status':'Pending','transaction_id':self.tx}).insert()
        with self.assertRaises(frappe.ValidationError):self.confirm()
    def test_overpayment_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(amount=str(Decimal(str(self.order.grand_total))+1))
    def test_zero_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(amount=0)
    def test_nan_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(amount='NaN')
    def test_future_date_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(paid_at=str(add_to_date(now_datetime(),days=1)))
    def test_before_order_date_rejected(self):
        with self.assertRaises(frappe.ValidationError):self.confirm(paid_at='2000-01-01 12:00:00')
    def test_partial_payment_keeps_remaining_pending(self):
        value=Decimal(str(self.order.grand_total))/2;result=self.confirm(amount=str(value));self.order.reload();self.assertEqual(self.order.payment_status,'Pending');self.assertEqual(frappe.db.get_value('HSK Payment',self.payment,'amount'),float(value));self.assertNotEqual(result['receipt'],self.payment);self.assertEqual(p.summary(self.doc.name,self.order.name)['remaining'],str(value))
    def test_two_partials_complete_without_duplicate_amounts(self):
        total=Decimal(str(self.order.grand_total));self.confirm(amount=str(total/2));self.confirm(amount=str(total/2),transaction_id='TEST-'+uuid.uuid4().hex,request_id=uuid.uuid4().hex);self.order.reload();self.assertEqual(self.order.payment_status,'Paid');self.assertEqual(sum(Decimal(str(x.amount)) for x in p.payment_rows(self.order.name)),total)
    def test_changed_pending_rejected(self):
        row=frappe.get_doc('HSK Payment',self.payment);row.amount=1;row.save()
        with self.assertRaises(frappe.ValidationError):self.confirm()
    def test_cancelled_order_rejected(self):
        self.order.reload();self.order.status='Cancelled';self.order.save()
        with self.assertRaises(frappe.ValidationError):self.request()
    def test_other_conversation_order_rejected(self):
        self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.PermissionError):self.request()
    def test_live_qr_never_enabled_by_settings(self):
        with self.assertRaises(frappe.ValidationError):p.save_bank_settings(mode='Live')
    def test_settings_non_manager_denied(self):
        with patch.object(p,'manager',return_value=False):
            with self.assertRaises(frappe.PermissionError):p.bank_settings()
    def test_unsigned_record_rejected(self):
        self.request();row=frappe.get_doc('Comment',p.ledger_name('Request',self.rid));row.content=row.content.replace('COD','Bank Transfer');row.save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):p.read_record('Request',self.rid,self.order.name)
    def test_receipt_pdf_content_and_no_vat(self):
        self.confirm()
        with patch('frappe.utils.pdf.get_pdf',return_value=b'%PDF-TEST') as pdf:p.receipt(self.doc.name,self.order.name,self.rid)
        html=pdf.call_args.args[0];self.assertIn('TEST – DEMO',html);self.assertIn('không phải hóa đơn VAT',html);self.assertIn(self.tx,html)
    def test_real_receipt_pdf_generation(self):
        self.confirm();data=p.receipt(self.doc.name,self.order.name,self.rid);self.assertTrue(data.startswith(b'%PDF-'))
    def test_receipt_not_before_payment(self):
        with self.assertRaises(frappe.ValidationError):p.receipt(self.doc.name,self.order.name,self.rid)
    def test_image_proof_does_not_mark_paid(self):
        message=frappe.get_doc(s.MESSAGE,frappe.get_all(s.MESSAGE,filters={'conversation':self.doc.name},pluck='name')[0]);message.attachments_json=json.dumps([{'type':'image','url':'https://scontent.xx.fbcdn.net/synthetic.jpg'}]);s.internal(message).save(ignore_permissions=True)
        a=p.link_proof(self.doc.name,self.order.name,self.payment,message.name);b=p.link_proof(self.doc.name,self.order.name,self.payment,message.name);self.assertTrue(b['duplicate']);self.assertEqual(a['status'],'Pending');self.assertEqual(frappe.db.get_value('HSK Payment',self.payment,'status'),'Pending');self.assertEqual(len(p.summary(self.doc.name,self.order.name)['proofs']),1)
    def test_text_cannot_be_proof(self):
        message=frappe.get_all(s.MESSAGE,filters={'conversation':self.doc.name},pluck='name')[0]
        with self.assertRaises(frappe.ValidationError):p.link_proof(self.doc.name,self.order.name,self.payment,message)
    def test_confirmations_summary_has_receipt_id(self):
        self.confirm();rows=p.summary(self.doc.name,self.order.name)['confirmations'];self.assertEqual(rows[0]['request_id'],self.rid)
    def test_order_projection_paid_and_outstanding(self):
        self.confirm(amount=str(Decimal(str(self.order.grand_total))/2));self.order.reload();value=ws.order_projection(self.doc,self.order);self.assertEqual(Decimal(value['paid_total']),Decimal(value['outstanding_total']))


def run():
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PaymentTests))
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors),'failed':len(result.failures),'errors':len(result.errors),'details':stream.getvalue()}
