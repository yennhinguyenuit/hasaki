import io,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request
import frappe
from hasaki_social_inbox import messenger_settings as settings,webhooks

class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.user=frappe.session.user;frappe.set_user("Administrator")
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/"settings.json"
        self.patch=patch.object(settings,"settings_path",return_value=self.path);self.patch.start()
        self.response=frappe.local.response.copy()
        self.request=getattr(frappe.local,"request",None)

    def tearDown(self):
        self.patch.stop();self.temp.cleanup();frappe.set_user(self.user)
        frappe.local.response.clear();frappe.local.response.update(self.response)
        frappe.local.request=self.request

    def test_token_random_encrypted_and_initialization_idempotent(self):
        settings.initialize();one=settings.private_config()["verify_token"]
        self.assertGreaterEqual(len(one),43)
        self.assertNotIn(one,self.path.read_text())
        settings.initialize();self.assertEqual(one,settings.private_config()["verify_token"])
        self.assertEqual(os.stat(self.path).st_mode & 0o777,0o600)

    def test_explicit_verify_rotation_preserves_other_credentials(self):
        settings.initialize()
        settings.save_settings(page_id="123",app_id="456",app_secret="synthetic-app-secret",access_token="synthetic-page-token",graph_version="v27.0")
        before=settings.read_storage();old=settings.private_config()["verify_token"]
        response=settings.rotate_verify_token();after=settings.read_storage()
        self.assertTrue(response["rotated"]);self.assertNotIn("verify_token",response)
        new=settings.private_config()["verify_token"];self.assertNotEqual(old,new)
        self.assertNotIn(new,self.path.read_text())
        for field in ("account_id","app_id","app_secret_encrypted","access_token_encrypted","graph_version","enabled","allow_live_send"):
            self.assertEqual(before[field],after[field])

    def test_get_settings_has_no_secret(self):
        settings.initialize();token=settings.private_config()["verify_token"]
        response=settings.get_settings()
        self.assertNotIn(token,json.dumps(response));self.assertNotIn("verify_token",response)

    def test_settings_admin_only(self):
        for user in ("Guest","tuvan@hasaki.example","manager@hasaki.example"):
            frappe.set_user(user)
            for fn in (settings.get_settings,settings.reveal_verify_token,settings.save_settings,settings.check_connection,settings.rotate_verify_token):
                with self.assertRaises(frappe.PermissionError):fn()

    def test_encrypted_credentials_and_blank_preserves(self):
        settings.initialize()
        secret="synthetic-secret-"*3;token="synthetic-access-token-"*3
        result=settings.save_settings(page_id="123456",app_id="987654",app_secret=secret,access_token=token,graph_version="v27.0")
        self.assertTrue(result["ok"]);self.assertNotIn(secret,self.path.read_text());self.assertNotIn(token,self.path.read_text())
        self.assertTrue(settings.save_settings(page_id="123456",app_id="987654",graph_version="v27.0")["ok"])
        self.assertEqual(settings.private_config()["app_secret"],secret)
        self.assertEqual(settings.private_config()["access_token"],token)

    def test_validation_does_not_write_invalid_configuration(self):
        settings.initialize();before=self.path.read_bytes()
        self.assertFalse(settings.save_settings(page_id="not-an-id")["ok"])
        self.assertEqual(before,self.path.read_bytes())
        self.assertFalse(settings.save_settings(allow_live_send=1)["ok"])
        self.assertEqual(before,self.path.read_bytes())

    def test_meta_page_check_is_read_only_mocked(self):
        settings.initialize();settings.save_settings(page_id="123456",app_id="987654",access_token="synthetic-access-token",graph_version="v27.0")
        with patch.object(settings.requests,"get",return_value=Mock(status_code=200,json=Mock(return_value={"id":"123456"}))) as get, patch.object(settings.requests,"post",side_effect=AssertionError("no sends")):
            result=settings.check_connection()
        self.assertTrue(result["ok"]);self.assertFalse(result["message_sent"])
        self.assertNotIn("synthetic-access-token",get.call_args.args[0])
        self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_storage_error_does_not_echo_or_snapshot_secrets(self):
        settings.initialize();before=self.path.read_bytes()
        with patch.object(settings,"write_storage",side_effect=OSError("synthetic-secret-error")):
            result=settings.save_settings(app_secret="synthetic-secret-value")
        self.assertFalse(result["ok"])
        self.assertNotIn("synthetic-secret",json.dumps(result))
        self.assertEqual(before,self.path.read_bytes())

    def handshake(self,query,header=None):
        request=Request(EnvironBuilder(path="/api/method/hasaki_social_inbox.webhooks.messenger",query_string=query,headers={"X-Hasaki-Verify-Token":header} if header else {}).get_environ())
        frappe.local.request=request
        with patch.object(webhooks,"config",return_value={"enabled":1,"verify_token":"synthetic-verify-token"}):
            return webhooks.messenger()

    def test_get_challenge_exact_plaintext_without_page_credentials(self):
        response=self.handshake({"hub.mode":"subscribe","hub.verify_token":"synthetic-verify-token","hub.challenge":"000123+abc"})
        self.assertEqual(response.status_code,200);self.assertEqual(response.get_data(),b"000123+abc")
        self.assertTrue(response.content_type.startswith("text/plain"))

    def test_get_invalid_or_missing_parameters_rejected(self):
        for query in ({"hub.mode":"other","hub.verify_token":"synthetic-verify-token","hub.challenge":"1"},
            {"hub.mode":"subscribe","hub.verify_token":"wrong","hub.challenge":"1"},
            {"hub.mode":"subscribe","hub.verify_token":"synthetic-verify-token"},
            [("hub.mode","subscribe"),("hub.verify_token","synthetic-verify-token"),("hub.challenge","1"),("hub.challenge","2")]):
            self.assertEqual(self.handshake(query).status_code,403)

    def test_gateway_token_header_without_secret_url(self):
        response=self.handshake({"hub.mode":"subscribe","hub.challenge":"009876"},"synthetic-verify-token")
        self.assertEqual(response.status_code,200);self.assertEqual(response.get_data(),b"009876")

def run():
    old_user=frappe.session.user
    buffer=io.StringIO()
    result=unittest.TextTestRunner(stream=buffer,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SettingsTests))
    frappe.set_user(old_user);frappe.db.rollback()
    report={"tests":result.testsRun,"passed":result.testsRun-len(result.failures)-len(result.errors),"failed":len(result.failures),"errors":len(result.errors),"details":buffer.getvalue()}
    return report
