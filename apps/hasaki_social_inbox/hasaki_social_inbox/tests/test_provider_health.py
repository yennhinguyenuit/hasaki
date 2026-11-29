import io,time,unittest
from unittest.mock import Mock,patch
import frappe
from hasaki_social_inbox import provider_health as h
from hasaki_social_inbox import adapters

class HealthTests(unittest.TestCase):
    def setUp(self):
        self.cfg={'access_token':'SYNTHETIC_HEALTH_TOKEN','app_secret':'SYNTHETIC_SECRET','account_id':'123','graph_version':'v27.0','enabled':1,'allow_live_send':1}
        frappe.cache.delete_value(h.cache_key(self.cfg))
    def tearDown(self):frappe.cache.delete_value(h.cache_key(self.cfg))
    def test_known_expiry_is_detected_locally(self):
        self.cfg['last_capability_check']={'expires_at':1,'token_valid':True};self.assertEqual(h.failure(self.cfg),'token_expired')
    def test_expired_token_blocks_before_provider_io(self):
        self.cfg['last_capability_check']={'expires_at':1}
        with patch.object(adapters,'config',return_value=self.cfg):
            self.assertFalse(adapters.ready('Facebook'))
            with self.assertRaises(frappe.PermissionError):adapters.configured('Facebook',sending=True)
    def test_webhook_auth_not_blocked_by_outbound_expiry(self):
        self.cfg['last_capability_check']={'expires_at':1}
        with patch.object(adapters,'config',return_value=self.cfg):self.assertEqual(adapters.configured('Facebook',sending=False)['account_id'],'123')
    def test_meta_190_463_maps_to_expired_without_raw_message(self):
        response=Mock(json=Mock(return_value={'error':{'code':190,'error_subcode':463,'message':'SYNTHETIC_PRIVATE_TEXT'}}))
        self.assertEqual(h.classify_response(response,self.cfg),'token_expired');self.assertNotIn('SYNTHETIC',str(h.sending_error(self.cfg)))
    def test_replacement_token_does_not_inherit_old_error(self):
        h.classify_response(Mock(json=Mock(return_value={'error':{'code':190,'error_subcode':463}})),self.cfg)
        self.assertIsNone(h.failure({**self.cfg,'access_token':'SYNTHETIC_REPLACEMENT'}))
    def test_missing_permissions_are_distinct(self):
        self.assertEqual(h.classify_response(Mock(json=Mock(return_value={'error':{'code':200}})),self.cfg),'provider_permission_denied')
    def test_api_access_block_has_specific_message(self):
        self.cfg['last_capability_check']={'token_valid':None,'api_access_blocked':True}
        self.assertEqual(h.failure(self.cfg),'provider_api_blocked');self.assertIn('Alerts',h.sending_error(self.cfg)['message'])
    def test_unknown_body_keeps_generic_safe_category(self):
        self.assertEqual(h.classify_response(Mock(json=Mock(side_effect=ValueError())),self.cfg),'provider_http_rejected')
    def test_nonexpiring_token_not_rejected(self):
        self.cfg['last_capability_check']={'expires_at':0,'token_valid':True};self.assertIsNone(h.failure(self.cfg))
    def test_verified_user_token_blocked_before_send(self):
        self.cfg['last_capability_check']={'token_valid':True,'token_type':'USER','expires_at':int(time.time())+3600};self.assertEqual(h.failure(self.cfg),'page_token_required')
    def test_wrong_app_or_page_blocks_sending(self):
        for field in ('token_app_matches','page_identity_matches','token_page_matches'):
            self.cfg['last_capability_check']={field:False};self.assertEqual(h.failure(self.cfg),'token_identity_mismatch')
    def test_nonexpiring_page_still_checks_data_access_expiry(self):
        self.cfg['last_capability_check']={'expires_at':0,'token_valid':True,'token_type':'PAGE','data_access_expires_at':1};self.assertEqual(h.failure(self.cfg),'token_data_access_expired')

def run():
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(HealthTests))
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'errors':len(result.errors),'failed':len(result.failures),'details':stream.getvalue()}
