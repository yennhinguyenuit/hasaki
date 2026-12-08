"""Opt-in responsibility acceptance on an isolated site; DB rollback/no network."""
import unittest,uuid,json
from unittest.mock import patch
import frappe
from frappe.utils import nowdate
from hasaki_social_inbox.tests.test_business_flow import BusinessFlowTests
from hasaki_social_inbox import services as s,workspace,tracking,business as x,business_policy as p,workflow as w,crm02 as b,payments as pay


class SalesSocialTests(unittest.TestCase):
    setUp=BusinessFlowTests.setUp
    tearDown=BusinessFlowTests.tearDown
    login=BusinessFlowTests.login

    def test_sales_chat_marketing_aggregate_without_crm_links_and_no_privilege_expansion(self):
        with patch.dict(frappe.conf,{'hasaki_social_sales_led':1}):
            self.login('manager')
            peer='sales-social-'+uuid.uuid4().hex
            row=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Xin chào',demo=True)
            doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
            self.assertFalse(doc.customer or doc.lead or doc.deal)
            self.login('sales')
            self.assertTrue(frappe.has_permission(s.CONVERSATION,'write',doc))
            self.assertTrue(workspace.detail(doc.name)['can_write'])
            s.send('Facebook',doc.name,'Sale tư vấn',uuid.uuid4().hex)
            with self.assertRaises(frappe.PermissionError):tracking.dashboard(nowdate(),nowdate(),'demo')
            self.assertFalse(p.can('reconcile'));self.assertFalse(p.can('fulfill'))
            self.login('marketing')
            self.assertFalse(frappe.has_permission(s.CONVERSATION,'read',doc))
            self.assertFalse(frappe.get_list(s.MESSAGE,filters={'conversation':doc.name},pluck='name'))
            for action in [lambda:workspace.detail(doc.name),lambda:s.send('Facebook',doc.name,'Denied',uuid.uuid4().hex)]:
                with self.assertRaises(frappe.PermissionError):action()
            report=tracking.dashboard(nowdate(),nowdate(),'demo')
            self.assertTrue(report['analytics_only']);self.assertGreaterEqual(report['current']['received'],1)
            self.assertGreaterEqual(report['current']['unlinked_conversations'],1)
            self.assertEqual(report['recent'],[])
            serialized=json.dumps(report,default=str)
            for secret in (doc.name,peer,'Sale tư vấn'):self.assertNotIn(secret,serialized)
            for key in ('revenue','order_value','cash_received'):self.assertNotIn(key,report['current'])
            before=report['current']['received']
            self.login('manager');again=s.ingest('Facebook','demo-facebook',peer,peer,frappe.db.get_value(s.MESSAGE,row['message'],'external_message_id'),'Xin chào',demo=True)
            self.login('marketing');self.assertEqual(tracking.dashboard(nowdate(),nowdate(),'demo')['current']['received'],before)

    def test_sales_handles_intake_qualification_quote_and_order_without_marketing_chat(self):
        with patch.dict(frappe.conf,{'hasaki_social_sales_led':1}):
            self.login('manager');peer='sales-KH01-'+uuid.uuid4().hex
            row=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Tôi cần tư vấn sản phẩm.',demo=True)
            x._process_inbound_intake(row['message']);doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
            self.assertEqual(p.persona(doc.assigned_to),'sales')
            self.login('sales');accepted=x.accept_intake(doc.name,uuid.uuid4().hex)
            self.assertTrue(accepted['acknowledged']);self.assertFalse(accepted['queued'])
            s.send('Facebook',doc.name,'Sale tiếp nhận và tư vấn.',uuid.uuid4().hex)
            x.qualify(doc.name,uuid.uuid4().hex,1,1)
            preview=w.preview_quote(doc.name,self.items,1)
            quote=w._save_quote(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex,1)
            sale=x.confirm_sale(doc.name,quote['quote'],uuid.uuid4().hex,1,1)
            self.assertTrue(sale['order']);self.assertEqual(frappe.db.count('HSK Payment',{'order':sale['order']}),1)
            self.login('warehouse');x.fulfill(sale['order'],'confirm',uuid.uuid4().hex);x.fulfill(sale['order'],'ship',uuid.uuid4().hex)
            doc.reload();self.assertEqual(p.persona(doc.assigned_to),'sales')
            self.login('manager');order=frappe.get_doc('HSK Order',sale['order'])
            pay.confirm_payment(doc.name,order.name,sale['payment'],str(order.grand_total),'COD','TEST-'+uuid.uuid4().hex,str(frappe.utils.now_datetime()),uuid.uuid4().hex,'Đối soát kiểm thử',1)
            self.login('warehouse');x.fulfill(order.name,'delivery',uuid.uuid4().hex,status='Delivered',note='Giao hàng giả lập',confirmed_result=1)
            doc.reload();self.assertEqual(p.persona(doc.assigned_to),'sales')
            state=b.case(doc.lead);self.assertEqual(p.persona(state['care_owner']),'sales')
            self.login('sales');b.complete_task(doc.name,state['aftercare_task'],'Khách hài lòng sau mua.')
