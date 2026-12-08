"""Removed channel must fail closed without network, storage or transactions."""
import io,unittest
from unittest.mock import patch
import frappe
from hasaki_social_inbox import services as s,adapters as a,commerce as c,workflow as w
from hasaki_social_inbox.api import zalo

class RemovedTests(unittest.TestCase):
    def setUp(self):
        self.user=frappe.session.user;frappe.set_user('Administrator')
    def tearDown(self):frappe.set_user(self.user)
    def test_channel_is_messenger_only(self):
        self.assertEqual(s.CHANNELS,('Facebook',))
        with self.assertRaises(frappe.PermissionError):s.check_channel('Zalo')
    def test_all_old_api_methods_denied_without_io(self):
        calls=[lambda:zalo.options(),lambda:zalo.conversations(),lambda:zalo.history('unused'),lambda:zalo.receive_demo('unused','unused','unused'),lambda:zalo.send('unused','unused','unused'),lambda:zalo.update('unused',status='Open')]
        with patch.object(s,'ingest',side_effect=AssertionError('storage forbidden')),patch('requests.post',side_effect=AssertionError('network forbidden')):
            for call in calls:
                with self.assertRaises(frappe.PermissionError):call()
    def test_generic_commerce_and_workflow_cannot_bypass_removal(self):
        for call in (lambda:c.products('unused',channel='Zalo'),lambda:c.orders('unused',channel='Zalo'),lambda:w.summary('unused',channel='Zalo'),lambda:w.create_lead('unused','unused',channel='Zalo'),lambda:c.create_pending_payment('unused','unused',1,channel='Zalo')):
            with self.assertRaises(frappe.PermissionError):call()
    def test_rejected_transaction_does_not_rollback_other_work(self):
        with patch.object(frappe.db,'rollback') as rollback:
            with self.assertRaises(frappe.PermissionError):
                with s.inbound_transaction('Zalo'):self.fail('must not enter')
            rollback.assert_not_called()
    def test_adapter_cannot_load_legacy_config_or_send(self):
        with patch.dict(frappe.conf,{'hasaki_zalo':{'enabled':1,'allow_live_send':1,'access_token':'SYNTHETIC'}}),patch('requests.post') as post:
            with self.assertRaises(frappe.PermissionError):a.config('Zalo')
            with self.assertRaises(frappe.PermissionError):a.deliver('Zalo','unused','unused')
            post.assert_not_called()
    def test_old_page_is_missing(self):
        from hasaki_social_inbox.www.hasaki_zalo import get_context
        with self.assertRaises(frappe.DoesNotExistError):get_context(frappe._dict())
    def test_webhook_returns_gone_without_parsing_body(self):
        from hasaki_social_inbox.webhooks import zalo as webhook
        frappe.set_user('Guest');response=webhook()
        self.assertEqual(response.status_code,410);self.assertEqual(response.get_data(),b'Endpoint removed')
    def test_source_has_no_zalo_transport(self):
        from pathlib import Path
        self.assertFalse(Path(frappe.get_app_path('hasaki_social_inbox','adapters','zalo.py')).exists())

def run():
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RemovedTests))
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'errors':len(result.errors),'failed':len(result.failures),'details':stream.getvalue()}
