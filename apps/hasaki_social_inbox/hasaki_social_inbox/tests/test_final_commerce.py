"""Final commerce acceptance on independent site; rollback and no provider I/O."""
import io,uuid
from decimal import Decimal
from unittest.mock import patch
import frappe
from hasaki_social_inbox.tests import test_messenger_sales_flow as base
from hasaki_social_inbox import quotations as q,documents as d,shipping_extraction as extract,workflow as w,crm02 as b,sales_checkout as x,social_flow as flow,aftercare,services as s


class FinalCommerceTests(base.MessengerSalesFlowTests):
    def test_quote_without_contact_deal_revision_png_and_checkout_discount(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,_=self.customer();before={dt:frappe.db.count(dt) for dt in ('Contact','CRM Deal','HSK Order','HSK Payment')}
            kwargs=dict(conversation=doc.name,items=self.items,discount_percent=10,shipping_total=10000,validity_days=7,notes='Tư vấn theo nhu cầu')
            preview=q.preview(**kwargs);request=uuid.uuid4().hex
            saved=q.save(**kwargs,preview_token=preview['preview_token'],request_id=request)
            self.assertEqual(before,{dt:frappe.db.count(dt) for dt in before});self.assertTrue(q.save(**kwargs,preview_token=preview['preview_token'],request_id=request)['duplicate'])
            revised=dict(kwargs,items=[dict(self.items[0],qty=2)])
            v2=q.save(**revised,preview_token=q.preview(**revised)['preview_token'],request_id=uuid.uuid4().hex)
            self.assertEqual(v2['revision'],2);self.assertEqual(len(w.summary(doc.name)['quotes']),2)
            record,png=q.get_artifact(doc,saved['quote']);self.assertTrue(png.startswith(b'\x89PNG'))
            from PIL import Image
            with Image.open(io.BytesIO(png)) as image:self.assertEqual(image.width,1080);self.assertGreater(image.height,500)
            self.assertEqual(q.get_artifact(doc,saved['quote'])[1],png)
            values=x.prepare(doc.name)['customer'];values.update(customer_name='Người mua kiểm thử',phone='0900000099',address_line1='Số 12 Đường Kiểm Thử',ward='Phường Mẫu',district='Quận Mẫu',city='Thành phố Mẫu')
            args=dict(conversation=doc.name,items=self.items,values=values,quote=saved['quote'],shipping_total=10000,payment_method='COD',is_test=1)
            result=x.confirm(**args,preview_token=x.preview(**args)['preview_token'],request_id=uuid.uuid4().hex,customer_confirmed=1)
            order=frappe.get_doc('HSK Order',result['order']);self.assertEqual(Decimal(str(order.grand_total)),Decimal(preview['preview']['grand_total']))
            self.assertGreater(order.discount_total,0);self.assertEqual(q.read(frappe.get_doc('HSK Social Conversation',doc.name),saved['quote'])['revision'],1)
            address=frappe.get_doc('Address',result['address']);self.assertIn('Phường Mẫu',address.address_line2)

    def test_quote_tamper_cross_conversation_and_send_image_dedup_key(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,_=self.customer();preview=q.preview(doc.name,self.items)
            with self.assertRaises(frappe.ValidationError):q.save(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex,discount_percent=5)
            saved=q.save(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex)
            other,_=self.customer()
            with self.assertRaises(frappe.PermissionError):q.read(other,saved['quote'])
            with patch('hasaki_social_inbox.attachments.send_binary',return_value={'delivery_status':'Sent'}) as send:
                q.send(doc.name,saved['quote'],uuid.uuid4().hex,1);q.send(doc.name,saved['quote'],uuid.uuid4().hex,1)
                self.assertEqual(send.call_args_list[0].args[3],send.call_args_list[1].args[3]);self.assertTrue(send.call_args.args[2].endswith('.png'))

    def test_local_extraction_multiple_messages_conflicts_and_no_mutation(self):
        rows=[{'name':'one','text':'Mình tên là Nguyễn An. Người nhận: Nguyễn An'}, {'name':'two','text':'SĐT 0900 000 099, email demo@example.invalid'},
            {'name':'three','text':'Địa chỉ: 12 Đường Kiểm Thử, Phường Mẫu, Quận Mẫu, Thành phố Mẫu'}, {'name':'four','text':'Mình thanh toán COD. Ghi chú: gọi trước khi giao'}]
        parsed=extract.parse(rows);self.assertEqual(parsed['suggestions']['phone'],'0900000099');self.assertEqual(parsed['suggestions']['ward'],'Phường Mẫu');self.assertEqual(parsed['suggestions']['address_line1'],'12 Đường Kiểm Thử');self.assertEqual(parsed['suggestions']['payment_method'],'COD')
        self.assertNotIn('phone',extract.parse(rows+[{'name':'five','text':'Đổi số 0900000088'}])['suggestions'])
        self.assertIsNone(extract.phone('123456'))
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,_=self.customer();before=x.draft(doc)
            with patch.object(frappe,'get_all',wraps=frappe.get_all):result=extract.extract(doc.name)
            self.assertEqual(x.draft(doc),before);self.assertFalse(result['writes_performed']);self.assertEqual(result['engine'],'local_rules')

    def test_full_cod_documents_and_aftercare_exactly_once(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,result,_,_,_=self.checkout();order=result['order'];row=frappe.get_doc('HSK Order',order)
            for extension in ('png','pdf'):
                record,data=d.order_artifact(row,'created',extension);self.assertTrue(data.startswith(b'\x89PNG' if extension=='png' else b'%PDF-'))
            with self.assertRaises(frappe.ValidationError):d.order_artifact(row,'paid','png')
            self.login('warehouse');flow.fulfill(order,'confirm',uuid.uuid4().hex);flow.fulfill(order,'ship',uuid.uuid4().hex)
            flow.fulfill(order,'delivery',uuid.uuid4().hex,note='Thực hành',confirmed_result=1,cod_collected=1,collected_amount=str(row.grand_total));row.reload()
            task=b.read_record('Task','aftercare:'+order);self.assertTrue(task)
            self.assertEqual(__import__('hasaki_social_inbox.social_roles',fromlist=['persona']).persona(task['assigned_to']),'care')
            frappe.set_user('Administrator')
            for event in ('paid','completed'):
                for extension in ('png','pdf'):
                    record,data=d.order_artifact(row,event,extension);self.assertTrue(data)
                    self.assertTrue(record['snapshot']['payments'])
            self.assertEqual(len(d.history(order)),6)
            frappe.set_user(task['assigned_to']);tasks=aftercare.listing();self.assertIn(str(task['task']),[t['name'] for t in tasks])
            outcome=aftercare.complete(task['task'],'Đã hướng dẫn sử dụng và ghi nhận hài lòng');self.assertEqual(outcome['status'],'Done')
            self.assertTrue(aftercare.complete(task['task'],'Đã hướng dẫn sử dụng và ghi nhận hài lòng')['duplicate'])
            self.assertNotEqual(frappe.db.get_value('HSK Social Conversation',doc.name,'assigned_to'),frappe.session.user)

    def test_quote_png_many_products_and_html_escaping(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,_=self.customer();items=[{'product':name,'qty':2} for name in frappe.get_all('CRM Product',filters={'disabled':0,'standard_rate':['>',0]},pluck='name',limit=8)]
            kwargs=dict(conversation=doc.name,items=items,notes='<script>alert(1)</script> Tư vấn nhiều sản phẩm')
            saved=q.save(**kwargs,preview_token=q.preview(**kwargs)['preview_token'],request_id=uuid.uuid4().hex)
            value=q.document(q.read(doc,saved['quote']));self.assertNotIn('<script>',d.html(value));self.assertIn('&lt;script&gt;',d.html(value))
            _,data=q.get_artifact(doc,saved['quote']);self.assertLess(len(data),10*1024*1024)

    def test_optional_existing_deal_can_receive_a_new_quote(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1}):
            doc,_=self.customer();x.qualify(doc.name,1);doc.reload();self.assertTrue(doc.deal)
            preview=q.preview(doc.name,self.items);saved=q.save(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex)
            self.assertEqual(q.read(doc,saved['quote'])['deal'],doc.deal)

    def test_tracking_counts_quote_before_deal_and_signed_practice_cohort(self):
        from hasaki_social_inbox import tracking
        from frappe.utils import today
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,_=self.customer();self.login('manager')
            before=tracking.dashboard(today(),today(),scope='demo')
            baseline=next((row['quotes'] for row in before['products'] if row['name']==self.items[0]['product']),0)
            for _ in range(2):
                preview=q.preview(doc.name,self.items);q.save(doc.name,self.items,preview['preview_token'],uuid.uuid4().hex)
            current=tracking.dashboard(today(),today(),scope='demo')
            self.assertEqual(next(row['quotes'] for row in current['products'] if row['name']==self.items[0]['product']),baseline+2)
            doc,_=self.customer(live=True);values=x.prepare(doc.name)['customer'];values.update(phone='0900000099',address_line1='Địa chỉ kiểm thử',city='Thành phố kiểm thử')
            args=dict(conversation=doc.name,items=self.items,values=values,is_test=1)
            result=x.confirm(**args,preview_token=x.preview(**args)['preview_token'],request_id=uuid.uuid4().hex,customer_confirmed=1)
            self.assertTrue(tracking.is_test_conversation(frappe.get_doc('HSK Social Conversation',doc.name)))

    def test_cod_recovery_after_previous_incomplete_delivery(self):
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            for scenario in ('partial','uncollected','failed'):
                doc,result,_,_,_=self.checkout();order=result['order'];row=frappe.get_doc('HSK Order',order)
                self.login('warehouse');flow.fulfill(order,'confirm',uuid.uuid4().hex);flow.fulfill(order,'ship',uuid.uuid4().hex)
                flow.fulfill(order,'failed' if scenario=='failed' else 'delivery',uuid.uuid4().hex,note='Chưa thu đủ',confirmed_result=1,cod_collected=0,collected_amount=str(row.grand_total-1000) if scenario=='partial' else '0')
                self.assertEqual(frappe.db.get_value('HSK Order',order,'payment_status'),'Pending')
                flow.fulfill(order,'delivery',uuid.uuid4().hex,note='Đã giao và thu đủ',confirmed_result=1,cod_collected=1,collected_amount=str(row.grand_total))
                self.assertEqual(frappe.db.get_value('HSK Order',order,'status'),'Completed');self.assertEqual(b.delivery(order)['note'],'Đã giao và thu đủ')
                self.assertEqual(frappe.db.count('HSK Payment',{'order':order,'status':'Paid'}),1)
                self.assertTrue(b.read_record('Task','aftercare:'+order))

    def test_next_journey_preserves_quotes_without_reusing_them(self):
        from hasaki_social_inbox import workspace
        with patch.dict(frappe.conf,{'hasaki_messenger_sales_flow':1,'hasaki_social_sales_led':1,'hasaki_social_payment_simulation':1}):
            doc,_=self.customer();saved=q.save(doc.name,self.items,q.preview(doc.name,self.items)['preview_token'],uuid.uuid4().hex)
            old_lead=doc.lead
            values=x.prepare(doc.name)['customer'];values.update(phone='0900000099',address_line1='Địa chỉ thử',city='Thành phố thử')
            args=dict(conversation=doc.name,items=self.items,values=values)
            result=x.confirm(**args,preview_token=x.preview(**args)['preview_token'],request_id=uuid.uuid4().hex,customer_confirmed=1)
            self.login('warehouse');flow.fulfill(result['order'],'confirm',uuid.uuid4().hex);flow.fulfill(result['order'],'ship',uuid.uuid4().hex);flow.fulfill(result['order'],'delivery',uuid.uuid4().hex,note='Hoàn tất thực hành',confirmed_result=1,cod_collected=1,collected_amount=str(frappe.db.get_value('HSK Order',result['order'],'grand_total')))
            frappe.set_user('Administrator')
            s.ingest('Facebook','demo-facebook',doc.external_user_id,doc.external_user_id,uuid.uuid4().hex,'Tôi muốn mua thêm sản phẩm',demo=True)
            doc.reload();self.assertNotEqual(doc.lead,old_lead);frappe.set_user(doc.assigned_to)
            self.assertEqual(q.read(doc,saved['quote'])['lead'],old_lead)
            self.assertFalse(next(v for v in w.summary(doc.name)['quotes'] if v['name']==saved['quote'])['current_journey'])
            with self.assertRaises(frappe.ValidationError):x.cart(doc,self.items,saved['quote'])
            details=workspace.detail(doc.name);self.assertEqual(details['orders'][0]['lead'],old_lead)
