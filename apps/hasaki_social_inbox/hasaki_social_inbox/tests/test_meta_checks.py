import io
import unittest
from unittest.mock import patch,Mock
import frappe
from hasaki_social_inbox import meta_checks as m


class MetaCheckTests(unittest.TestCase):
    def setUp(self):
        self.user=frappe.session.user;frappe.set_user('Administrator')
        self.cfg={'graph_version':'v27.0','account_id':'123','app_id':'456','access_token':'SYNTHETIC_PAGE_TOKEN','app_secret':'SYNTHETIC_APP_SECRET','public_callback_url':'https://synthetic.trycloudflare.com/webhooks/messenger'}
        self.payloads=[{'id':'123'}, {'data':{'is_valid':True,'app_id':'456','profile_id':'123','type':'PAGE','scopes':['pages_messaging','pages_manage_metadata']}},
            {'data':[{'id':'456','subscribed_fields':list(m.FIELDS)}]}, {'data':[{'object':'page','active':True,'callback_url':self.cfg['public_callback_url'],'fields':[{'name':f,'version':'v27.0'} for f in m.FIELDS]}]}]

    def tearDown(self):
        frappe.set_user(self.user)

    def check(self, statuses=None):
        statuses=statuses or [200]*4
        responses=[Mock(status_code=status,headers={'facebook-api-version':'v27.0'},json=Mock(return_value=value)) for status,value in zip(statuses,self.payloads)]
        with patch.object(m,'private_config',return_value=self.cfg),patch.object(m,'read_storage',return_value={}),patch.object(m,'write_storage') as write,patch.object(m.requests,'get',side_effect=responses) as get:
            result=m.check_capabilities()
            self.assertEqual(get.call_count,4)
            self.assertTrue(all(not call.kwargs['allow_redirects'] for call in get.call_args_list))
            self.assertNotIn(self.cfg['access_token'],str(result));self.assertNotIn(self.cfg['app_secret'],str(result))
            self.assertEqual(write.call_count,1)
            return result

    def test_fully_configured_v27_ready_read_only(self):
        result=self.check();self.assertTrue(result['ready']);self.assertFalse(result['message_sent']);self.assertFalse(result['subscription_modified'])

    def test_api_access_block_is_distinct_from_expired_token(self):
        self.payloads[1]={'error':{'code':200,'error_subcode':5258005,'message':'private provider text'}}
        result=self.check([200,400,200,200]);self.assertTrue(result['api_access_blocked']);self.assertIsNone(result['token_valid']);self.assertIsNone(result['permissions']['pages_messaging']);self.assertFalse(result['ready'])

    def test_transport_failure_does_not_claim_token_invalid(self):
        self.payloads[1]={'error':{'code':2}};result=self.check([200,503,200,200]);self.assertIsNone(result['token_valid']);self.assertFalse(result['api_access_blocked'])

    def test_missing_permission_and_unreadable_page_are_distinct(self):
        self.payloads[1]['data']['scopes']=['pages_messaging'];self.payloads[2]={'error':{'code':200,'message':'credential-bearing provider text'}}
        result=self.check([200,200,403,200]);self.assertFalse(result['ready']);self.assertIsNone(result['page_app_subscribed']);self.assertIsNone(result['missing_page_fields']);self.assertNotIn('credential-bearing',str(result))

    def test_wrong_app_or_page_never_ready(self):
        self.payloads[0]['id']='wrong';self.payloads[1]['data']['app_id']='wrong'
        self.assertFalse(self.check()['ready'])

    def test_subscription_version_mismatch_never_ready(self):
        self.payloads[3]['data'][0]['fields'][0]['version']='v26.0'
        self.assertFalse(self.check()['ready'])

    def test_granular_scope_for_other_page_denied(self):
        self.payloads[1]['data']['granular_scopes']=[{'scope':'pages_messaging','target_ids':['999']}]
        self.assertFalse(self.check()['permissions']['pages_messaging'])

    def test_expired_token_never_ready(self):
        self.payloads[1]['data']['expires_at']=1
        self.assertFalse(self.check()['ready'])

    def test_user_token_never_ready(self):
        self.payloads[1]['data']['type']='USER'
        self.assertFalse(self.check()['ready'])

    def test_wrong_profile_id_never_ready(self):
        self.payloads[1]['data']['profile_id']='999'
        self.assertFalse(self.check()['ready'])

    def test_staff_cannot_check_provider(self):
        frappe.set_user('tuvan@hasaki.example')
        with self.assertRaises(frappe.PermissionError):m.check_capabilities()

    def test_callback_rejects_non_allowlisted_targets(self):
        for value in ['https://example.invalid/webhooks/messenger','https://safe.trycloudflare.com/app','http://safe.trycloudflare.com/webhooks/messenger','https://safe.trycloudflare.com/webhooks/messenger?token=secret']:
            with self.assertRaises(ValueError):m.set_callback_url(value)


def run():
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MetaCheckTests))
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'errors':len(result.errors),'failed':len(result.failures),'details':stream.getvalue()}
