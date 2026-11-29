"""Shared theme renderer preserves native auth and Social ACL boundary."""
import hashlib,unittest
from pathlib import Path
from unittest.mock import patch
import frappe
from hasaki_social_inbox import website as w

class TeamThemeTests(unittest.TestCase):
    def test_shell_preserves_existing_body_attributes(self):
        value=w.shell_class('<body class="native" data-auth="kept">CSRF</body>')
        self.assertIn('class="native hasaki-crm-shell"',value);self.assertIn('data-auth="kept"',value);self.assertIn('CSRF',value)
    def test_shell_is_repeatable(self):
        html='<body class="native hasaki-crm-shell">content</body>'
        self.assertEqual(html,w.shell_class(w.shell_class(html)))
    def test_shell_does_not_rewrite_script_content(self):
        value=w.shell_class('<body><script src="core.js"></script>AUTH-CSRF</body>')
        self.assertIn('<script src="core.js"></script>AUTH-CSRF',value)
    def render(self,staff):
        renderer=object.__new__(w.CRMInboxRenderer)
        html='<head><title>Frappe CRM</title></head><body class="native"><script src="core.js"></script>AUTH-CSRF</body>'
        with patch.object(w.CRMInboxRenderer,'get_html',return_value=html),patch.object(w.CRMInboxRenderer,'add_csrf_token',side_effect=lambda h:h),patch.object(w.CRMInboxRenderer,'build_response',side_effect=lambda h:h),patch('hasaki_social_inbox.permissions.app_permission',return_value=staff),patch('frappe.utils.jinja_globals.include_script',return_value='<script src="social.bundle.js"></script>'):
            return renderer.render()
    def test_native_user_gets_common_theme_without_social_routes(self):
        html=self.render(False);self.assertIn('team-theme.css',html);self.assertNotIn('social.bundle.js',html);self.assertNotIn('social.css',html);self.assertIn('hasaki-crm-shell',html)
    def test_staff_gets_exactly_one_shared_theme_and_business_styles(self):
        html=self.render(True);self.assertEqual(html.count('team-theme.css'),1);self.assertIn('social.bundle.js',html)
        self.assertLess(html.index('social.css'),html.index('team-theme.css'));self.assertLess(html.index('team-theme.css'),html.index('branding.css'))
    def test_renderer_preserves_auth_and_native_core_script(self):
        for staff in (False,True):
            html=self.render(staff);self.assertIn('<script src="core.js"></script>AUTH-CSRF',html)
    def test_css_url_is_fingerprinted(self):
        file=Path(frappe.get_app_path('hasaki_social_inbox','public','team-theme.css'))
        self.assertIn('?v='+hashlib.sha256(file.read_bytes()).hexdigest()[:12],w.stylesheet('team-theme.css'))
    def test_team_logo_and_favicon_are_identical_square_png(self):
        base=Path(frappe.get_app_path('hasaki_social_inbox','public','branding'))
        logo=(base/'hasaki-icon.png').read_bytes();self.assertEqual(logo,(base/'hasaki-favicon.png').read_bytes());self.assertTrue(logo.startswith(b'\x89PNG'))
        self.assertEqual((int.from_bytes(logo[16:20],'big'),int.from_bytes(logo[20:24],'big')),(200,200))
