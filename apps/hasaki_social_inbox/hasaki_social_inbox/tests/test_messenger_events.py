"""Transaction-isolated synthetic fixtures; no provider calls/config replacement."""
import io
import json
import time
import unittest
import uuid
from contextlib import contextmanager
from unittest.mock import patch

import frappe
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request
from hasaki_social_inbox import messenger_events as m, services as s


class MessengerEventTests(unittest.TestCase):
    def setUp(self):
        self.user = frappe.session.user
        frappe.set_user('Administrator')
        self.account = 'test-page-' + uuid.uuid4().hex
        self.peer = 'test-peer-' + uuid.uuid4().hex
        self.ts = int(time.time()*1000)
        frappe.db.savepoint('messenger_event_test')

    def tearDown(self):
        frappe.db.rollback(save_point='messenger_event_test')
        frappe.set_user(self.user)

    def event(self, key, value, offset=0, page=False, **extra):
        return dict(sender={'id':self.account if page else self.peer},
                    recipient={'id':self.peer if page else self.account}, timestamp=self.ts+offset,
                    **{key:value}, **extra)

    def take(self, event, field=None):
        return m.record_event(self.account,event,field)

    def message(self, mid='mid1', text='Original', **kwargs):
        self.take(self.event('message',dict(mid=mid,text=text,**kwargs)))
        return self.doc(mid)

    def echo(self, mid='out1', offset=0, **kwargs):
        self.take(self.event('message',dict(mid=mid,text='Page message',is_echo=True,**kwargs),offset,page=True))
        return self.doc(mid)

    def conv(self):
        return m.conversation(self.account,self.peer)

    def doc(self, mid):
        return m.message_by_mid(self.conv(),mid)

    def test_text_and_attachments_only(self):
        url='https://scontent.xx.fbcdn.net/file.jpg?sig=synthetic'
        self.take(self.event('message',{'mid':'photo','attachments':[{'type':'image','payload':{'url':url,'unneeded':'discard'}}]}))
        doc=self.doc('photo')
        self.assertEqual(doc.message_content,'[Attachment]')
        self.assertEqual(json.loads(doc.attachments_json),[{'type':'image','url':url}])
        self.assertFalse(self.conv().customer);self.assertFalse(self.conv().lead)

    def test_attachment_all_types(self):
        kinds=['image','audio','video','file','location','fallback','template','unknown']
        values=m.attachments([{'type':x,'payload':{'coordinates':{'lat':1},'url':'http://127.0.0.1/private'}} for x in kinds])
        self.assertEqual(len(values),8);self.assertTrue(all(v['url']=='' for v in values))
        self.assertEqual(values[-1]['type'],'unsupported')

    def test_unsafe_media_never_retained(self):
        for url in ['javascript:alert(1)','data:image/png;base64,AA','https://fbcdn.net.evil.test/x','https://fbcdn.net@evil.test/x','https://127.0.0.1/x','https://fbcdn.net:444/x','https://fbcdn.net/x?access_token=secret','https://evil.test/x']:
            self.assertEqual(m.media_url(url),'')

    def test_echo_page_suite_and_duplicate_mid(self):
        first=self.echo();self.echo()
        self.take(self.event('message',{'mid':'out1','text':'Page message','is_echo':True},offset=100,page=True))
        self.assertEqual(first.direction,'Outbound')
        self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':self.conv().name}),1)

    def test_echo_api_reservation_before_send_response(self):
        self.message()
        k=s.key('reserved',self.account)
        doc=frappe.get_doc(dict(doctype=s.MESSAGE,message_key=k,conversation=self.conv().name,
            external_message_id='request-1',direction='Outbound',message_content='Page message',sent_at=m.provider_time(self.ts),delivery_status='Pending'))
        s.internal(doc).insert(ignore_permissions=True)
        echoed=self.echo(metadata=m.echo_metadata(k))
        self.assertEqual(echoed.name,k);self.assertEqual(echoed.delivery_status,'Sent')
        self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':self.conv().name}),2)

    def test_forged_echo_metadata_cannot_claim_reservation(self):
        self.assertIsNone(m.echo_reservation('HSK1:'+('a'*64)+':'+('b'*64)))

    def test_read_before_echo_is_replayed(self):
        self.take(self.event('read',{'watermark':self.ts+1000},1000))
        self.assertIsNone(self.conv())
        doc=self.echo()
        self.assertEqual(doc.delivery_status,'Read')
        self.assertEqual(self.doc('out1').read_at_ms,str(self.ts+1000))

    def test_receipts_monotonic_and_only_outbound(self):
        self.message();self.echo()
        self.take(self.event('read',{'watermark':self.ts+500},500))
        self.take(self.event('delivery',{'mids':['out1'],'watermark':self.ts+200},600))
        self.assertEqual(self.doc('out1').delivery_status,'Read')
        self.assertEqual(self.doc('mid1').delivery_status,'Received')
        self.assertEqual(self.conv().read_watermark,str(self.ts+500))

    def test_delivery_mids_before_echo(self):
        self.take(self.event('delivery',{'mids':['out1']},100))
        self.echo();self.assertEqual(self.doc('out1').delivery_status,'Delivered')

    def test_documented_delivery_without_top_level_timestamp(self):
        self.echo()
        event=self.event('delivery',{'mids':['out1'],'watermark':self.ts+100})
        del event['timestamp'];self.take(event)
        self.assertEqual(self.doc('out1').delivery_status,'Delivered')

    def test_partial_delivery_mids_remain_pending(self):
        self.echo()
        self.take(self.event('delivery',{'mids':['out1','out2']},100))
        pending=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account,'processing_status':'Pending'},fields=['event_data'])
        self.assertEqual(json.loads(pending[0].event_data)['mids'],['out2'])
        self.echo('out2',50);self.assertEqual(self.doc('out2').delivery_status,'Delivered')

    def test_read_watermark_does_not_mark_future_message(self):
        self.take(self.event('read',{'watermark':self.ts+100},100))
        self.echo(offset=200);self.assertEqual(self.doc('out1').delivery_status,'Sent')

    def test_edits_before_message_and_out_of_order(self):
        self.take(self.event('message_edit',{'mid':'mid1','text':'Version 2','num_edit':2},200))
        self.take(self.event('message_edit',{'mid':'mid1','text':'Version 1','num_edit':1},100))
        doc=self.message()
        self.assertEqual(doc.message_content,'Original')
        self.assertEqual(self.doc('mid1').edited_content,'Version 2')
        self.assertEqual(self.doc('mid1').edit_version,2)

    def test_edit_empty_text_is_supported(self):
        self.message();self.take(self.event('message_edit',{'mid':'mid1','text':'','num_edit':1},1))
        self.assertEqual(self.doc('mid1').edited_content,'')
        self.assertEqual(self.doc('mid1').edit_version,1)

    def test_edit_actor_direction_checked(self):
        self.echo();self.take(self.event('message_edit',{'mid':'out1','text':'Forged','num_edit':1},1))
        self.assertFalse(self.doc('out1').edit_version)

    def test_page_edit_outbound(self):
        self.echo();self.take(self.event('message_edit',{'mid':'out1','text':'Updated by Page','num_edit':1},1,page=True))
        self.assertEqual(self.doc('out1').edited_content,'Updated by Page')

    def test_reactions_before_message_remove_tombstone(self):
        self.take(self.event('reaction',{'mid':'mid1','action':'unreact'},300))
        self.take(self.event('reaction',{'mid':'mid1','action':'react','emoji':'👍'},100))
        self.message()
        values=json.loads(self.doc('mid1').reactions_json)
        self.assertEqual(values['Customer']['action'],'unreact')

    def test_reactions_independent_page_customer(self):
        self.message()
        for page,emoji in [(False,'👍'),(True,'❤️')]:
            self.take(self.event('reaction',{'mid':'mid1','action':'react','emoji':emoji},10,page=page))
        self.assertEqual(len(json.loads(self.doc('mid1').reactions_json)),2)

    def test_unknown_events_ack_without_new_message(self):
        self.take(self.event('optin',{'ref':'sensitive-email@example.invalid'}))
        self.assertIsNone(self.conv())
        row=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account},fields=['event_type','event_data'])[0]
        self.assertEqual(row.event_type,'unsupported');self.assertEqual(row.event_data,'{}')

    def test_replay_dedup(self):
        event=self.event('message',{'mid':'mid1','text':'Original'})
        self.assertTrue(self.take(event));self.assertFalse(self.take(event))
        self.assertEqual(frappe.db.count(m.EVENT,{'provider_account_id':self.account}),1)

    def test_batch_multiple_messages_and_page_changes(self):
        msg=self.event('message',{'mid':'mid1','text':'One'})
        change={'field':'message_reactions','value':self.event('reaction',{'mid':'mid1','action':'react','emoji':'👍'},10)}
        result=m.process({'object':'page','entry':[{'id':self.account,'messaging':[msg],'changes':[change]}]},self.account)
        self.assertEqual(result['accepted'],2)
        self.assertIn('👍',self.doc('mid1').reactions_json)

    def test_entire_batch_wrong_page_rejected_before_writes(self):
        before=frappe.db.count(m.EVENT)
        with self.assertRaises(m.InvalidEvent):
            m.process({'object':'page','entry':[{'id':self.account,'messaging':[self.event('message',{'mid':'a','text':'Hi'})]},{'id':'other'}]},self.account)
        self.assertEqual(frappe.db.count(m.EVENT),before)

    def test_wrong_participant_does_not_write_message(self):
        event=self.event('message',{'mid':'mid1','text':'Wrong'})
        event['recipient']['id']='wrong-page';self.take(event)
        self.assertIsNone(self.conv())

    def test_edit_cannot_cross_conversation(self):
        self.message();self.peer='another-peer'
        self.take(self.event('message_edit',{'mid':'mid1','text':'Wrong','num_edit':10},10))
        self.assertEqual(frappe.db.count(s.MESSAGE,{'edited_content':'Wrong'}),0)

    def test_same_mid_from_other_peer_does_not_create_extra_conversation(self):
        first=self.message();name=self.conv().name
        self.peer='another-peer';self.take(self.event('message',{'mid':'mid1','text':'Wrong peer'}))
        self.assertIsNone(self.conv())
        self.assertEqual(frappe.db.get_value(s.MESSAGE,first.name,'conversation'),name)

    def test_referral_no_lead_no_freeform_personal_data(self):
        before=frappe.db.count('CRM Lead');self.message()
        self.take(self.event('referral',{'source':'ADS','type':'OPEN_THREAD','ad_id':'123','ref':'private-address@example.invalid','referer_uri':'https://example.invalid/?email=private'},100))
        data=json.loads(self.conv().last_referral_json)
        self.assertEqual(data['source'],'ADS');self.assertIn('ref_hash',data)
        self.assertNotIn('private',dumped:=json.dumps(data));self.assertEqual(frappe.db.count('CRM Lead'),before)

    def test_message_referral_combination(self):
        self.take(self.event('message',{'mid':'m','text':'Hello'},referral={'source':'SHORTLINK','type':'OPEN_THREAD','ref':'campaign'}))
        self.assertEqual(json.loads(self.conv().last_referral_json)['source'],'SHORTLINK')

    def test_meta_documented_nested_message_referral(self):
        self.message(referral={'source':'ADS','type':'OPEN_THREAD','ad_id':'456'})
        self.assertEqual(json.loads(self.conv().last_referral_json)['ad_id'],'456')

    def test_sticker_transition_and_admin_text_notification(self):
        self.assertEqual(m.attachments([{'type':'sticker','payload':{'url':'https://scontent.xx.fbcdn.net/s.png','sticker_id':123}}])[0]['type'],'sticker')
        self.take(self.event('message',{'admin_text':'payment made','handoff_reason':'payment_received'}))
        self.assertIsNone(self.conv())

    def test_postback_no_message_or_order_mutation(self):
        before=frappe.db.count('HSK Order');self.message()
        self.take(self.event('postback',{'payload':'CONFIRM_ORDER:anything','title':'Confirm'},10))
        self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':self.conv().name}),1)
        self.assertEqual(json.loads(self.conv().last_postback_json)['intent'],'button')
        self.assertEqual(frappe.db.count('HSK Order'),before)

    def test_postback_before_message_and_nested_referral(self):
        self.take(self.event('postback',{'payload':'start','referral':{'source':'SHORTLINK','type':'OPEN_THREAD'}},10))
        self.assertIsNone(self.conv());self.message()
        self.assertEqual(json.loads(self.conv().last_referral_json)['source'],'SHORTLINK')

    def test_leadgen_feedback_deferred_and_data_minimized(self):
        for kind,data in [('leadgen',{'page_id':self.account,'leadgen_id':'123','form_id':'456','field_data':[{'name':'phone','values':['secret']}]}),('messaging_feedback',{'text':'sensitive'}),('messaging_in_thread_lead_form_submit',{'form_data':{'phone':'secret'}})]:
            self.take(data,kind)
        self.assertIsNone(self.conv())
        rows=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account},fields=['processing_status','event_data'])
        self.assertTrue(all(r.processing_status=='Deferred' for r in rows))
        self.assertNotIn('secret',json.dumps(rows))

    def test_standby_never_becomes_message(self):
        m.process({'object':'page','entry':[{'id':self.account,'standby':[self.event('message',{'mid':'a','text':'Hi'})]}]},self.account)
        self.assertIsNone(self.conv())

    def test_standby_echo_is_passively_synchronized(self):
        m.process({'object':'page','entry':[{'id':self.account,'standby':[self.event('message',{'mid':'out1','text':'Business Suite','is_echo':True},page=True)]}]},self.account)
        self.assertEqual(self.doc('out1').direction,'Outbound')

    def test_feedback_before_echo_and_out_of_order(self):
        self.take(self.event('response_feedback',{'mid':'out1','feedback':'Bad response'},300))
        self.take(self.event('response_feedback',{'mid':'out1','feedback':'Good response'},100))
        self.echo()
        self.assertEqual(json.loads(self.doc('out1').feedback_json)['feedback'],'Bad response')
        self.assertEqual(frappe.db.count(s.MESSAGE,{'conversation':self.conv().name}),1)

    def test_feedback_does_not_change_inbound_or_store_arbitrary_text(self):
        self.message()
        self.take(self.event('response_feedback',{'mid':'mid1','feedback':'Bad response'},100))
        self.assertFalse(self.doc('mid1').feedback_json)
        self.take(self.event('response_feedback',{'mid':'mid1','feedback':'private freeform text'},200))
        rows=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account},pluck='event_data')
        self.assertNotIn('private freeform text',str(rows))

    def test_postback_user_ref_not_treated_as_psid(self):
        event=self.event('postback',{'payload':'button'});event['sender']={'user_ref':'plugin-ref'}
        self.take(event);self.assertIsNone(self.conv())
        row=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account},fields=['event_type','processing_status'])[0]
        self.assertEqual(row.event_type,'postback_user_ref');self.assertEqual(row.processing_status,'Deferred')

    def test_malformed_event_does_not_block_valid_sibling(self):
        m.process({'object':'page','entry':[{'id':self.account,'messaging':[{'message':[]},self.event('message',{'mid':'mid1','text':'Good'})]}]},self.account)
        self.assertEqual(self.doc('mid1').message_content,'Good')

    def test_applied_content_not_duplicated_in_ledger(self):
        self.message()
        rows=frappe.get_all(m.EVENT,filters={'provider_account_id':self.account},pluck='event_data')
        self.assertEqual(rows,['{}'])

    def test_raw_ledger_rest_writes_denied(self):
        doc=frappe.get_doc(dict(doctype=m.EVENT,event_key=s.key(self.account),provider_account_id=self.account,event_type='unsupported',processing_status='Ignored'))
        with self.assertRaises(frappe.PermissionError):doc.insert(ignore_permissions=True)

    def test_ledger_staff_permission_denied(self):
        self.assertFalse(m.event_permission(None,'tuvan@hasaki.example','read'))
        self.assertFalse(m.event_permission(None,'manager@hasaki.example','read'))
        self.assertTrue(m.event_permission(None,'Administrator','read'))

    def test_order_payload_scoped_expiring_and_requires_verified_contact(self):
        self.message()
        with self.assertRaises(frappe.PermissionError):m.order_confirmation_payload(self.conv().name,'anything')
        self.assertIsNone(m.verify_order_payload('HSK_CONFIRM_V1.bad.bad',self.account,self.peer))

    def test_signed_order_payload_records_only_intent(self):
        self.message()
        order=frappe.get_all('HSK Order',filters={'customer':['is','set']},fields=['name','customer'],limit_page_length=1)[0]
        s.internal(self.conv()).update({'customer':order.customer}).save(ignore_permissions=True)
        before=frappe.get_doc('HSK Order',order.name).as_dict()
        payload=m.order_confirmation_payload(self.conv().name,order.name)['payload']
        self.take(self.event('postback',{'payload':payload},100))
        self.assertEqual(json.loads(self.conv().last_postback_json)['intent'],'order_confirmation')
        self.assertEqual(frappe.get_doc('HSK Order',order.name).as_dict(),before)
        self.assertIsNone(m.verify_order_payload(payload,self.account,'different-customer'))

    def test_zalo_and_demo_untouched(self):
        before={dt:frappe.db.count(dt,{'platform':'Zalo'}) for dt in [s.CONVERSATION]}
        self.message();self.echo()
        self.assertEqual(before,{dt:frappe.db.count(dt,{'platform':'Zalo'}) for dt in before})


def run():
    frappe.db.rollback()
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MessengerEventTests))
    frappe.db.rollback()
    report={'run':result.testsRun,'passed':result.testsRun-len(result.failures)-len(result.errors),'failures':len(result.failures),'errors':len(result.errors),'output':stream.getvalue()}
    return report
