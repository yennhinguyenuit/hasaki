"""COD/Banking acceptance: independent site, rollback, provider I/O blocked."""
import unittest,uuid,json
from unittest.mock import patch
from pathlib import Path
import frappe
from frappe.utils import now_datetime
from contextlib import nullcontext
from hasaki_social_inbox import services as s,crm02 as b,commerce as c,sales_checkout as x,social_flow as f,payment_events as events,profiles


class MessengerSalesFlowTests(unittest.TestCase):
    def setUp(self):
        if frappe.local.site=='crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):raise RuntimeError('Independent DEMO site required')
        self.actor=frappe.session.user;frappe.set_user('Administrator')
        self.patches=[patch('requests.sessions.Session.request',side_effect=AssertionError('Offline test forbids network')),patch.object(frappe,'enqueue'),patch.object(frappe.db,'commit'),patch.object(s,'inbound_transaction',side_effect=lambda *a,**k:nullcontext())]
        for item in self.patches:item.start()
        frappe.db.savepoint('business_case')
        self.users=json.loads(Path(frappe.get_site_path('private','crm02_username_logins.json')).read_text())['users']
        self.items=[{'product':frappe.get_all('CRM Product',filters={'disabled':0,'standard_rate':['>',0]},pluck='name',limit=1)[0],'qty':1}]
    def tearDown(self):
        frappe.set_user('Administrator');frappe.db.rollback(save_point='business_case')
        for item in reversed(self.patches):item.stop()
        frappe.realtime.clear_realtime_log();frappe.set_user(self.actor)
    def login(self,key):frappe.set_user(self.users[key])

    def customer(self,live=False):
        self.login('manager');peer='flow-fixture-'+uuid.uuid4().hex
        result=s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Xin chào',demo=not live)
        doc=frappe.get_doc(s.CONVERSATION,result['conversation']);self.assertTrue(doc.lead)
        profiles.save(doc.name,{'facebook_name':'Tên Facebook thử','avatar':''})
        doc.reload();lead=frappe.get_doc('CRM Lead',doc.lead)
        self.assertEqual(lead.first_name,'Tên Facebook thử');self.assertFalse(lead.email or lead.mobile_no)
        self.assertFalse(doc.customer or doc.deal);self.assertEqual(__import__('hasaki_social_inbox.social_roles',fromlist=['persona']).persona(doc.assigned_to),'sales')
        frappe.set_user(doc.assigned_to);return doc,peer

    def checkout(self,method='COD',test=True):
        doc,peer=self.customer(live=not test);values=x.prepare(doc.name)['customer'];values.update(customer_name='Người mua thử',phone='0900000099',email='',recipient_name='Người nhận khác',recipient_phone='0900000088',address_line1='Địa chỉ kiểm thử',city='Thành phố kiểm thử',country='Vietnam',shipping_note='Không giao hàng thật')
        args={'conversation':doc.name,'items':self.items,'values':values,'payment_method':method,'shipping_total':10000,'is_test':int(test)}
        preview=x.preview(**args);request=uuid.uuid4().hex
        result=x.confirm(**args,preview_token=preview['preview_token'],request_id=request,customer_confirmed=1)
        return doc,result,args,preview,request

    def test_cod_intake_edit_checkout_release_and_completion(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,result,args,preview,request=self.checkout();row=frappe.get_doc('HSK Order',result['order']);doc.reload()
            self.assertEqual(row.payment_status,'Pending');self.assertEqual(frappe.db.get_value('HSK Payment',result['payment'],'payment_method'),'COD')
            self.assertTrue(b.read_record('WarehouseRelease',row.name));self.assertEqual(frappe.db.count('HSK Payment',{'order':row.name}),1)
            self.assertEqual(frappe.db.get_value('CRM Lead',doc.lead,'first_name'),'Người mua thử');self.assertEqual(profiles.load(doc.name)['facebook_name'],'Tên Facebook thử')
            self.assertTrue(frappe.db.exists('Address',result['address']))
            duplicate=x.confirm(**args,preview_token=preview['preview_token'],request_id=request,customer_confirmed=1);self.assertTrue(duplicate['duplicate']);self.assertEqual(duplicate['order'],row.name)
            self.login('warehouse');f.fulfill(row.name,'confirm',uuid.uuid4().hex);f.fulfill(row.name,'ship',uuid.uuid4().hex)
            self.assertEqual(frappe.db.get_value('CRM Deal',doc.deal,'status'),'Cho giao hang')
            request=uuid.uuid4().hex
            f.fulfill(row.name,'delivery',request,note='Giao và thu đủ COD giả lập',confirmed_result=1,cod_collected=1,collected_amount=str(row.grand_total))
            row.reload();self.assertEqual(row.status,'Completed');self.assertEqual(row.payment_status,'Paid');self.assertEqual(frappe.db.get_value('CRM Deal',doc.deal,'status'),'Won')
            before={dt:frappe.db.count(dt) for dt in ('HSK Payment','CRM Task','Email Queue','Comment')}
            self.assertTrue(f.fulfill(row.name,'delivery',request,note='Giao và thu đủ COD giả lập',confirmed_result=1,cod_collected=1,collected_amount=str(row.grand_total))['duplicate'])
            self.assertTrue(f.fulfill(row.name,'delivery',uuid.uuid4().hex,note='Retry sau hoàn tất',confirmed_result=1,cod_collected=1,collected_amount=str(row.grand_total))['duplicate'])
            self.assertEqual(before,{dt:frappe.db.count(dt) for dt in before})
            self.assertEqual(frappe.db.count('HSK Payment',{'order':row.name}),1)
            state=b.case(doc.lead);self.assertTrue(state['aftercare_task'])

    def test_banking_partial_full_duplicate_and_warehouse_denial(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,result,_,_,_=self.checkout('Bank Transfer');order=result['order']
            self.assertFalse(b.read_record('WarehouseRelease',order))
            self.login('warehouse');self.assertFalse(frappe.has_permission('HSK Order','read',order));self.assertFalse(frappe.get_list('HSK Order',filters={'name':order},pluck='name'))
            with self.assertRaises(frappe.PermissionError):f.fulfill(order,'confirm',uuid.uuid4().hex)
            self.login('sales')
            with self.assertRaises(frappe.PermissionError):events.simulate(order)
            frappe.set_user('Administrator');partial=events.simulate(order,'partial');self.assertEqual(partial['status'],'Applied');self.assertFalse(b.read_record('WarehouseRelease',order))
            again=events.simulate(order,'replay');self.assertTrue(again['duplicate']);self.assertEqual(frappe.db.count('HSK Payment',{'order':order,'status':'Paid'}),1)
            full=events.simulate(order,'full');self.assertEqual(full['status'],'Applied');self.assertEqual(frappe.db.get_value('HSK Order',order,'payment_status'),'Paid')
            release=b.read_record('WarehouseRelease',order);self.assertTrue(release)
            events.simulate(order,'replay');self.assertEqual(b.read_record('WarehouseRelease',order)['task'],release['task'])
            self.login('warehouse');self.assertTrue(frappe.has_permission('HSK Order','read',order));f.fulfill(order,'confirm',uuid.uuid4().hex);f.fulfill(order,'ship',uuid.uuid4().hex);f.fulfill(order,'delivery',uuid.uuid4().hex,note='Giao giả lập',confirmed_result=1)
            self.assertEqual(frappe.db.get_value('HSK Order',order,'status'),'Completed')

    def test_invalid_events_and_simulator_cannot_settle_live_order(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            _,result,_,_,_=self.checkout('Bank Transfer');order=result['order'];frappe.set_user('Administrator')
            for scenario in ('wrong_order','failed','wrong_currency'):
                value=events.simulate(order,scenario);self.assertEqual(value['status'],'Rejected');self.assertEqual(frappe.db.get_value('HSK Order',order,'payment_status'),'Pending');self.assertFalse(b.read_record('WarehouseRelease',order))
            _,live,_,_,_=self.checkout('Bank Transfer',False);frappe.set_user('Administrator')
            with self.assertRaises(frappe.PermissionError):events.simulate(live['order'])

    def test_intake_dedup_names_and_identity_recovery(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,peer=self.customer();lead=doc.lead;identity=doc.external_user_id
            values=x.prepare(doc.name)['customer'];values.update(customer_name='Họ tên khách đã xác nhận',phone='',email='')
            x.save_customer(doc.name,values);self.assertFalse(frappe.db.get_value('CRM Lead',lead,'mobile_no'))
            profiles.save(doc.name,{'facebook_name':'Facebook đổi tên sau đó','avatar':''})
            self.assertEqual(frappe.db.get_value('CRM Lead',lead,'first_name'),'Họ tên khách đã xác nhận')
            self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'external_user_id'),identity)
            self.login('manager');mid=uuid.uuid4().hex;before=frappe.db.count('CRM Lead')
            result=s.ingest('Facebook','demo-facebook',peer,peer,mid,'Tin tiếp theo',demo=True)
            s.ingest('Facebook','demo-facebook',peer,peer,mid,'Tin tiếp theo',demo=True)
            self.assertEqual(frappe.db.count(s.MESSAGE,{'external_message_id':mid}),1);self.assertEqual(frappe.db.count('CRM Lead'),before)
            doc.reload();doc.lead=None;s.internal(doc).save(ignore_permissions=True)
            s.ingest('Facebook','demo-facebook',peer,peer,uuid.uuid4().hex,'Khôi phục liên kết',demo=True)
            self.assertEqual(frappe.db.get_value(s.CONVERSATION,doc.name,'lead'),lead);self.assertEqual(frappe.db.count('CRM Lead'),before)

    def test_preview_tamper_is_rejected_before_customer_or_order_changes(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,_=self.customer();original=frappe.db.get_value('CRM Lead',doc.lead,'first_name');before=frappe.db.count('HSK Order')
            values=x.prepare(doc.name)['customer'];values.update(customer_name='Khách thử',phone='0900000044',address_line1='Địa chỉ thử',city='Thành phố thử')
            preview=x.preview(doc.name,self.items,values);values['customer_name']='Nội dung bị thay đổi'
            with self.assertRaises(frappe.ValidationError):x.confirm(doc.name,self.items,values,preview['preview_token'],uuid.uuid4().hex,customer_confirmed=1)
            self.assertEqual(frappe.db.count('HSK Order'),before);self.assertEqual(frappe.db.get_value('CRM Lead',doc.lead,'first_name'),original)
            doc.reload();self.assertFalse(doc.customer or doc.deal)

    def test_no_manual_banking_paid_or_early_warehouse_assignment(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,result,_,_,_=self.checkout('Bank Transfer');row=frappe.get_doc('HSK Order',result['order']);frappe.set_user('Administrator')
            with self.assertRaises(frappe.PermissionError):
                from hasaki_social_inbox import payments
                payments.confirm_payment(doc.name,row.name,result['payment'],str(row.grand_total),'Bank Transfer','TEST-'+uuid.uuid4().hex,str(now_datetime()),uuid.uuid4().hex,'Không được bỏ qua sự kiện',1)
            with self.assertRaises(frappe.PermissionError):
                frappe.get_doc({'doctype':'ToDo','reference_type':'HSK Order','reference_name':row.name,'allocated_to':self.users['warehouse'],'status':'Open'}).insert()
            p=frappe.get_doc('HSK Payment',result['payment']);p.payment_method='COD'
            with self.assertRaises(frappe.ValidationError):p.save()

    def test_transaction_id_duplicate_and_event_payload_conflict(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            _,result,_,_,_=self.checkout('Bank Transfer');order=result['order'];frappe.set_user('Administrator')
            first=events.simulate(order,'partial');payload=b.read_record('LastSimulatedEvent',order)['payload']
            changed=dict(payload,event_id=uuid.uuid4().hex);second=events._process(changed,events.VerifiedSource('simulator',True))
            self.assertTrue(second['duplicate']);self.assertEqual(frappe.db.count('HSK Payment',{'order':order,'status':'Paid'}),1)
            tampered=dict(payload,amount='1');rejected=events._process(tampered,events.VerifiedSource('simulator',True));self.assertEqual(rejected['reason'],'event_id_conflict')
            with self.assertRaises(frappe.PermissionError):events._process(payload,events.VerifiedSource('unregistered',True))

    def test_outbox_failure_preserves_order_and_requires_safe_retry(self):
        from hasaki_social_inbox import commerce_notifications as n
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            _,result,_,_,_=self.checkout();order=result['order'];key=order+':created:messenger_text'
            notice=b.read_record('FlowNotice',key);self.assertEqual(notice['status'],'Queued')
            with patch.object(s,'send',return_value={'name':'synthetic-failed-message','delivery_status':'Failed','error_code':'provider_unavailable'}):r=n.deliver(key)
            self.assertEqual(r['status'],'Failed');self.assertTrue(frappe.db.exists('HSK Order',order));self.assertTrue(b.read_record('WarehouseRelease',order))
            self.login('sales');self.assertTrue(n.retry(order,key)['queued'])
            with patch.object(s,'send',return_value={'name':'synthetic-pending-message','delivery_status':'Pending','error_code':'delivery_unknown'}):r=n.deliver(key)
            self.assertEqual(r['status'],'Pending')
            with self.assertRaises(frappe.ValidationError):n.retry(order,key)

    def test_qr_pdf_and_unconfigured_smtp_are_not_reported_as_sent(self):
        from hasaki_social_inbox import commerce_notifications as n
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1,'mute_emails':1}):
            doc,result,_,_,_=self.checkout('Bank Transfer');order=frappe.get_doc('HSK Order',result['order'])
            self.assertTrue(n.qr(order).startswith(b'\x89PNG'))
            self.assertTrue(n.confirmation_pdf(order).startswith(b'%PDF-'))
            details=b.read_record('CustomerDetails',doc.name);details['email']='flow-acceptance@example.invalid';b.write_record('CustomerDetails',doc.name,s.CONVERSATION,doc.name,details,replace=True)
            before=frappe.db.count('Email Queue');notice=n.deliver(order.name+':created:email')
            self.assertEqual(notice['status'],'Not Configured');self.assertEqual(frappe.db.count('Email Queue'),before);self.assertTrue(notice['communication'])

    def test_quotation_qualification_without_phone_email_shipping_and_without_order(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,_=self.customer();before={dt:frappe.db.count(dt) for dt in ('HSK Order','HSK Payment','Address')}
            with self.assertRaises(frappe.ValidationError):x.qualify(doc.name,0)
            first=x.qualify(doc.name,1);again=x.qualify(doc.name,1);self.assertEqual(first['deal'],again['deal']);self.assertTrue(again['duplicate'])
            doc.reload();contact=frappe.get_doc('Contact',doc.customer);self.assertFalse(contact.email_id or contact.mobile_no)
            self.assertEqual({dt:frappe.db.count(dt) for dt in before},before)
            identity=doc.external_user_id;lead_id=doc.lead;contact_id=doc.customer;deal_id=doc.deal
            values=x.prepare(doc.name)['customer'];values['customer_name']='Tên người mua đã xác nhận'
            x.save_customer(doc.name,values);doc.reload()
            self.assertEqual((doc.lead,doc.customer,doc.deal,doc.external_user_id),(lead_id,contact_id,deal_id,identity))
            self.assertEqual(frappe.db.get_value('CRM Deal',deal_id,'first_name'),values['customer_name'])
            self.assertEqual(frappe.db.get_value('Contact',contact_id,'first_name'),values['customer_name'])
            self.assertEqual(profiles.load(doc.name)['facebook_name'],'Tên Facebook thử')
            if frappe.conf.get('hasaki_crm02_refactor_enabled'):
                outside=frappe.get_doc('CRM Lead',doc.lead);outside.first_name='Không cấp quyền sửa ngoài luồng'
                with self.assertRaises(frappe.PermissionError):outside.save()
            from hasaki_social_inbox import workflow
            preview=workflow.preview_quote(doc.name,self.items,1)
            quote=workflow.save_quote(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex,1)
            self.assertTrue(quote);self.assertEqual({dt:frappe.db.count(dt) for dt in before},before)
            self.assertEqual(doc.external_user_id,frappe.db.get_value(s.CONVERSATION,doc.name,'external_user_id'))

    def test_quotation_qualification_preserves_legacy_department_mode(self):
        with patch.dict(frappe.conf,{'hasaki_crm02_refactor_enabled':0}):
            self.test_quotation_qualification_without_phone_email_shipping_and_without_order()


    def test_guest_webhook_auto_lead_keeps_parent_version(self):
        from hasaki_social_inbox import messenger_events as m
        import time
        # Native anonymous webhook context after signature verification. No I/O;
        # the inherited savepoint rolls back every fixture on this independent site.
        for refactor in (0,1):
            with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_crm02_refactor_enabled':refactor}):
                account='rollback-page-'+uuid.uuid4().hex;peer='rollback-peer-'+uuid.uuid4().hex;stamp=int(time.time()*1000)
                def envelope(mid,offset=0):
                    return {'object':'page','entry':[{'id':account,'messaging':[{'sender':{'id':peer},'recipient':{'id':account},'timestamp':stamp+offset,'message':{'mid':mid,'text':'Rollback-only webhook version regression'}}]}]}
                mids=[uuid.uuid4().hex,uuid.uuid4().hex];actor=frappe.session.user
                try:
                    frappe.set_user('Guest')
                    first=envelope(mids[0]);self.assertEqual(m.process(first,account)['accepted'],1)
                    conv=m.conversation(account,peer);self.assertTrue(conv.lead);lead=conv.lead
                    self.assertEqual(m.process(first,account)['accepted'],0)
                    self.assertEqual(m.process(envelope(mids[1],1),account)['accepted'],1)
                    conv.reload();self.assertEqual(conv.lead,lead);self.assertTrue(conv.last_message_at)
                    self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':conv.name,'direction':'Inbound'}),2)
                    self.assertTrue(all(m.message_by_mid(conv,mid) for mid in mids))
                    self.assertEqual(frappe.session.user,'Guest')
                finally:frappe.set_user(actor)


    def test_deleted_mid_does_not_recreate_but_same_peer_new_mid_is_allowed(self):
        from hasaki_social_inbox import messenger_events as m
        import time
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            account='rollback-page-'+uuid.uuid4().hex;peer='rollback-peer-'+uuid.uuid4().hex;mid=uuid.uuid4().hex
            tomb=m.deleted_message_key(account,peer,mid)
            row=frappe.get_doc({'doctype':m.EVENT,'name':tomb,'event_key':tomb,'event_type':'deleted_message','provider_account_id':account,'external_user_id':'','occurred_ms':'0','processing_status':'Ignored','event_data':'{}'})
            row.flags.name_set=True;s.internal(row).insert(ignore_permissions=True)
            def incoming(message_id,echo=False):
                return {'object':'page','entry':[{'id':account,'messaging':[{'sender':{'id':account if echo else peer},'recipient':{'id':peer if echo else account},'timestamp':int(time.time()*1000),'message':{'mid':message_id,'text':'Rollback-only exact message tombstone','is_echo':echo}}]}]}
            actor=frappe.session.user
            try:
                frappe.set_user('Guest')
                self.assertEqual(m.process(incoming(mid),account)['accepted'],0)
                self.assertEqual(m.process(incoming(mid,True),account)['accepted'],0)
                self.assertFalse(frappe.db.exists(s.CONVERSATION,s.key('Facebook',account,peer)))
                new_mid=uuid.uuid4().hex;self.assertEqual(m.process(incoming(new_mid),account)['accepted'],1)
                conv=m.conversation(account,peer);self.assertTrue(conv.lead);self.assertTrue(m.message_by_mid(conv,new_mid));self.assertFalse(m.message_by_mid(conv,mid))
                self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':conv.name}),1)
            finally:frappe.set_user(actor)

    def test_cod_partial_uncollected_and_failed_never_settle(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            for action,amount in [('delivery',0),('delivery',1),('failed',0)]:
                doc,result,_,_,_=self.checkout();row=frappe.get_doc('HSK Order',result['order'])
                self.login('warehouse');f.fulfill(row.name,'confirm',uuid.uuid4().hex);f.fulfill(row.name,'ship',uuid.uuid4().hex)
                f.fulfill(row.name,action,uuid.uuid4().hex,note='Ngoại lệ giả lập',confirmed_result=1,cod_collected=0,collected_amount=amount)
                row.reload();self.assertEqual(row.status,'Shipping');self.assertEqual(row.payment_status,'Pending')
                self.assertFalse(b.case(doc.lead).get('aftercare_task'));self.assertNotEqual(frappe.db.get_value('CRM Deal',doc.deal,'status'),'Won')
                self.assertEqual(frappe.db.count('HSK Payment',{'order':row.name,'status':'Paid'}),0)

    def test_five_role_order_payment_and_chat_separation(self):
        from hasaki_social_inbox import business_policy as policy,workspace
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,result,_,_,_=self.checkout();order=result['order']
            self.login('sales')
            with self.assertRaises(frappe.PermissionError):f.fulfill(order,'delivery',uuid.uuid4().hex,note='Không được phép',confirmed_result=1,cod_collected=1,collected_amount='1')
            self.assertFalse(policy.can('fulfill'));self.assertTrue(policy.can('reconcile'))
            self.login('warehouse');projection=workspace.order_record(order)
            self.assertEqual(projection['payment_method'],'COD');self.assertTrue(projection['can_deliver'])
            self.assertNotIn('conversation',projection);self.assertFalse(frappe.has_permission(s.CONVERSATION,'read',doc.name))
            self.assertEqual([v['key'] for v in policy.capabilities()['navigation']],['home','order_read','fulfill','tasks'])
            payment=frappe.get_doc('HSK Payment',result['payment']);payment.amount=1
            with self.assertRaises(frappe.PermissionError):payment.save()
            self.login('marketing');self.assertFalse(frappe.has_permission('HSK Order','read',order));self.assertEqual([v['key'] for v in policy.capabilities()['navigation']],['home','tracking'])
            self.login('cskh');self.assertFalse(policy.can('reconcile'));self.assertFalse(policy.can('fulfill'))
            self.login('manager');self.assertTrue(policy.can('reconcile'));self.assertFalse(policy.can('fulfill'))

    def test_cashier_work_migrates_to_owning_sales_before_disable(self):
        from hasaki_social_inbox.business_setup import migrate
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,result,_,_,_=self.checkout();doc.reload();order=result['order'];owner=frappe.db.get_value('CRM Deal',doc.deal,'deal_owner')
            frappe.set_user('Administrator');cashier='cashier.crm02@hasaki.example'
            if not frappe.db.exists('Role',b.CASHIER):
                frappe.get_doc({'doctype':'Role','role_name':b.CASHIER,'desk_access':1}).insert()
            if not frappe.db.exists('User',cashier):
                frappe.get_doc({'doctype':'User','email':cashier,'first_name':'Historical cashier fixture','enabled':1,'send_welcome_email':0,'user_type':'System User','roles':[{'role':'Sales User'},{'role':b.CASHIER}]}).insert()
            account=frappe.get_doc('User',cashier);account.enabled=1;account.send_welcome_email=0;account.save()
            roles=sorted(r.role for r in account.roles)
            # Native historical assignment fixture, scoped to this rollback Order.
            frappe.get_doc({'doctype':'ToDo','reference_type':'HSK Order','reference_name':order,'allocated_to':cashier,'status':'Open','description':'Historical cashier work migration fixture'}).insert()
            result=migrate()
            self.assertEqual(result['cashiers_disabled'],1)
            self.assertEqual(frappe.db.get_value('User',cashier,'enabled'),0)
            self.assertEqual(sorted(r.role for r in frappe.get_doc('User',cashier).roles),roles)
            self.assertFalse(frappe.db.exists('ToDo',{'allocated_to':cashier,'status':'Open'}))
            self.assertTrue(frappe.db.exists('ToDo',{'reference_type':'HSK Order','reference_name':order,'allocated_to':owner,'status':'Open'}))
            self.assertEqual(frappe.db.get_value('HSK Order',order,'status'),'Pending')
            self.assertEqual(frappe.db.get_value('HSK Order',order,'payment_status'),'Pending')
