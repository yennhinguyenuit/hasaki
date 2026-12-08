"""Private invalidation notifications. Never publish message bodies or peer IDs."""
import frappe


def changed(doc, method=None):
    if doc.doctype == 'HSK Message Log':
        conversation = frappe.get_doc('HSK Social Conversation', doc.conversation)
    else:
        conversation = doc
    channel = conversation.demo_channel if conversation.platform == 'Demo' else conversation.platform
    users = {'Administrator'}
    users.update(frappe.get_all('Has Role', filters={'parenttype': 'User',
        'role': ['in', ['System Manager', 'Sales Manager']]}, pluck='parent'))
    from hasaki_social_inbox import social_roles
    if social_roles.enabled(): users.update(social_roles.available_sales())
    if conversation.assigned_to:
        users.add(conversation.assigned_to)
    for user in sorted(users):
        if user != 'Guest' and frappe.get_cached_value('User', user, 'enabled'):
            frappe.publish_realtime('hasaki_social_changed', {'channel': channel},
                user=user, after_commit=True)
