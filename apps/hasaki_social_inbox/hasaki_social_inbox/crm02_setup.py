"""Additive role permissions and explicitly scoped local DEMO department logins."""
import json
import os
import secrets
from pathlib import Path
import frappe
from hasaki_social_inbox import crm02


def migrate():
    from frappe.permissions import add_permission, update_permission_property
    grants = {
        crm02.MARKETING: {'CRM Lead': ('read', 'write', 'create'), 'Contact': ('read',), 'CRM Product': ('read',), 'CRM Task': ('read', 'write', 'create')},
        crm02.WAREHOUSE: {'HSK Order': ('read', 'write', 'print'), 'HSK Payment': ('read',), 'CRM Lead': ('read',), 'CRM Deal': ('read',), 'Contact': ('read',), 'CRM Product': ('read',), 'CRM Task': ('read', 'write')},
    }
    for role, tables in grants.items():
        if not frappe.db.exists('Role', role):
            frappe.get_doc({'doctype': 'Role', 'role_name': role, 'desk_access': 1}).insert(ignore_permissions=True)
        if role != crm02.WAREHOUSE:tables.update({'HSK Social Conversation': ('read', 'write'), 'HSK Message Log': ('read',)})
        for dt, permissions in tables.items():
            if not frappe.db.exists('DocType', dt):
                continue
            if not frappe.db.exists('Custom DocPerm', {'parent': dt, 'role': role, 'permlevel': 0}):
                add_permission(dt, role, 0)
            for permission in permissions:
                update_permission_property(dt, role, 0, permission, 1)
    frappe.clear_cache()



# Fixed synthetic identities only; email remains the native User primary key.
DEMO_USERNAMES = {'marketing': 'mkt', 'cskh': 'cskh', 'sales': 'sale',
    'warehouse': 'kho', 'manager': 'quanly'}


def _local_demo_login_guard():
    from urllib.parse import urlsplit
    from frappe.utils import cint, get_datetime, now_datetime
    host = urlsplit(frappe.conf.get('host_name') or 'http://' + frappe.local.site).hostname or ''
    if (frappe.session.user != 'Administrator' or not frappe.local.site.endswith('.localhost')
            or not (host == 'localhost' or host.endswith('.localhost'))
            or not cint(frappe.conf.get('hasaki_social_demo_enabled'))
            or not cint(frappe.conf.get('mute_emails'))):
        frappe.throw('Simple CRM02 logins require Administrator, local DEMO and muted email.')
    if frappe.local.site != 'crm.localhost' and cint(frappe.conf.get('hasaki_handoff_demo_site')):
        return
    from hasaki_social_inbox.demo_acceptance import read_grant
    grant = read_grant()
    try:
        start, end, now = get_datetime(grant['created_after']), get_datetime(grant['expires_at']), now_datetime()
        users = {d + '.crm02@hasaki.example' for d in DEMO_USERNAMES}
        allowed = (grant['site'] == frappe.local.site and users.issubset(set(grant['users']))
            and start <= now < end and (end-start).total_seconds() <= 8*86400)
    except (KeyError, TypeError, ValueError):
        allowed = False
    if not allowed:
        frappe.throw('Existing sites require an active owner-approved CRM02 owner-approved scope.')


