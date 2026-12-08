import unittest
from types import SimpleNamespace
from unittest.mock import patch
from hasaki_social_inbox import branding as b

class BrandingTests(unittest.TestCase):
    def test_metadata_preserves_auth_and_core_assets(self):
        source='<html><head><title>Frappe CRM</title><script src="core.js"></script></head><body data-session="staff">CSRF</body></html>'
        result=b.html_identity(source)
        self.assertIn('<title>Hasaki CRM</title>',result)
        self.assertIn('<script src="core.js"></script>',result)
        self.assertIn('<body data-session="staff">CSRF</body>',result)

    def test_old_icons_manifest_and_splash_are_replaced(self):
        source='<head><meta name="apple-mobile-web-app-title" content="Frappe CRM" /><link rel="icon" href="old.png"><link rel="apple-touch-startup-image" href="old.jpg"><link rel="manifest" href="old.json"></head>'
        result=b.html_identity(source)
        self.assertNotIn('old.',result)
        self.assertIn('content="Hasaki CRM"',result)
        self.assertEqual(result.count('rel="manifest"'),1)

    def test_metadata_transform_is_repeatable(self):
        source='<head><title>Frappe CRM</title></head><body></body>'
        once=b.html_identity(source)
        self.assertEqual(once,b.html_identity(once))

    def test_apply_preserves_unrelated_settings(self):
        values={'brand_name':'CRM','brand_logo':None,'favicon':None,'unrelated_email_setting':'keep'};writes=[]
        doc=SimpleNamespace(get=values.get,set=lambda k,v:values.update({k:v}),save=lambda **kw:writes.append(kw))
        with patch.object(b.frappe.db,'exists',return_value=True),patch.object(b.frappe,'get_single',return_value=doc):
            self.assertEqual(set(b.apply()['changed_fields']),set(b.BRAND))
        self.assertEqual(values['unrelated_email_setting'],'keep')
        self.assertEqual(len(writes),1)

    def test_already_configured_has_no_write(self):
        doc=SimpleNamespace(get=b.BRAND.get,save=lambda **kw:self.fail('Must not rewrite unchanged settings'))
        with patch.object(b.frappe.db,'exists',return_value=True),patch.object(b.frappe,'get_single',return_value=doc):
            self.assertEqual(b.apply()['changed_fields'],[])

    def test_missing_crm_settings_degrades_without_schema_creation(self):
        with patch.object(b.frappe.db,'exists',return_value=False),patch.object(b.frappe,'get_single') as read:
            self.assertFalse(b.apply()['applied']);read.assert_not_called()

    def test_app_selector_preserves_native_routes_and_does_not_mutate_original(self):
        rows=[{"name":"crm","title":"Frappe CRM","logo":"old.svg","route":"/crm"},{"name":"other","title":"Other","route":"/other"},{"name":"hasaki_social_inbox","route":"/crm/messenger"}]
        with patch('frappe.apps.get_apps',return_value=rows):
            result=b.get_apps()
        self.assertEqual([r['name'] for r in result],['crm','other'])
        self.assertEqual(result[0]['title'],'Hasaki CRM')
        self.assertEqual(result[0]['route'],'/crm')
        self.assertEqual(result[1],rows[1])
        self.assertEqual(rows[0]['title'],'Frappe CRM')

    def test_user_uploaded_logo_is_preserved_on_future_migration(self):
        values={"brand_name":"Hasaki CRM","brand_logo":"/private/files/owned-logo.png","favicon":"/private/files/owned-logo.png"}
        doc=SimpleNamespace(get=values.get,save=lambda **kw:self.fail('Do not overwrite user customization'))
        with patch.object(b.frappe.db,'exists',return_value=True),patch.object(b.frappe,'get_single',return_value=doc):
            result=b.apply()
        self.assertEqual(result['changed_fields'],[])
        self.assertEqual(set(result['preserved_custom_fields']),{'brand_logo','favicon'})

    def test_login_branding_uses_public_assets_without_touching_other_website_fields(self):
        values={"app_name":"Frappe","app_logo":None,"favicon":None,"footer":"keep"};writes=[]
        doc=SimpleNamespace(get=values.get,set=lambda k,v:values.update({k:v}),save=lambda **kw:writes.append(kw))
        with patch.object(b.frappe.db,'exists',return_value=True),patch.object(b.frappe,'get_single',return_value=doc):
            self.assertEqual(set(b.apply_website()['changed_fields']),set(b.SITE_BRAND))
        self.assertTrue(values['app_logo'].startswith('/assets/'))
        self.assertEqual(values['footer'],'keep');self.assertEqual(len(writes),1)

    def test_login_branding_preserves_deliberate_website_customization(self):
        values={"app_name":"Custom site","title_prefix":"Custom site","app_logo":"/files/custom.png","favicon":"/files/custom-icon.png"}
        doc=SimpleNamespace(get=values.get,save=lambda **kw:self.fail('Do not overwrite website customization'))
        with patch.object(b.frappe.db,'exists',return_value=True),patch.object(b.frappe,'get_single',return_value=doc):
            self.assertEqual(b.apply_website()['changed_fields'],[])
