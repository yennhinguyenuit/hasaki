"""Isolated DEMO must use native A4.8 records without any provider call."""
import unittest
import uuid
from unittest.mock import patch
import frappe
from hasaki_social_inbox import services as s, commerce as c, workflow as w


class OfflineDemoTests(unittest.TestCase):
    def setUp(self):
        self.user=frappe.session.user;frappe.set_user('Administrator');frappe.db.savepoint('offline_demo_case')
        self.config=patch.dict(frappe.conf,hasaki_social_demo_enabled=1,hasaki_handoff_demo_site=1);self.config.start()
        peer='demo-test-'+uuid.uuid4().hex
        row=s.ingest('Facebook','demo-facebook',peer,peer,peer,'TEST offline inbound',demo=True)
        self.doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
        self.doc.customer=frappe.get_doc({'doctype':'Contact','first_name':'TEST - DEMO Offline'}).insert().name
        s.internal(self.doc).save(ignore_permissions=True)
        product=frappe.get_all('CRM Product',filters={'disabled':0},pluck='name',limit=1)[0]
        self.items=[{'product':product,'qty':1}];self.rid=uuid.uuid4().hex

    def tearDown(self):
        self.config.stop();frappe.db.rollback(save_point='offline_demo_case');frappe.set_user(self.user);frappe.realtime.clear_realtime_log()

    def create(self):
        preview=c.preview_order(self.doc.name,self.items,1)
        return c._create_order(self.doc.name,self.items,preview['preview_token'],self.rid,1)

    def test_demo_order_native_controller_and_pending_payment_are_idempotent(self):
        a=self.create();b=self.create();self.assertEqual(a['order'],b['order']);self.assertTrue(b['duplicate'])
        row=frappe.get_doc('HSK Order',a['order']);self.assertTrue(row.integration_key.startswith('social:demo:'))
        self.assertEqual(row.source_store,'Messenger TEST - DEMO');self.assertEqual(len(row.status_history),1)
        p=c._create_pending_payment(self.doc.name,row.name,1);again=c._create_pending_payment(self.doc.name,row.name,1)
        self.assertEqual(p['payment'],again['payment']);self.assertTrue(again['duplicate']);self.assertEqual(p['status'],'Pending')
        self.assertEqual(frappe.db.get_value('HSK Order',row.name,'payment_status'),'Pending')

    def test_unmarked_site_cannot_create_demo_order(self):
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0):
            with self.assertRaises(frappe.ValidationError):self.create()

    def test_non_test_contact_cannot_create_demo_order(self):
        self.doc.customer=frappe.get_doc({'doctype':'Contact','first_name':'Ordinary Synthetic Contact'}).insert().name
        s.internal(self.doc).save(ignore_permissions=True)
        with self.assertRaises(frappe.ValidationError):self.create()

    def test_demo_disabled_rejects_write(self):
        with patch.dict(frappe.conf,hasaki_social_demo_enabled=0):
            with self.assertRaises(frappe.PermissionError):w.active(self.doc.name,'Facebook',True)

    def test_unmarked_site_rejects_crm_mutation(self):
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0):
            with self.assertRaises(frappe.ValidationError):w.active(self.doc.name,'Facebook',True)

    def acceptance_scope(self):
        from frappe.utils import add_to_date, now_datetime
        now=now_datetime()
        return {'site':frappe.local.site,'peer_prefix':'crm02-'+('a'*32)+'-',
            'users':['Administrator'],'created_after':str(add_to_date(now,seconds=-60)),
            'expires_at':str(add_to_date(now,days=7))}

    def acceptance_doc(self):
        from types import SimpleNamespace
        from frappe.utils import now_datetime
        return SimpleNamespace(platform='Demo',provider_account_id='demo-facebook',demo_channel='Facebook',
            external_user_id='crm02-'+('a'*32)+'-KH01',creation=now_datetime(),customer=None,lead=None,deal=None)

    def test_acceptance_requires_private_grant(self):
        from hasaki_social_inbox import demo_acceptance as a
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0),patch.object(a,'read_grant',return_value={}):
            self.assertFalse(a.permitted(self.acceptance_doc()))

    def test_acceptance_allows_only_approved_demo_peer(self):
        from hasaki_social_inbox import demo_acceptance as a
        doc=self.acceptance_doc()
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0),patch.object(a,'read_grant',return_value=self.acceptance_scope()):
            self.assertTrue(a.permitted(doc));doc.external_user_id='other-peer';self.assertFalse(a.permitted(doc))

    def test_acceptance_rejects_wrong_user_site_or_live_channel(self):
        from hasaki_social_inbox import demo_acceptance as a
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0):
            for change in ({'users':['nobody@hasaki.example']},{'site':'other-site'}):
                with patch.object(a,'read_grant',return_value={**self.acceptance_scope(),**change}):self.assertFalse(a.permitted(self.acceptance_doc()))
            doc=self.acceptance_doc();doc.platform='Facebook'
            with patch.object(a,'read_grant',return_value=self.acceptance_scope()):self.assertFalse(a.permitted(doc))

    def test_acceptance_rejects_expired_or_unbounded_grant(self):
        from hasaki_social_inbox import demo_acceptance as a
        from frappe.utils import add_to_date,now_datetime
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0):
            for expiry in (str(add_to_date(now_datetime(),seconds=-1)),str(add_to_date(now_datetime(),days=30))):
                with patch.object(a,'read_grant',return_value={**self.acceptance_scope(),'expires_at':expiry}):self.assertFalse(a.permitted(self.acceptance_doc()))

    def test_acceptance_never_authorizes_old_contact_even_with_test_name(self):
        from hasaki_social_inbox import demo_acceptance as a
        from frappe.utils import add_to_date,now_datetime
        doc=self.acceptance_doc();doc.customer='old-test-contact'
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0),patch.object(a,'read_grant',return_value=self.acceptance_scope()),patch.object(frappe.db,'get_value',return_value=frappe._dict(first_name='TEST - DEMO Old',creation=add_to_date(now_datetime(),days=-1))):
            self.assertFalse(a.permitted(doc))

    def test_acceptance_never_authorizes_existing_conversation(self):
        from hasaki_social_inbox import demo_acceptance as a
        from frappe.utils import add_to_date,now_datetime
        doc=self.acceptance_doc();doc.creation=add_to_date(now_datetime(),days=-1)
        with patch.dict(frappe.conf,hasaki_handoff_demo_site=0),patch.object(a,'read_grant',return_value=self.acceptance_scope()):self.assertFalse(a.permitted(doc))

    def test_text_never_calls_provider_and_duplicate_is_single_message(self):
        with patch('hasaki_social_inbox.adapters.messenger.send',side_effect=AssertionError('No Meta in DEMO')):
            a=s.send('Facebook',self.doc.name,'TEST offline reply',self.rid)
            b=s.send('Facebook',self.doc.name,'TEST offline reply',self.rid)
        self.assertEqual(a['name'],b['name']);self.assertTrue(b['duplicate']);self.assertTrue(a['demo'])
        self.assertEqual(a['delivery_status'],'Sent')

    def test_invalid_file_rejected_before_provider_or_file_creation(self):
        from hasaki_social_inbox.attachments import send_binary
        with patch('hasaki_social_inbox.attachments.provider_send',side_effect=AssertionError('No Meta in DEMO')):
            with self.assertRaises(frappe.ValidationError):send_binary(self.doc.name,b'<html>bad</html>','bad.png',self.rid)

    def test_manager_uses_parent_scoped_comments_without_global_comment_role(self):
        lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'TEST - DEMO Permissions','source':'Facebook','lead_owner':'manager@hasaki.example'}).insert()
        from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
        deal=convert_to_deal(lead.name,existing_contact=self.doc.customer,if_converted='Return Existing')
        self.doc.lead,self.doc.deal=lead.name,deal;s.internal(self.doc).save(ignore_permissions=True)
        frappe.set_user('manager@hasaki.example')
        preview=w.preview_quote(self.doc.name,self.items,1)
        quote=w._save_quote(self.doc.name,self.items,preview['preview_token'],self.rid,1)
        self.assertEqual(w.read_quote(self.doc,quote['quote'])['deal'],deal)
        self.assertIn(quote['quote'],[v.name for v in w.summary(self.doc.name)['quotes']])
        note=w._add_note(self.doc.name,'TEST - DEMO scoped note',uuid.uuid4().hex)
        from hasaki_social_inbox.workspace import detail
        self.assertIn(note['name'],[v['name'] for v in detail(self.doc.name)['notes']])
        from hasaki_social_inbox.tracking import dashboard
        result=dashboard(frappe.utils.today(),frappe.utils.today(),'demo')
        self.assertEqual(result['period']['scope'],'demo')
        self.assertTrue(any(row['quotes'] for row in result['products']))
