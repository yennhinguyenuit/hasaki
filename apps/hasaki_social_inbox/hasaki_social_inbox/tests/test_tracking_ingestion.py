"""Rollback-only tests: no provider send, no master creation, no config changes."""
import unittest,time,uuid
from unittest.mock import patch
import frappe
from frappe.utils import now_datetime,get_datetime
from hasaki_social_inbox import services as s,messenger_events as m,tracking as t,workspace as ws,data_scope
from hasaki_social_inbox.tests.test_messenger_events import MessengerEventTests

class TrackingIngestionTests(unittest.TestCase):
    event=MessengerEventTests.event
    def setUp(self):
        MessengerEventTests.setUp(self)
        self.schedule=patch('hasaki_social_inbox.profiles.schedule',return_value=False);self.schedule.start()
    def tearDown(self):
        self.schedule.stop();MessengerEventTests.tearDown(self)
    def receive(self,mid='message',text='Synthetic tracking message',**kwargs):
        m.record_event(self.account,self.event('message',dict(mid=mid,text=text,**kwargs)))
        return m.conversation(self.account,self.peer)
    def dashboard(self,docs=None,**kwargs):
        docs=docs if docs is not None else [m.conversation(self.account,self.peer)]
        today=str(now_datetime().date())
        docs=[frappe._dict(d.as_dict()) if hasattr(d,'as_dict') else d for d in docs]
        with patch.object(ws,'visible_conversations',return_value=docs):
            return t.dashboard(today,today,**kwargs)
    def test_valid_inbound_without_any_crm_link_is_saved_and_counted(self):
        masters={dt:frappe.db.count(dt) for dt in ('Contact','CRM Lead','CRM Deal','HSK Order')}
        doc=self.receive();value=self.dashboard()
        self.assertFalse(doc.customer or doc.lead or doc.deal)
        self.assertEqual(value['current']['conversations'],1);self.assertEqual(value['current']['received'],1)
        self.assertEqual(value['current']['unlinked_conversations'],1);self.assertEqual(value['customer_stages']['new'],1)
        self.assertEqual(masters,{dt:frappe.db.count(dt) for dt in masters})
    def test_attachment_only_without_crm_links_is_saved(self):
        doc=self.receive(text='',attachments=[{'type':'image','payload':{'url':'https://scontent.synthetic.fbcdn.net/a.jpg'}}])
        self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':doc.name}),1)
        value=self.dashboard();self.assertEqual(value['current']['received'],1);self.assertEqual(value['interaction_types']['image'],1)
    def test_mid_replay_and_changed_delivery_time_do_not_double_count(self):
        self.receive();m.record_event(self.account,self.event('message',{'mid':'message','text':'Synthetic tracking message'},100))
        value=self.dashboard();self.assertEqual(value['current']['received'],1);self.assertEqual(value['current']['interactions'],1)
        self.assertEqual(value['current']['conversations'],1)
    def test_two_messages_same_page_psid_make_one_thread(self):
        doc=self.receive();self.receive('second');self.assertEqual(frappe.db.count(s.CONVERSATION,{'provider_account_id':self.account}),1)
        value=self.dashboard();self.assertEqual(value['current']['received'],2);self.assertEqual(value['current']['new_inbound_conversations'],1)
    def test_page_is_part_of_conversation_identity(self):
        first=self.receive();other=self.account+'-other';event=self.event('message',{'mid':'message','text':'Other page'})
        event['recipient']['id']=other;m.record_event(other,event)
        self.assertNotEqual(first.name,m.conversation(other,self.peer).name)
    def test_psid_is_part_of_conversation_identity(self):
        first=self.receive();self.peer+='-other';second=self.receive('second')
        self.assertNotEqual(first.name,second.name);self.assertEqual(self.dashboard([first,second])['current']['conversations'],2)
    def test_echo_is_outbound_and_only_counted_once(self):
        self.receive();event=self.event('message',{'mid':'echo','text':'Reply','is_echo':True},200,page=True)
        m.record_event(self.account,event);m.record_event(self.account,event)
        value=self.dashboard();self.assertEqual(value['current']['received'],1);self.assertEqual(value['current']['sent'],1)
        self.assertEqual(value['current']['interactions'],2);self.assertEqual(value['current']['response_rate'],100)
        self.assertEqual(value['customer_stages']['consulting'],1)
    def test_receipt_does_not_create_message_or_thread(self):
        m.record_event(self.account,self.event('read',{'watermark':self.ts}))
        self.assertFalse(m.conversation(self.account,self.peer));self.assertEqual(frappe.db.count(s.MESSAGE,{'provider_message_id':'nonexistent'}),0)
    def test_unlinked_real_inbound_not_classified_test_from_message(self):
        doc=self.receive(text='TEST ADMIN ROLE synthetic')
        self.assertFalse(t.is_test_conversation(doc));self.assertEqual(self.dashboard()['current']['received'],1)
        self.assertEqual(self.dashboard(scope='test')['current']['received'],0)
    def test_test_scope_does_not_depend_on_contact_read_permission(self):
        doc=frappe._dict(customer='synthetic-test-contact',lead=None)
        with patch.object(t.c,'test_customer',return_value=True):self.assertTrue(t.is_test_conversation(doc))
    def test_lead_only_explicit_test_identity_stays_out_of_business(self):
        doc=frappe._dict(customer=None,lead='synthetic-test-lead')
        with patch.object(frappe.db,'get_value',return_value='TEST - DEMO Tracking'):self.assertTrue(t.is_test_conversation(doc))
    def test_live_and_demo_queries_are_separate_without_crm_links(self):
        live=self.receive()
        with patch.dict(frappe.conf,{'hasaki_social_demo_enabled':1}):
            demo=s.ingest('Facebook','demo-facebook',self.peer,self.peer,'demo','Synthetic demo',demo=True)
            self.assertIn(live.name,{d.name for d in ws.visible_conversations('Live')})
            self.assertNotIn(demo['conversation'],{d.name for d in ws.visible_conversations('Live')})
            self.assertIn(demo['conversation'],{d.name for d in ws.visible_conversations('Demo')})
            self.assertNotIn(live.name,{d.name for d in ws.visible_conversations('Demo')})
    def test_status_filter_does_not_require_crm_link(self):
        self.receive();self.assertEqual(self.dashboard(status='New')['current']['received'],1)
        self.assertEqual(self.dashboard(status='Open')['current']['received'],0)
    def test_unlinked_thread_visible_to_assigned_staff(self):
        doc=self.receive();s.internal(doc).db_set('assigned_to','tuvan@hasaki.example');frappe.set_user('tuvan@hasaki.example')
        self.assertIn(doc.name,{d.name for d in ws.visible_conversations('Live')})
        self.assertEqual(len(ws.messages_for([doc.name])),1)
    def test_unassigned_thread_not_exposed_to_unrelated_staff(self):
        doc=self.receive();frappe.set_user('tuvan@hasaki.example')
        self.assertNotIn(doc.name,{d.name for d in ws.visible_conversations('Live')})
        self.assertEqual(ws.messages_for([doc.name]),[])
    def test_existing_thread_first_inbound_in_period_counted_once(self):
        doc=self.receive();self.receive('second');doc.creation='2000-01-01 00:00:00'
        value=self.dashboard([doc]);self.assertEqual(value['current']['new_conversations'],0)
        self.assertEqual(value['current']['new_inbound_conversations'],1);self.assertEqual(value['current']['conversations'],1)
    def test_scope_notice_never_claims_all_page_or_advanced_access(self):
        value=data_scope.snapshot();self.assertTrue(value['includes_unlinked_customers'])
        self.assertFalse(value['all_page_customers_verified']);self.assertFalse(value['advanced_access_verified'])
        self.assertIn('Standard Access',value['message'])
    def test_dashboard_scope_notice_present_even_with_zero_records(self):
        value=self.dashboard([]);self.assertIn('data_scope',value);self.assertEqual(sum(value['customer_stages'].values()),0)
        self.assertIsNone(value['conversion_rates']['to_order'])

