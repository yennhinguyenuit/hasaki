"""Focused CRM02 fixes: independent QA only, rollback and external I/O forbidden."""
import uuid
from decimal import Decimal
from unittest.mock import patch
import frappe
from hasaki_social_inbox.tests.test_messenger_sales_flow import MessengerSalesFlowTests as Base
from hasaki_social_inbox import sales_checkout as x,quotations as q,crm02 as b,social_flow as f,services as s,aftercare,conversation_state as state,payment_events as events,documents


class FinalVerificationTests(Base):
    def quoted(self,fee=20000,discount=0):
        doc,_=self.customer();self.items=[{'product':'HSK-131652','qty':1}]
        args=dict(conversation=doc.name,items=self.items,shipping_total=fee,discount_percent=discount)
        quote=q.save(**args,preview_token=q.preview(**args)['preview_token'],request_id=uuid.uuid4().hex)
        values=x.prepare(doc.name)['customer'];values.update(customer_name='TEST QA Final',phone='0900000099',address_line1='12 Đường Kiểm Thử',city='Thành phố Mẫu')
        checkout=dict(conversation=doc.name,items=self.items,quote=quote['quote'],values=values,shipping_total=fee,is_test=1)
        return doc,quote,checkout

    def test_quote_cannot_be_omitted_or_shipping_changed(self):
        doc,quote,args=self.quoted();self.assertEqual(x.prepare(doc.name)['quote'],quote['quote'])
        before={dt:frappe.db.count(dt) for dt in ('Contact','CRM Deal','HSK Order','HSK Payment')}
        for changed in [dict(args,quote=''),dict(args,shipping_total=0),dict(args,items=[{'product':'HSK-131652','qty':2}])]:
            with self.assertRaises(frappe.ValidationError):x.preview(**changed)
        self.assertEqual(before,{dt:frappe.db.count(dt) for dt in before})
        result=x.confirm(**args,preview_token=x.preview(**args)['preview_token'],request_id=uuid.uuid4().hex,customer_confirmed=1)
        order=frappe.get_doc('HSK Order',result['order']);self.assertEqual(order.grand_total,193000);self.assertEqual(order.shipping_total,20000)
        self.assertEqual(frappe.db.get_value('HSK Payment',result['payment'],'amount'),193000)
        self.assertEqual(frappe.db.get_value('CRM Deal',result['deal'],'expected_deal_value'),193000)
        self.assertEqual(result['quote_revision'],1)
        self.assertEqual(Decimal(documents.order_value(order,'created')['grand_total']),Decimal(193000))

    def test_quote_revision_discounts_and_all_totals(self):
        doc,quote,args=self.quoted(discount=10)
        original=q.read(doc,quote['quote'])
        revised=q.save(doc.name,self.items,q.preview(doc.name,self.items,shipping_total=15000,discount_percent=5)['preview_token'],uuid.uuid4().hex,shipping_total=15000,discount_percent=5)
        self.assertEqual(q.read(doc,quote['quote']),original)
        self.assertEqual(revised['revision'],2)
        args.update(quote=revised['quote'],shipping_total=15000)
        result=x.confirm(**args,preview_token=x.preview(**args)['preview_token'],request_id=uuid.uuid4().hex,customer_confirmed=1)
        order=frappe.get_doc('HSK Order',result['order']);self.assertEqual(order.grand_total,179350);self.assertEqual(order.discount_total,8650)
        self.assertEqual(frappe.db.get_value('HSK Payment',result['payment'],'amount'),order.grand_total)

    def test_aftercare_history_closed_and_return_customer_identity(self):
        doc,result,_,_,_=self.checkout();order=frappe.get_doc('HSK Order',result['order'])
        self.login('warehouse');f.fulfill(order.name,'confirm',uuid.uuid4().hex);f.fulfill(order.name,'ship',uuid.uuid4().hex)
        f.fulfill(order.name,'delivery',uuid.uuid4().hex,note='TEST giao và thu đủ',confirmed_result=1,cod_collected=1,collected_amount=order.grand_total)
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Resolved')
        task=b.read_record('Task','aftercare:'+order.name);frappe.set_user(task['assigned_to'])
        aftercare.complete(task['task'],'TEST hài lòng và đã hướng dẫn sử dụng')
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Closed')
        detail=aftercare.detail(task['task']);self.assertEqual(detail['outcome'],'TEST hài lòng và đã hướng dẫn sử dụng');self.assertTrue(detail['completed_at'])
        self.assertEqual(detail['title'],'Chăm sóc sau mua – '+order.name);self.assertFalse(detail['can_complete'])
        self.assertIn(str(task['task']),[t['name'] for t in aftercare.listing(1)])
        self.assertFalse(set(detail).intersection({'conversation','lead','customer','phone','email','grand_total','payments'}))
        self.login('marketing')
        with self.assertRaises(frappe.PermissionError):aftercare.detail(task['task'])
        self.login('manager');doc.reload();old=(doc.lead,doc.customer);before=frappe.db.count(s.CONVERSATION)
        from hasaki_social_inbox import tracking
        from frappe.utils import today
        before_tracking=tracking.dashboard(today(),today(),scope='demo')
        self.login('marketing');before_marketing=tracking.dashboard(today(),today(),scope='demo');self.login('manager')
        s.ingest('Facebook',doc.provider_account_id,doc.external_user_id,doc.external_conversation_id,uuid.uuid4().hex,'TEST muốn mua tiếp',demo=True)
        doc.reload();self.assertEqual(doc.customer,old[1]);self.assertNotEqual(doc.lead,old[0]);self.assertFalse(doc.deal)
        self.assertEqual(frappe.db.count(s.CONVERSATION),before);self.assertEqual(doc.status,'Open')
        self.assertEqual(frappe.db.get_value('HSK Order',order.name,'status'),'Completed')
        after_tracking=tracking.dashboard(today(),today(),scope='demo')
        self.assertEqual(before_tracking['funnel'],after_tracking['funnel'])
        self.assertEqual(before_tracking['current']['orders'],after_tracking['current']['orders'])
        self.assertEqual(sum(after_tracking['statuses'].values()),after_tracking['current']['conversations'])
        self.login('marketing');after_marketing=tracking.dashboard(today(),today(),scope='demo')
        self.assertEqual(before_marketing['funnel'],after_marketing['funnel'])
        self.assertNotIn('revenue',after_marketing['current'])

    def test_partial_invalid_replay_payment_has_no_completion_artifacts(self):
        doc,result,_,_,_=self.checkout('Bank Transfer');order=result['order'];frappe.set_user('Administrator')
        for scenario in ('wrong_order','wrong_currency','failed'):
            r=events.simulate(order,scenario);self.assertEqual(r['status'],'Rejected')
        events.simulate(order,'partial');self.assertFalse(b.read_record('WarehouseRelease',order));self.assertFalse(b.read_record('Task','aftercare:'+order))
        row=frappe.get_doc('HSK Order',order)
        for event in ('paid','completed'):
            with self.assertRaises(frappe.ValidationError):documents.order_value(row,event)
        before=frappe.db.count('HSK Payment');self.assertTrue(events.simulate(order,'replay')['duplicate']);self.assertEqual(frappe.db.count('HSK Payment'),before)
        events.simulate(order,'full');self.assertEqual(frappe.db.get_value('HSK Order',order,'payment_status'),'Paid');self.assertNotEqual(frappe.db.get_value('CRM Deal',doc.reload().deal,'status'),'Won')

    def test_waiting_and_reply_state(self):
        doc,peer=self.customer();self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Open')
        from hasaki_social_inbox import commerce_notifications
        # Complete the native DEMO acknowledgement; SLA intentionally does not
        # start before a successful acknowledgement.
        commerce_notifications.deliver('intake:'+doc.lead)
        s.send('Facebook',doc.name,'TEST tư vấn sản phẩm',uuid.uuid4().hex)
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Pending')
        self.login('manager');s.ingest('Facebook',doc.provider_account_id,peer,peer,uuid.uuid4().hex,'TEST khách trả lời',demo=True)
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'status'),'Open')

    def test_missing_shipping_is_rejected_without_contact_or_order(self):
        doc,_=self.customer();values=x.prepare(doc.name)['customer']
        before={dt:frappe.db.count(dt) for dt in ('Contact','CRM Deal','HSK Order','HSK Payment')}
        with self.assertRaises(frappe.ValidationError):x.preview(doc.name,self.items,values)
        self.assertEqual(before,{dt:frappe.db.count(dt) for dt in before})

    def test_native_dashboard_transport_kwargs_filtered(self):
        from hasaki_social_inbox import business_dashboard as dashboard
        frappe.set_user('Administrator')
        result=dashboard.get_dashboard(cmd='crm.api.dashboard.get_dashboard')
        self.assertTrue(result)