def _write_private_json(path, value):
    temporary = path.with_name(path.name + '.' + secrets.token_hex(6) + '.tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def configure_demo_logins(reset_passwords=0):
    """Configure native usernames for five existing local practice users, never create users.

    First opt-in sets the educational password. Updates preserve later password
    changes unless an Administrator explicitly requests reset_passwords=1.
    No whitelist: this is a Bench/operator setup action, not a login API.
    """
    _local_demo_login_guard()
    from frappe.utils import cint
    from frappe.utils.password import update_password
    private = Path(frappe.get_site_path('private'))
    marker_path = private / 'crm02_username_logins.json'
    login_path = private / 'crm02_demo_logins.json'
    manager_path = private / 'crm02_acceptance_manager.json'
    marker = json.loads(marker_path.read_text()) if marker_path.exists() else {}
    credentials = json.loads(login_path.read_text()) if login_path.exists() else {}
    credentials = {k:v for k,v in credentials.items() if k in DEMO_USERNAMES}
    manager_login = json.loads(manager_path.read_text()) if manager_path.exists() else None
    users = {}
    # Preflight every identity/collision before the first write. Do not silently
    # accept Frappe's username suggestion or create a duplicate User.
    for department, username in DEMO_USERNAMES.items():
        email = department + '.crm02@hasaki.example'
        if not frappe.db.exists('User', email):
            frappe.throw('Missing existing CRM02 demo user: ' + email)
        if frappe.get_all('User', filters={'username': username, 'name': ['!=', email]}, pluck='name', limit=1):
            frappe.throw('CRM02 demo username is already assigned: ' + username)
        users[department] = frappe.get_doc('User', email, for_update=True)
    changed, passwords = [], []
    for department, user in users.items():
        username = DEMO_USERNAMES[department]
        if user.username != username:
            user.username = username
            user.validate_username()
            if user.username != username:
                frappe.throw('Unable to reserve requested demo username: ' + username)
            # Update only the native field; a full User save can normalize roles
            # or send unrelated notifications. All login handling stays Frappe's.
            user.db_set('username', username)
            changed.append(username)
        first_setup = marker.get('users', {}).get(department) != user.name
        if first_setup or cint(reset_passwords):
            password = secrets.token_urlsafe(18)
            update_password(user.name, password, logout_all_sessions=False)
            passwords.append(username)
        entry = dict(credentials.get(department, {}))
        entry.update(user=user.name, username=username)
        if first_setup or cint(reset_passwords):
            entry['password'] = password
        credentials[department] = entry
        if department == 'manager' and manager_login and manager_login.get('user') == user.name:
            manager_login.update(username=username)
            if first_setup or cint(reset_passwords):
                manager_login['password'] = password
    if not frappe.db.get_single_value('System Settings', 'allow_login_using_user_name'):
        frappe.db.set_single_value('System Settings', 'allow_login_using_user_name', 1)
    def save_credentials():
        _write_private_json(login_path, credentials)
        if manager_login:
            _write_private_json(manager_path, manager_login)
        _write_private_json(marker_path, {'version': 1, 'users': {d: u.name for d, u in users.items()}})
    frappe.db.after_commit.add(save_credentials)
    frappe.clear_cache()
    return {'username_login': True, 'users': {DEMO_USERNAMES[d]: u.name for d, u in users.items()},
        'usernames_changed': changed, 'passwords_updated': passwords, 'users_created': 0,
        'email_sent': False, 'global_password_policy_changed': False}


def demo_users():
    if frappe.local.site == 'crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):
        frappe.throw('CRM02 demo accounts require an isolated installer-owned site')
    _local_demo_login_guard()
    path = Path(frappe.get_site_path('private', 'crm02_demo_logins.json'))
    old = json.loads(path.read_text()) if path.exists() else {}
    # Native CRM's entry page explicitly requires its base Sales User role.
    # Department guards restrict writes; only the dedicated manager receives Sales Manager.
    departments = {'marketing': ['Sales User',crm02.MARKETING], 'cskh': ['Sales User', 'CSKH Hasaki'],
        'sales': ['Sales User'], 'warehouse': ['Sales User',crm02.WAREHOUSE],
        'manager': ['Sales User', 'Sales Manager', 'CSKH Hasaki']}
    for department, roles in departments.items():
        email = department + '.crm02@hasaki.example'
        if frappe.db.exists('User', email):
            if department in old and old[department].get('user') == email and 'Sales User' in roles:
                user = frappe.get_doc('User',email)
                if 'Sales User' not in {r.role for r in user.roles}:
                    user.add_roles('Sales User')
            continue  # Keep existing User identity/roles; username opt-in runs below.
        user = frappe.get_doc({'doctype': 'User', 'email': email, 'first_name': 'CRM02 ' + department.title(),
            'send_welcome_email': 0, 'enabled': 1, 'user_type': 'System User', 'crm_availability': 'Available',
            'roles': [{'role': role} for role in roles]})
        user.insert(ignore_permissions=True)
    # A dedicated rule exists only on the synthetic site; shared production
    # rules/membership/availability remain operator controlled.
    if not frappe.db.exists('Assignment Rule', 'Hasaki CRM02 Demo Assignment'):
        frappe.get_doc({'doctype': 'Assignment Rule', 'name': 'Hasaki CRM02 Demo Assignment', 'document_type': 'CRM Lead',
            'description': 'CRM02 isolated demo consultation assignment', 'assign_condition': 'source in ("Facebook", "Web Form")',
            'rule': 'Round Robin', 'priority': 100, 'users': [{'user': 'cskh.crm02@hasaki.example'}],
            'assignment_days': [{'day': day} for day in ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')]}).insert(ignore_permissions=True)
    logins = configure_demo_logins()
    return {'departments': list(departments), 'private_login_file': 'private/crm02_demo_logins.json',
        'passwords_returned': False, 'username_login': True, 'existing_users_reset': bool(logins['passwords_updated'])}
