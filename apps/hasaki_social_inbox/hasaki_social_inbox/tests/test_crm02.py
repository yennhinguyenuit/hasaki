"""CRM02 business acceptance on synthetic, rollback-only isolated fixtures.

The clock is injected, never backdated in the database. These are ORM tests,
not evidence of SMTP delivery, a real carrier, or a real Messenger send.
"""
import io
import json
import unittest
import uuid
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.utils import add_to_date, get_datetime, now_datetime
from hasaki_social_inbox import crm02 as b, commerce as c, services as s, workflow as w


class CRM02Tests(unittest.TestCase):
    def setUp(self):
        if frappe.local.site == 'crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):
            raise RuntimeError('CRM02 tests require an isolated demo site')
        self.user = frappe.session.user
        frappe.set_user('Administrator')
        self.patches = [patch.object(frappe, 'enqueue'), patch.object(frappe.db, 'commit'),
            patch.object(s, 'inbound_transaction', side_effect=lambda *a, **k: nullcontext())]
        for p in self.patches:p.start()
        frappe.db.savepoint('crm02_case')
        self.peer = 'demo-crm02-' + uuid.uuid4().hex
        row = s.ingest('Facebook', 'demo-facebook', self.peer, self.peer, self.peer, 'TEST CRM02 inquiry', demo=True)
        self.doc = frappe.get_doc(s.CONVERSATION, row['conversation'])
        self.doc.customer = frappe.get_doc({'doctype':'Contact', 'first_name':'TEST - DEMO CRM02 synthetic'}).insert().name
        self.doc.assigned_to = 'Administrator'
        s.internal(self.doc).save(ignore_permissions=True)
        product = frappe.get_all('CRM Product', filters={'disabled':0}, pluck='name', limit=1)[0]
        self.items = [{'product':product,'qty':1}]

    def tearDown(self):
        frappe.set_user('Administrator')
        frappe.db.rollback(save_point='crm02_case')
        for p in reversed(self.patches):p.stop()
        frappe.realtime.clear_realtime_log()
        frappe.set_user(self.user)

    def lead(self):
        if not self.doc.lead:
            result = w._create_lead(self.doc.name, 'TEST - DEMO CRM02 ' + self.peer)
            self.doc.reload()
        return frappe.get_doc('CRM Lead', self.doc.lead)

    def state(self):return b.case(self.doc.lead)

    def contact(self):
        self.lead()
        result = s.send('Facebook', self.doc.name, 'TEST consultant contact', uuid.uuid4().hex)
        return frappe.get_doc(s.MESSAGE, result['name'])

    def reply(self):
        return s.ingest('Facebook','demo-facebook',self.peer,self.peer,uuid.uuid4().hex,'TEST customer response',demo=True)

    def deal(self):
        self.lead()
        if not self.doc.deal:w._convert_lead(self.doc.name,1);self.doc.reload()
        return frappe.get_doc('CRM Deal',self.doc.deal)

    def order(self):
        self.deal()
        p=c.preview_order(self.doc.name,self.items,1)
        result=c._create_order(self.doc.name,self.items,p['preview_token'],uuid.uuid4().hex,1)
        c._create_pending_payment(self.doc.name,result['order'],1)
        return frappe.get_doc('HSK Order',result['order'])

    def shipping(self):
        row=self.order()
        for stage in ('Processing','Shipping'):
            row.status=stage;row.save()
        return row

    def pay(self,row,amount=None):
        from hasaki_social_inbox.payments import confirm_payment
        p=frappe.db.get_value('HSK Payment',{'order':row.name,'status':'Pending'},'name')
        return confirm_payment(self.doc.name,row.name,p,amount or row.grand_total,'COD','TEST-'+uuid.uuid4().hex,
            str(now_datetime()),uuid.uuid4().hex,note='Synthetic cash reconciliation',verified=1)

    def deliver(self,row,status='Delivered'):
        return b.record_delivery(self.doc.name,row.name,status,uuid.uuid4().hex,'Synthetic delivery result',1)

    def timer(self,at):
        # Injected time must never advance other, committed demo cases. The
        # real scheduler scenario separately exercises the unscoped cron job.
        real_get_all=frappe.get_all
        owned_tasks=[str(n) for n in real_get_all('CRM Task',filters={'description':'HSK CRM02 '+self.doc.name},pluck='name')]
        def scoped(doctype,*args,**kwargs):
            filters=kwargs.get('filters') or {}
            if doctype=='Comment' and filters.get('subject')==b.CASE_SUBJECT:
                kwargs['filters']={**filters,'reference_name':self.doc.lead}
            elif doctype=='Comment' and filters.get('subject')==b.TASK_SUBJECT and not filters.get('reference_name'):
                if not owned_tasks:return []
                kwargs['filters']={**filters,'reference_name':['in',owned_tasks]}
            return real_get_all(doctype,*args,**kwargs)
        with patch.object(b,'now_datetime',return_value=get_datetime(at)),patch.object(frappe,'get_all',side_effect=scoped):
            return b.tick()

    def test_01_native_completed_blocked_when_unpaid(self):
        row=self.shipping();row.status='Completed'
        with self.assertRaises(frappe.ValidationError):row.save()
        self.assertEqual(frappe.db.get_value('HSK Order',row.name,'status'),'Shipping')

    def test_02_native_won_blocked_without_delivery(self):
        row=self.shipping();self.pay(row)
        deal=frappe.get_doc('CRM Deal',self.doc.deal);deal.status='Won'
        with self.assertRaises(frappe.ValidationError):deal.save()
        self.assertNotEqual(frappe.db.get_value('CRM Deal',deal.name,'status'),'Won')

    def test_03_followup_cross_request_dedup_and_no_click_completion(self):
        self.contact();due=str(add_to_date(now_datetime(),minutes=2))
        a=w._schedule_task(self.doc.name,'followup',due,uuid.uuid4().hex)
        again=w._schedule_task(self.doc.name,'followup',due,uuid.uuid4().hex)
        self.assertEqual(a['task'],again['task'])
        with self.assertRaises(frappe.ValidationError):w._complete_task(self.doc.name,a['task'])
        self.assertEqual(self.state()['followups'],0)

    def test_04_reply_closes_only_own_task(self):
        self.contact();due=str(add_to_date(now_datetime(),minutes=2))
        task=w._schedule_task(self.doc.name,'followup',due,uuid.uuid4().hex)['task']
        unrelated=frappe.get_doc({'doctype':'CRM Task','title':'TEST unrelated','status':'Todo','assigned_to':'Administrator'}).insert()
        self.reply()
        self.assertEqual(frappe.db.get_value('CRM Lead',self.doc.lead,'status'),'Contacted')
        self.assertEqual(frappe.db.get_value('CRM Task',task,'status'),'Canceled')
        self.assertEqual(frappe.db.get_value('CRM Task',unrelated.name,'status'),'Todo')

    def test_05_converted_keeps_contact_and_reply_cannot_reopen(self):
        self.contact();count=frappe.db.count('Contact');deal=self.deal();self.reply()
        self.assertEqual(frappe.db.count('Contact'),count)
        self.assertEqual(frappe.db.get_value('CRM Lead',self.doc.lead,'status'),'Converted')
        self.assertEqual(deal.lead,self.doc.lead)

    def test_06_aftercare_before_completion_rejected(self):
        self.order()
        with self.assertRaises(frappe.ValidationError):
            w._schedule_task(self.doc.name,'aftercare',str(add_to_date(now_datetime(),days=1)),uuid.uuid4().hex)

    def test_07_ready_to_close_does_not_mark_paid(self):
        row=self.order();deal=frappe.get_doc('CRM Deal',self.doc.deal);deal.status='Ready to Close';deal.save()
        self.assertEqual(frappe.db.get_value('HSK Order',row.name,'payment_status'),'Pending')

    def test_08_lost_requires_reason(self):
        deal=self.deal()
        with self.assertRaises(frappe.ValidationError):w._set_stage(self.doc.name,'deal','Lost',str(deal.modified))

    def test_ack_precedes_native_assignment_and_owner_is_todo(self):
        lead=self.lead();state=self.state()
        self.assertTrue(state['ack_at'])
        self.assertEqual(frappe.db.get_value(s.MESSAGE,state['ack_ref'],'delivery_status'),'Sent')
        self.assertEqual(lead.lead_owner,'cskh.crm02@hasaki.example')
        self.assertTrue(frappe.db.exists('ToDo',{'reference_type':'CRM Lead','reference_name':lead.name,'allocated_to':lead.lead_owner,'status':'Open'}))

    def test_no_available_staff_queues_without_assignment(self):
        with patch.object(b,'users_for_rule',return_value=[]):lead=self.lead()
        self.assertFalse(lead.lead_owner)
        self.assertEqual(self.state()['phase'],'Queued')
        self.assertFalse(frappe.db.exists('ToDo',{'reference_type':'CRM Lead','reference_name':lead.name,'status':'Open'}))

    def test_failed_ack_never_assigns(self):
        with patch.object(b,'acknowledge_conversation',return_value={'ack_ref':None,'ack_at':None,'ack_channel':'Messenger'}):lead=self.lead()
        self.assertFalse(lead.lead_owner)
        self.assertEqual(self.state()['phase'],'Awaiting Acknowledgement')

    def test_no_timer_until_actual_contact(self):
        self.lead();self.timer(add_to_date(now_datetime(),days=1))
        self.assertFalse(self.state()['wait_until'])
        with self.assertRaises(frappe.ValidationError):
            w._schedule_task(self.doc.name,'followup',str(add_to_date(now_datetime(),minutes=1)),uuid.uuid4().hex)

    def test_timer_task_dedup_due_notification_and_exhaustion(self):
        self.contact();at=get_datetime(self.state()['wait_until'])
        self.timer(add_to_date(at,seconds=-1));self.assertFalse(self.state()['followup_task'])
        self.timer(at);first=self.state();self.assertTrue(first['followup_task']);self.assertEqual(first['followups'],0)
        self.timer(at);self.assertEqual(self.state()['followup_task'],first['followup_task'])
        with patch.object(b,'notify') as notify:
            self.timer(first['task_due']);self.timer(first['task_due']);self.assertEqual(notify.call_count,1)
        later=add_to_date(get_datetime(first['task_due']),seconds=1)
        with patch.object(b,'now_datetime',return_value=later):
            b.contact_performed(self.state(),'synthetic-actual-retry',later)
        self.assertEqual(self.state()['followups'],1)
        self.assertEqual(frappe.db.get_value('CRM Task',first['followup_task'],'status'),'Done')
        self.timer(self.state()['wait_until'])
        self.assertEqual(self.state()['phase'],'Nurture')
        self.assertEqual(frappe.db.get_value('CRM Lead',self.doc.lead,'status'),'Nurture')

    def test_reply_before_timeout_wins(self):
        self.contact();deadline=self.state()['wait_until'];self.reply();self.timer(deadline)
        self.assertEqual(self.state()['phase'],'Consulting');self.assertFalse(self.state()['followup_task'])

    def test_message_replay_does_not_increment_contact(self):
        message=self.contact();first=self.state();b.message_changed(message);self.reply();state=self.state()
        inbound=frappe.get_doc(s.MESSAGE,state['last_reply_message']);b.message_changed(inbound)
        self.assertEqual(self.state()['followups'],0)
        self.assertEqual(self.state()['phase'],'Consulting')
        self.assertEqual(first['last_contact_message'],message.name)

    def test_closed_lead_is_not_reopened_by_message(self):
        self.contact();lead=frappe.get_doc('CRM Lead',self.doc.lead)
        lead.status='Junk';lead.lost_reason=frappe.get_all('CRM Lost Reason',pluck='name',limit=1)[0];lead.lost_notes='TEST unsuitable inquiry';lead.save()
        self.reply();self.assertEqual(frappe.db.get_value('CRM Lead',lead.name,'status'),'Junk')

    def test_manual_nurture_stops_timer_until_staff_reopens(self):
        self.contact();deadline=self.state()['wait_until'];lead=frappe.get_doc('CRM Lead',self.doc.lead)
        lead.status='Nurture';lead.save();self.timer(deadline);self.reply()
        self.assertEqual(self.state()['phase'],'Nurture');self.assertFalse(self.state()['followup_task'])
        lead.reload();lead.status='Contacted';lead.save()
        self.assertEqual(self.state()['phase'],'Consulting')

    def test_skin_declined_stores_nothing(self):
        self.lead();count=frappe.db.count('HSK Skin Profile')
        result=b.save_skin_profile(self.doc.name,0,allergies='Synthetic private detail')
        self.assertFalse(result['stored']);self.assertEqual(frappe.db.count('HSK Skin Profile'),count)

    def test_lead_skin_profile_links_contact_verified_later(self):
        self.doc.customer=None;s.internal(self.doc).save(ignore_permissions=True);self.lead()
        name=b.save_skin_profile(self.doc.name,1,'Dry')['name']
        from hasaki_social_inbox.workspace import save_customer
        result=save_customer(self.doc.name,first_name='TEST - DEMO Later Contact',identity_confirmed=1,action='create_contact')
        self.assertEqual(frappe.db.get_value('HSK Skin Profile',name,'customer'),result['contact'])
        self.doc.reload();self.deal()
        self.assertEqual(frappe.db.get_value('HSK Skin Profile',name,'deal'),self.doc.deal)

    def test_skin_single_profile_preserved_on_conversion(self):
        self.lead();count=frappe.db.count('Contact')
        a=b.save_skin_profile(self.doc.name,1,'Oily','Synthetic','Synthetic need',100000)
        again=b.save_skin_profile(self.doc.name,1,'Oily','Synthetic updated')
        self.assertEqual(a['name'],again['name']);self.deal()
        profile=frappe.get_doc('HSK Skin Profile',a['name'])
        self.assertEqual(profile.deal,self.doc.deal);self.assertEqual(profile.customer,self.doc.customer)
        self.assertEqual(frappe.db.count('Contact'),count)

    def test_warehouse_handoff_and_cashier_collaboration(self):
        if not frappe.db.get_value('User','cashier.crm02@hasaki.example','enabled'):
            self.skipTest('Legacy Cashier is retired; five-department transfer/Management cases are tested in test_business_flow')
        row=self.order()
        b.handoff(self.doc.name,'Cashier','cashier.crm02@hasaki.example',row.name)
        b.handoff(self.doc.name,'Warehouse','warehouse.crm02@hasaki.example',row.name)
        self.doc.reload();self.assertEqual(self.doc.assigned_to,'warehouse.crm02@hasaki.example')
        self.assertEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'status'),'Cho giao hang')
        self.assertTrue(b.cashier_access(self.doc.name,'cashier.crm02@hasaki.example',True))
        self.assertTrue(frappe.has_permission('CRM Lead','read',self.doc.lead,user='warehouse.crm02@hasaki.example'))
        self.assertFalse(frappe.has_permission('CRM Deal','write',self.doc.deal,user='warehouse.crm02@hasaki.example'))
        for department in ('warehouse','cashier'):
            self.assertNotIn('System Manager',frappe.get_roles(department+'.crm02@hasaki.example'))

    def test_sales_cannot_confirm_cash_or_delivery(self):
        row=self.shipping();b.handoff(self.doc.name,'Sales','sales.crm02@hasaki.example');frappe.set_user('sales.crm02@hasaki.example')
        with self.assertRaises(frappe.PermissionError):self.pay(row)
        with self.assertRaises(frappe.PermissionError):self.deliver(row)

    def test_sales_handoff_retains_read_only_source_context(self):
        if not frappe.db.get_value('User','cashier.crm02@hasaki.example','enabled'):
            self.skipTest('Legacy Cashier is retired; five-department transfer/Management cases are tested in test_business_flow')
        row=self.order();b.handoff(self.doc.name,'Sales','sales.crm02@hasaki.example')
        self.assertEqual(self.state()['assigned_to'],'sales.crm02@hasaki.example')
        frappe.set_user('sales.crm02@hasaki.example')
        b.handoff(self.doc.name,'Cashier','cashier.crm02@hasaki.example',row.name)
        b.handoff(self.doc.name,'Warehouse','warehouse.crm02@hasaki.example',row.name)
        frappe.set_user('Administrator');frappe.get_doc('CRM Lead',self.doc.lead).save()
        self.assertEqual(frappe.db.get_value(s.CONVERSATION,self.doc.name,'assigned_to'),'warehouse.crm02@hasaki.example')
        frappe.set_user('warehouse.crm02@hasaki.example')
        self.assertEqual(w.summary(self.doc.name)['lead']['name'],self.doc.lead)
        self.assertFalse(w.summary(self.doc.name)['deal']['can_write'])
        for status in ('Processing','Shipping'):
            row.reload();row.status=status;row.save()
        frappe.set_user('cashier.crm02@hasaki.example');self.pay(row)
        frappe.set_user('warehouse.crm02@hasaki.example');self.deliver(row)
        frappe.set_user('cskh.crm02@hasaki.example')
        from hasaki_social_inbox.workspace import detail
        data=detail(self.doc.name)
        self.assertEqual(data['workflow']['deal']['status'],'Won')
        self.assertEqual(b.complete_task(self.doc.name,self.state()['aftercare_task'],'TEST aftercare received')['status'],'Done')

    def test_old_delivery_retry_cannot_replace_a_later_attempt(self):
        row=self.shipping();old=uuid.uuid4().hex;new=uuid.uuid4().hex
        b.record_delivery(self.doc.name,row.name,'Failed',old,'TEST first attempt',1)
        b.record_delivery(self.doc.name,row.name,'Failed',new,'TEST later attempt',1)
        b.record_delivery(self.doc.name,row.name,'Failed',old,'TEST first attempt',1)
        self.assertEqual(b.delivery(row.name)['request_id'],new)
        with self.assertRaises(frappe.ValidationError):
            b.record_delivery(self.doc.name,row.name,'Delivered',old,'TEST first attempt',1)

    def test_delivered_partial_payment_keeps_shipping_and_blocks_won(self):
        row=self.shipping();self.deliver(row);self.pay(row,row.grand_total/2)
        self.assertEqual(frappe.db.get_value('HSK Order',row.name,'status'),'Shipping')
        deal=frappe.get_doc('CRM Deal',self.doc.deal);deal.status='Won'
        with self.assertRaises(frappe.ValidationError):deal.save()
        self.assertEqual(b.paid_total(row),row.grand_total/2)

    def test_failed_delivery_fully_paid_does_not_complete(self):
        row=self.shipping();self.pay(row);self.deliver(row,'Failed')
        self.assertEqual(frappe.db.get_value('HSK Order',row.name,'status'),'Shipping')
        self.assertFalse(self.state().get('aftercare_task'))

    def test_successful_delivery_and_paid_auto_complete_once(self):
        row=self.shipping();self.pay(row);self.deliver(row);row.reload()
        self.assertEqual(row.status,'Completed');self.assertEqual(row.payment_status,'Paid')
        self.assertEqual(frappe.db.get_value('CRM Deal',self.doc.deal,'status'),'Won')
        task=self.state()['aftercare_task'];row.save();self.assertEqual(self.state()['aftercare_task'],task)
        meta=b.task_metadata(task);self.assertEqual(meta['order'],row.name);self.assertEqual(meta['customer'],row.customer)

    def test_aftercare_requires_outcome_and_never_reopens(self):
        row=self.shipping();self.pay(row);self.deliver(row);task=self.state()['aftercare_task']
        native=frappe.get_doc('CRM Task',task);native.status='Done'
        with self.assertRaises(frappe.ValidationError):native.save()
        result=b.complete_task(self.doc.name,task,'TEST customer feedback; handoff to Nghi',1)
        self.assertEqual(result['status'],'Done');self.assertTrue(result['complaint_handoff'])
        row.reload();row.save();self.assertEqual(self.state()['phase'],'Closed')
        self.assertEqual(b.task_metadata(task)['handoff_module'],'Nghi')

    def test_overpayment_and_cancelled_order_payment_rejected(self):
        row=self.order()
        with self.assertRaises(frappe.ValidationError):self.pay(row,row.grand_total+1)
        row.status='Cancelled';row.save()
        with self.assertRaises(frappe.ValidationError):self.pay(row)

    def test_native_order_identity_cannot_escape_guard(self):
        row=self.shipping();row.integration_key='synthetic-exit';row.status='Completed'
        with self.assertRaises(frappe.ValidationError):row.save()

    def test_native_payment_cannot_move_to_another_order(self):
        row=self.order();p=frappe.get_doc('HSK Payment',{'order':row.name});p.order=frappe.get_all('HSK Order',filters={'source_channel':'WooCommerce'},pluck='name',limit=1)[0]
        with self.assertRaises(frappe.ValidationError):p.save()

    def test_reconciliation_reference_reserved_and_paid_receipt_immutable(self):
        row=self.order();receipt=self.pay(row)
        payment=frappe.get_doc('HSK Payment',receipt['receipt'])
        reserved=b.read_record('Reconciliation',payment.transaction_id)
        self.assertEqual(reserved['payment'],payment.name)
        payment.amount=payment.amount-1
        with self.assertRaises(frappe.ValidationError):payment.save()

    def test_frozen_dataset_and_woo_are_outside_new_guards(self):
        from hasaki_integration import seed_demo_data as seed
        data=seed.load();row=frappe.get_doc('HSK Order',{'integration_key':data['orders'][0]['integration_key']})
        self.assertIsNone(b.social_order(row));self.assertIsNone(b.order_validate(row))
        payment=frappe.get_doc('HSK Payment',{'order':row.name});self.assertIsNone(b.payment_validate(payment))
        self.assertTrue(seed.reconcile()['matches_frozen_dataset'])

    def test_dataset_allowlist_rejects_any_other_hook(self):
        from hasaki_social_inbox.crm02_safety import APPROVED,validate_hooks
        import copy
        baseline={'*':{},'HSK Order':{},'HSK Payment':{}}
        actual=copy.deepcopy(baseline)
        for dt,events in APPROVED.items():actual[dt]=copy.deepcopy(events)
        self.assertTrue(validate_hooks(baseline,actual))
        actual['HSK Payment']['on_update'].append('unexpected.send_external')
        self.assertFalse(validate_hooks(baseline,actual))

    def test_profile_permissions_exclude_warehouse(self):
        self.lead();profile=b.save_skin_profile(self.doc.name,1,'Oily')['name']
        self.assertFalse(frappe.has_permission('HSK Skin Profile','read',profile,user='warehouse.crm02@hasaki.example'))

    def test_department_grants_never_allow_frozen_order_or_payment_writes(self):
        from hasaki_integration.seed_demo_data import load
        row=frappe.get_doc('HSK Order',{'integration_key':load()['orders'][0]['integration_key']})
        payment=frappe.get_doc('HSK Payment',{'order':row.name})
        for user in ('warehouse.crm02@hasaki.example','cashier.crm02@hasaki.example','marketing.crm02@hasaki.example'):
            self.assertFalse(frappe.has_permission('HSK Order','write',row,user=user))
            self.assertFalse(frappe.has_permission('HSK Payment','write',payment,user=user))

    def test_warehouse_assignment_does_not_allow_financial_changes(self):
        row=self.order();b.handoff(self.doc.name,'Warehouse','warehouse.crm02@hasaki.example',row.name)
        frappe.set_user('warehouse.crm02@hasaki.example')
        self.assertTrue(frappe.has_permission('HSK Order','write',row))
        row.items[0].unit_price+=1;row.items[0].line_total+=1;row.grand_total+=1
        with self.assertRaises(frappe.PermissionError):row.save()

    def test_phone_contact_idempotence(self):
        lead=self.lead();request=uuid.uuid4().hex
        a=b.record_activity(lead.name,'contact','Phone','TEST completed call',request,1)
        again=b.record_activity(lead.name,'contact','Phone','TEST completed call',request,1)
        self.assertEqual(a['communication'],again['communication']);self.assertTrue(again['duplicate'])


def run():
    stream=io.StringIO();frappe.db.rollback()
    try:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(CRM02Tests))
        report={'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),
            'failed':len(result.failures),'errors':len(result.errors),'details':stream.getvalue(),
            'real_messenger_sent':False,'test_scope':'isolated ORM; injected clock; rollback fixtures'}
        root=Path(frappe.get_site_path('private','crm02-acceptance'));root.mkdir(exist_ok=True);root.chmod(0o700)
        output=root/'orm.json';output.write_text(json.dumps(report,indent=2));output.chmod(0o600)
        return report
    finally:frappe.db.rollback()
