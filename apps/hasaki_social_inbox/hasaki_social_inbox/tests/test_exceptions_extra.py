import uuid
from unittest.mock import patch
import frappe
from frappe.utils import get_datetime,add_to_date
from hasaki_social_inbox.tests.test_messenger_sales_flow import MessengerSalesFlowTests as Base
from hasaki_social_inbox import crm02 as b,services as s,sales_checkout as x,workflow as w,commerce_notifications as notices,social_flow as flow,aftercare,quotations as q,workspace


class RemainingExceptionTests(Base):
    def test_closed_history_readable_manual_send_denied_and_signed_outbox_allowed(self):
        doc,result,_,_,_=self.checkout();order=frappe.get_doc('HSK Order',result['order'])
        self.login('warehouse');flow.fulfill(order.name,'confirm',uuid.uuid4().hex);flow.fulfill(order.name,'ship',uuid.uuid4().hex)
        flow.fulfill(order.name,'delivery',uuid.uuid4().hex,note='TEST giao thu đủ',confirmed_result=1,cod_collected=1,collected_amount=order.grand_total)
        task=b.read_record('Task','aftercare:'+order.name);frappe.set_user(task['assigned_to']);aftercare.complete(task['task'],'TEST chăm sóc hoàn thành')
        self.login('sales');self.assertTrue(w.summary(doc.name))
        self.assertEqual(workspace.detail(doc.name)['workflow']['deal']['status'],'Won')
        with self.assertRaises(frappe.ValidationError):s.send('Facebook',doc.name,'Không được gửi tư vấn vào hội thoại đóng',uuid.uuid4().hex)
        # Existing signed transactional notice only; no new customer message.
        result=notices.deliver(order.name+':completed:messenger_text');self.assertEqual(result['status'],'Sent')
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Closed')

    def test_customer_declines_skin_storage(self):
        doc,_=self.customer();before=frappe.db.count('HSK Skin Profile')
        result=b.save_skin_profile(doc.name,0,allergies='TEST không được lưu thông tin này')
        self.assertFalse(result['stored']);self.assertEqual(frappe.db.count('HSK Skin Profile'),before)
        self.assertFalse(frappe.db.exists('HSK Order',{'lead':doc.lead}))

    def test_no_reply_followup_then_nurture_without_sales_records(self):
        doc,_=self.customer();notices.deliver('intake:'+doc.lead)
        s.send('Facebook',doc.name,'TEST tư vấn lần đầu',uuid.uuid4().hex)
        deadline=get_datetime(b.case(doc.lead)['wait_until'])
        with patch.object(b,'now_datetime',return_value=deadline):b.tick()
        state=b.case(doc.lead);self.assertEqual(state['phase'],'Follow-up Due');self.assertTrue(state['followup_task'])
        at=add_to_date(get_datetime(state['task_due']),seconds=1)
        with patch.object(b,'now_datetime',return_value=at),patch.object(s,'now_datetime',return_value=at):
            s.send('Facebook',doc.name,'TEST liên hệ lại khách chưa phản hồi',uuid.uuid4().hex)
        deadline=get_datetime(b.case(doc.lead)['wait_until'])
        with patch.object(b,'now_datetime',return_value=deadline):b.tick()
        self.assertEqual(b.case(doc.lead)['phase'],'Nurture')
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Pending')
        self.assertFalse(frappe.db.exists('HSK Order',{'lead':doc.lead}));self.assertFalse(frappe.db.exists('CRM Deal',{'lead':doc.lead}))

    def test_rejected_quote_lost_deal_has_no_order_payment_or_aftercare(self):
        doc,_=self.customer();x.qualify(doc.name,1);doc.reload();deal=frappe.get_doc('CRM Deal',doc.deal)
        q.save(doc.name,self.items,q.preview(doc.name,self.items)['preview_token'],uuid.uuid4().hex)
        reason=frappe.get_all('CRM Lost Reason',pluck='name',limit=1)[0]
        w.set_stage(doc.name,'deal','Lost',str(deal.modified),lost_reason=reason,lost_notes='TEST khách từ chối báo giá')
        self.assertEqual(frappe.db.get_value('CRM Deal',deal.name,'status'),'Lost')
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Closed')
        self.assertFalse(frappe.db.exists('HSK Order',{'deal':deal.name}));self.assertFalse(b.case(doc.lead).get('aftercare_task'))
