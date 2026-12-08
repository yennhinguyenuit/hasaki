"""Offline document/image sends use the same private files, never a provider."""
import hashlib
import json
import re
import frappe


def send(doc, data, filename, request_id, quote=None, payment_request=None, order=None):
    from hasaki_social_inbox import services as s
    from hasaki_social_inbox.attachments import normalize_file
    s.enabled_demo()
    if doc.platform != 'Demo':
        frappe.throw('This transport is only for DEMO.')
    if not re.fullmatch(r'[A-Za-z0-9-]{16,64}', str(request_id)):
        frappe.throw('Invalid request ID')
    mime, filename = normalize_file(data, filename)
    key = s.key('Demo', doc.provider_account_id, 'Outbound', doc.name, request_id)
    digest = hashlib.sha256(data).hexdigest()
    with frappe.cache.lock('social-send-' + key, timeout=30):
        if frappe.db.exists(s.MESSAGE, key):
            previous = frappe.get_doc(s.MESSAGE, key)
            info = json.loads(previous.attachments_json or '[]')
            if not info or info[0].get('sha256') != digest or info[0].get('filename') != filename:
                frappe.throw('Request ID reused with another attachment')
            return {'name': key, 'delivery_status': previous.delivery_status, 'duplicate': True, 'demo': True}
        msg = frappe.get_doc({'doctype': s.MESSAGE, 'name': key, 'message_key': key, 'conversation': doc.name,
                              'external_message_id': request_id, 'direction': 'Outbound', 'sender': frappe.session.user,
                              'message_content': filename, 'sent_at': frappe.utils.now_datetime(),
                              'delivery_status': 'Sent', 'message_origin': 'DEMO Attachment'})
        msg.flags.name_set = True
        s.internal(msg).insert(ignore_permissions=True)
        from frappe.utils.file_manager import save_file
        saved = save_file(filename, data, s.MESSAGE, key, is_private=1)
        info = {'type': 'image' if mime.startswith('image/') else 'file', 'filename': filename, 'private_file': saved.name,
                'mime': mime, 'size': len(data), 'sha256': digest, 'demo': True}
        if quote:
            info['quote'] = quote
        if order:
            info['order'] = order
        if payment_request:
            info['payment_request'] = {k: payment_request[k] for k in ('order', 'amount', 'reference', 'mode', 'request_id')}
        msg.attachments_json = json.dumps([info])
        s.internal(msg).save(ignore_permissions=True)
        doc.last_message_at = msg.sent_at
        s.internal(doc).save(ignore_permissions=True)
        return {'name': key, 'delivery_status': 'Sent', 'duplicate': False, 'demo': True}
