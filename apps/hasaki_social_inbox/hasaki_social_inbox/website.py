import frappe
import hashlib
import re
import json
from pathlib import Path
from frappe.website.page_renderers.template_page import TemplatePage


class CRMInboxRenderer(TemplatePage):
    """Render the native CRM, then load the App-owned route/sidebar extension."""
    def can_render(self):
        return self.path == 'crm' and super().can_render()

    def render(self):
        html = self.add_csrf_token(self.get_html())
        from hasaki_social_inbox.permissions import app_permission
        assets = stylesheet('team-theme.css')
        if app_permission():
            from frappe.utils.jinja_globals import include_script
            assets = stylesheet('social.css') + stylesheet('team-theme.css') + stylesheet('branding.css')
            from hasaki_social_inbox.business_policy import capabilities
            assets += '<script>window.hasaki_capabilities='+json.dumps(capabilities(),ensure_ascii=True).replace('<','\\u003c')+';</script>'
            from hasaki_social_inbox.social_roles import projection
            assets += '<script>window.hasaki_social_responsibilities='+json.dumps(projection(),ensure_ascii=True).replace('<','\\u003c')+';</script>'
            assets += '<script>window.hasaki_social_boot={dev_server:'+str(int(bool(frappe.conf.get('developer_mode'))))+'};</script>'
            assets += str(include_script('social.bundle.js'))
        from hasaki_social_inbox.business_policy import enabled as business_enabled, technical
        destination = '<script>window.hasaki_initial_destination=location.pathname.replace(/^\\/crm/," ".trim())+location.search;'
        if business_enabled() and not technical():
            destination += 'if(["","/"].includes(location.pathname.replace(/^\\/crm/,""))){history.replaceState(null,"","/crm/workspace"+location.search);window.hasaki_initial_destination="/workspace"+location.search;}'
        html = html.replace('</head>', destination+'</script></head>')
        html = shell_class(html).replace('</body>', assets+'</body>')
        from hasaki_social_inbox.branding import html_identity
        return self.build_response(html_identity(html))


def page_context(context, channel):
    from hasaki_social_inbox.permissions import require_staff
    if channel != 'Facebook':
        raise frappe.DoesNotExistError
    require_staff()
    context.no_cache = 1
    context.channel = channel
    context.channel_module = 'messenger'
    context.title = 'Messenger'
    context.csrf_token = frappe.sessions.get_csrf_token()
    context.site_name = frappe.local.site
    context.socket_port = int(frappe.conf.get('socketio_port') or 9000)
    context.dev_server = int(bool(frappe.conf.get('developer_mode')))
    return context


def stylesheet(name):
    path = Path(frappe.get_app_path('hasaki_social_inbox', 'public', name))
    version = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    return '<link rel="stylesheet" href="/assets/hasaki_social_inbox/' + name + '?v=' + version + '">'


def shell_class(html):
    """Scope shared CRM CSS before Vue mounts; does not grant Social access."""
    def replace_body(match):
        attrs = match.group(1)
        found = re.search(r"\bclass=([\"'])(.*?)\1", attrs)
        if found:
            classes = found.group(2).split()
            if 'hasaki-crm-shell' not in classes:
                classes.append('hasaki-crm-shell')
            attrs = attrs[:found.start(2)] + ' '.join(classes) + attrs[found.end(2):]
        else:
            attrs += ' class="hasaki-crm-shell"'
        return '<body' + attrs + '>'
    return re.sub(r'<body\b([^>]*)>', replace_body, html, count=1)