class TrackingMetricTests(unittest.TestCase):
    def order(self,conversation='direct',name='o',**kwargs):
        return frappe._dict(conversation=conversation,name=name,status='Pending',payment_status='Pending',order_date='2026-11-29 10:00:00',grand_total=100,**kwargs)
    def test_direct_contact_order_is_in_conversion_without_lead_or_deal(self):
        result=t.conversion_rates({'direct','unlinked'},[self.order()],[],set(),get_datetime('2026-11-30'))
        self.assertEqual(result['to_order'],50);self.assertEqual(result['to_paid'],0)
    def test_multiple_orders_one_conversation_do_not_multiply_conversion(self):
        result=t.conversion_rates({'direct'},[self.order(),self.order(name='o2')],[],set(),get_datetime('2026-11-30'))
        self.assertEqual(result['ordered_conversations'],1);self.assertEqual(result['to_order'],100)
    def test_conversion_paid_before_period_end_only_and_refunds_excluded(self):
        payments=[frappe._dict(order='o',status='Paid',amount=100,paid_at='2026-11-30 00:00:00')]
        self.assertEqual(t.conversion_rates({'direct'},[self.order()],payments,set(),get_datetime('2026-11-30'))['to_paid'],0)
        payments[0].paid_at='2026-11-29 10:00:00'
        self.assertEqual(t.conversion_rates({'direct'},[self.order()],payments,{'o'},get_datetime('2026-11-30'))['to_paid'],0)
        self.assertEqual(t.conversion_rates({'direct'},[self.order()],payments,set(),get_datetime('2026-11-30'))['to_paid'],100)
    def test_cancelled_or_outside_cohort_order_excluded(self):
        order=self.order();order.status='Cancelled'
        self.assertEqual(t.conversion_rates({'direct'},[order],[],set(),get_datetime('2026-11-30'))['to_order'],0)
        order.status='Pending';self.assertEqual(t.conversion_rates({'other'},[order],[],set(),get_datetime('2026-11-30'))['to_order'],0)
    def test_empty_cohort_conversion_is_unknown_not_zero(self):
        self.assertIsNone(t.conversion_rates(set(),[],[],set(),get_datetime('2026-11-30'))['to_order'])
    def test_five_customer_stages_are_exclusive_and_include_unlinked(self):
        docs=[frappe._dict(name=n,customer=None,lead=None,deal=None,status='New') for n in ('new','consulting','lead','deal','purchased')]
        docs[1].status='Open';docs[2].lead='l';docs[3].deal='d'
        order=self.order(conversation='purchased');order.payment_status='Paid'
        value=t.customer_lifecycle(docs,[],[order],[frappe._dict(name='l')],[frappe._dict(name='d')],{d.name for d in docs})
        self.assertEqual(value['counts'],dict.fromkeys(('new','consulting','lead','deal','purchased'),1));self.assertEqual(value['unlinked'],3)
    def test_date_range_is_site_day_with_exclusive_end(self):
        start,end=t.bounds('2026-11-29','2026-11-29')
        self.assertTrue(t.within('2026-11-29 00:00:00',start,end));self.assertTrue(t.within('2026-11-29 23:59:59.999999',start,end))
        self.assertFalse(t.within('2026-11-30 00:00:00',start,end));self.assertFalse(t.within('2026-11-28 23:59:59',start,end))
