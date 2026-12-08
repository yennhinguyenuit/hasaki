"""CRM02 orchestration, scoped to opted-in consultations and Social orders.

Shared A4.8 controllers/schema and WooCommerce state mapping are untouched.
State and audit records are signed parent-scoped Comments; only Skin Profile is
a new business DocType. Native ToDo is the sole assignment/owner writer.
"""
import hashlib
import hmac
import json
import re
import uuid
from contextlib import contextmanager
from decimal import Decimal
from html import escape, unescape

import frappe
from hasaki_social_inbox import social_roles
from frappe.utils import add_to_date, cint, get_datetime, now_datetime
from hasaki_social_inbox import commerce as c, services as s
from hasaki_social_inbox.permissions import app_permission, manager

CASE_SUBJECT = 'HSK CRM02 Case'
TASK_SUBJECT = 'HSK CRM02 Task'
WAREHOUSE = 'HSK CRM02 Warehouse'
CASHIER = 'HSK CRM02 Cashier'
MARKETING = 'HSK CRM02 Marketing'
TERMINAL = ('Converted', 'Unqualified', 'Junk')
SUCCESS = ('Sent', 'Delivered', 'Read')


@contextmanager
def internal_write():
    old = frappe.flags.get('hsk_crm02_internal')
    frappe.flags.hsk_crm02_internal = True
    try:
        yield
    finally:
        frappe.flags.hsk_crm02_internal = old


def identifier(kind, key):
    return 'hsk-crm02-' + hashlib.sha256((kind + ':' + str(key)).encode()).hexdigest()[:48]


def read_record(kind, key, lock=False):
    name = identifier(kind, key)
    if not frappe.db.exists('Comment', name):
        return None
    row = frappe.get_doc('Comment', name, for_update=lock)
    try:
        value = json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>', row.content, re.S).group(1)))
        signature = value.pop('signature')
        if value['kind'] != kind or str(value['key']) != str(key) or not hmac.compare_digest(signature, c.signature(value, 0)):
            raise ValueError()
        if (row.reference_doctype, str(row.reference_name)) != (value['reference_doctype'], str(value['reference_name'])):
            raise ValueError()
        return value
    except (ValueError, KeyError, AttributeError, TypeError):
        c.fail('CRM02 audit record is invalid; review before continuing')


def write_record(kind, key, dt, name, values, replace=False):
    value = dict(values, kind=kind, key=str(key), reference_doctype=dt, reference_name=str(name))
    value['signature'] = c.signature(value, 0)
    content = '<pre>' + escape(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)) + '</pre>'
    record_name = identifier(kind, key)
    with internal_write():
        if frappe.db.exists('Comment', record_name):
            if not replace:
                return read_record(kind, key)
            row = frappe.get_doc('Comment', record_name, for_update=True)
            if (row.reference_doctype, str(row.reference_name)) != (dt, str(name)):
                c.fail('CRM02 audit parent mismatch')
            if row.content == content:
                return read_record(kind, key)
            row.content = content
            row.save(ignore_permissions=True)
        else:
            row = frappe.get_doc({'doctype': 'Comment', 'name': record_name, 'comment_type': 'Comment',
                'subject': 'HSK CRM02 ' + kind, 'reference_doctype': dt, 'reference_name': str(name), 'content': content})
            row.flags.name_set = True
            row.insert(ignore_permissions=True)
    return {k: v for k, v in value.items() if k != 'signature'}


def protect_record(doc, method=None):
    before = doc.get_doc_before_save()
    subjects = [doc.subject or '', before.subject if before else '']
    if any(str(v or '').startswith('HSK CRM02 ') and v != 'HSK CRM02' for v in subjects):
        # Legacy free-text consultation notes use a conversation hash in the
        # subject, so protect only the structured records owned by this module.
        owned = ('Case', 'Task', 'Delivery', 'Handoff', 'Outcome', 'Reconciliation', 'Intake', 'Qualification', 'Sale', 'Fulfillment', 'DemoIdentity', 'AckRetry', 'RoleMigration','MessengerIdentity','MessengerIdentityIndex','PreviousJourney','CustomerDetails','CheckoutOrder','CheckoutCycle','WarehouseRelease','FlowFulfillment','FlowNotice','PaymentEvent','PaymentTransaction','LastSimulatedEvent','Quotation','CommerceDocument','CommerceSnapshot')
        if any(v == 'HSK CRM02 ' + k for v in subjects for k in owned) and not frappe.flags.get('hsk_crm02_internal'):
            frappe.throw('CRM02 audit records are managed by the workflow', frappe.PermissionError)


def case(lead, lock=False):
    if lock:
        frappe.db.get_value('CRM Lead', lead, 'name', for_update=True)
    return read_record('Case', lead, lock)


def save_case(value):
    result=write_record('Case', value['lead'], 'CRM Lead', value['lead'], value, replace=True)
    from hasaki_social_inbox.conversation_state import sync
    if value.get('conversation'):sync(value['conversation'])
    return result


def enabled():
    return cint(frappe.conf.get('hasaki_crm02_enabled', 1)) == 1


def lead_inserted(doc, method=None):
    if not enabled() or frappe.flags.in_install or frappe.flags.in_migrate:
        return
    conversation = doc.flags.get('crm02_conversation')
    from hasaki_social_inbox import business_policy as policy
    if conversation and policy.enabled() and frappe.flags.get('hsk_intake_conversation')!=conversation and not policy.technical():
        frappe.throw('Không được truyền cờ nội bộ để liên kết hồ sơ tư vấn.',frappe.PermissionError)
    web = doc.source == 'Web Form' and cint(frappe.conf.get('hasaki_crm02_wordpress_enabled', 0))
    if not conversation and not web:
        return
    if case(doc.name):
        return
    ack = doc.flags.get('crm02_ack') or {}
    value = {'lead': doc.name, 'conversation': conversation, 'phase': 'Queued' if ack.get('ack_at') else 'Awaiting Acknowledgement',
        'created_at': str(now_datetime()), 'ack_at': ack.get('ack_at'), 'ack_ref': ack.get('ack_ref'),
        'ack_channel': ack.get('ack_channel'), 'assigned_to': None, 'care_owner': None,
        'requested_owner': doc.flags.get('crm02_requested_owner'),
        'followups': 0, 'cycle': None, 'wait_until': None, 'followup_task': None,
        'last_contact_at': None, 'last_contact_message': None, 'last_reply_message': None, 'deal': None}
    save_case(value)
    if conversation:
        conv = frappe.get_doc(s.CONVERSATION, conversation)
        conv.lead = doc.name
        s.internal(conv).save(ignore_permissions=True)
    elif web:
        queue_email_ack(value)


def lead_changed(doc, method=None):
    from hasaki_social_inbox import business_policy as policy
    policy.clear_pending_owner(doc)
    value = case(doc.name)
    if not value:
        if policy.enabled() and doc.has_value_changed('lead_owner'):policy.revoke_stale_shares('CRM Lead',doc.name)
        return
    # Native conversion intentionally sets Qualified then converted=1. Keep
    # its Contact/Deal creation and expose the configured Converted stage.
    if doc.converted and doc.status == 'Qualified' and frappe.db.exists('CRM Lead Status', 'Converted'):
        doc.db_set('status', 'Converted')
    if doc.converted or doc.status in TERMINAL:
        close_followup(value)
        phase = value['phase'] if doc.converted and value['phase'] in ('Aftercare', 'Closed') else ('Converted' if doc.converted else 'Closed')
        value.update(phase=phase, wait_until=None)
    elif doc.status == 'Nurture':
        close_followup(value)
        value.update(phase='Nurture', wait_until=None)
    elif value['phase'] == 'Nurture' and doc.status in ('New','Contacted'):
        # Only an explicit staff stage change reopens a completed wait cycle.
        value.update(phase='Consulting',cycle=None,followups=0,wait_until=None)
    owner = frappe.db.get_value('CRM Lead', doc.name, 'lead_owner')
    if owner and not doc.converted and value.get('assigned_to') != owner:
        previous = value.get('assigned_to')
        value['assigned_to'] = owner
        if consultant(owner):
            value['care_owner'] = value.get('care_owner') or owner
        if value['phase'] == 'Queued' and consultant(owner):
            value['phase'] = 'Consulting'
        assignment_audit(value, 'CSKH', owner, previous)
        if value.get('conversation'):
            conv = frappe.get_doc(s.CONVERSATION, value['conversation'])
            conv.assigned_to = owner
            s.internal(conv).save(ignore_permissions=True)
    save_case(value)
    from hasaki_social_inbox.business_policy import revoke_stale_shares
    revoke_stale_shares('CRM Lead',doc.name)


def deal_inserted(doc, method=None):
    if doc.lead and case(doc.lead):
        converted_links(doc.lead, doc.name)


def converted_links(lead, deal):
    value = case(lead, lock=True)
    if not value:
        return
    value.update(deal=deal, phase='Converted', wait_until=None)
    close_followup(value)
    if value.get('conversation'):
        conv = frappe.get_doc(s.CONVERSATION, value['conversation'])
        conv.deal = deal
        s.internal(conv).save(ignore_permissions=True)
    profile = frappe.db.get_value('HSK Skin Profile', {'lead': lead}, 'name')
    if profile:
        row = frappe.get_doc('HSK Skin Profile', profile)
        row.deal = deal
        if value.get('conversation'):
            row.customer = frappe.db.get_value(s.CONVERSATION, value['conversation'], 'customer')
        row.save(ignore_permissions=True)
    save_case(value)


def lead_validate(doc, method=None):
    if not manager() and {WAREHOUSE,CASHIER}.intersection(frappe.get_roles()):
        frappe.throw('This department may read consultation Leads but cannot edit them', frappe.PermissionError)
    if not case(doc.name):
        return
    old = doc.get_doc_before_save()
    if old and old.converted and doc.status != 'Converted':
        c.fail('A converted consultation must stay Converted; use its Deal')
    if old and old.status in ('Unqualified', 'Junk') and doc.status == 'Contacted':
        c.fail('Reopen a closed consultation explicitly before recording a reply')


def notify(user, title, dt, name):
    if not user or not frappe.db.get_value('User', user, 'enabled'):
        return
    from crm.fcrm.doctype.crm_notification.crm_notification import notify_user
    notify_user({'owner': frappe.session.user, 'assigned_to': user, 'notification_type': 'Assignment',
        'message': title, 'notification_text': '<p>' + escape(title) + '</p>',
        'reference_doctype': dt, 'reference_docname': str(name), 'redirect_to_doctype': dt, 'redirect_to_docname': str(name)})


def assignment_audit(value, department, user, previous=None, order=None):
    key = uuid.uuid4().hex
    return write_record('Handoff', key, 'CRM Lead', value['lead'], {'lead': value['lead'],
        'conversation': value.get('conversation'), 'deal': value.get('deal'), 'order': order,
        'department': department, 'from_user': previous, 'to_user': user,
        'performed_by': frappe.session.user, 'at': str(now_datetime())})


def users_for_rule(rule):
    return [r.user for r in rule.users if r.user and app_permission(r.user)
        and frappe.db.get_value('User', r.user, 'enabled')
        and frappe.db.get_value('User', r.user, 'crm_availability') == 'Available'
        and consultant(r.user)]


def try_assign(value):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not value.get('intake_accepted'):
        return False
    if not value.get('ack_at'):
        return False
    from frappe.automation.doctype.assignment_rule.assignment_rule import apply
    lead = frappe.get_doc('CRM Lead', value['lead'])
    if lead.converted or lead.status != 'New':
        return False
    if policy.enabled() and lead.lead_owner and policy.persona(lead.lead_owner)=='marketing':
        # Native apply() does not replace a manual Marketing assignment until
        # it is cleared. This is the explicit, acknowledged intake handover;
        # never clear an existing consultant/sales/legacy assignment here.
        ready=False
        for name in frappe.get_all('Assignment Rule',filters={'document_type':'CRM Lead','disabled':0},pluck='name'):
            rule=frappe.get_doc('Assignment Rule',name)
            eligible={u for u in users_for_rule(rule) if policy.persona(u)=='care'}
            if value.get('requested_owner'):eligible.intersection_update({value['requested_owner']})
            if eligible and not rule.is_rule_not_applicable_today() and rule.safe_eval('assign_condition',lead.as_dict()):ready=True;break
        if not ready:return False
        from frappe.desk.form.assign_to import remove
        for item in frappe.get_all('ToDo',filters={'reference_type':'CRM Lead','reference_name':lead.name,
                'allocated_to':lead.lead_owner,'status':['in',['Open','Closed']]},pluck='name'):
            remove('CRM Lead',lead.name,lead.lead_owner)
        lead.reload()
    apply(lead)
    lead.reload()
    lead_changed(lead)
    from hasaki_social_inbox import social_roles
    return bool(lead.lead_owner and (not policy.enabled() or policy.persona(lead.lead_owner)==('sales' if social_roles.enabled() else 'care')))


def acknowledge_conversation(doc, retry_request=''):
    """Idempotent channel acknowledgement before creating/assigning a Lead."""
    request = 'crm02-ack-' + s.key(doc.name)[:32]
    if retry_request: request += '-'+s.key(retry_request)[:16]
    sent = s.send('Facebook', doc.name, 'Hasaki đã tiếp nhận yêu cầu tư vấn của bạn và sẽ liên hệ sớm nhất.', request)
    if sent['delivery_status'] not in SUCCESS:
        return {'ack_ref': sent['name'], 'ack_at': None, 'ack_channel': 'Messenger'}
    return {'ack_ref': sent['name'], 'ack_at': str(now_datetime()), 'ack_channel': 'Messenger'}


def queue_email_ack(value):
    lead = frappe.get_doc('CRM Lead', value['lead'])
    if frappe.conf.get('mute_emails') or not lead.email:
        return False
    if not frappe.db.exists('Email Account', {'enable_outgoing': 1, 'default_outgoing': 1}):
        return False
    name = identifier('Acknowledgement', lead.name)
    if not frappe.db.exists('Communication', name):
        subject = '[Hasaki] Đã tiếp nhận yêu cầu tư vấn'
        body = '<p>Hasaki đã tiếp nhận yêu cầu tư vấn của bạn và sẽ liên hệ sớm nhất.</p>'
        template = frappe.conf.get('hasaki_crm02_ack_email_template')
        if template and frappe.db.exists('Email Template', template):
            from frappe.email.doctype.email_template.email_template import get_email_template
            rendered = get_email_template(template, lead.as_dict())
            subject, body = rendered['subject'], rendered['message']
        row = frappe.get_doc({'doctype': 'Communication', 'name': name, 'communication_type': 'Communication',
            'communication_medium': 'Email', 'sent_or_received': 'Sent', 'reference_doctype': 'CRM Lead',
            'reference_name': lead.name, 'recipients': lead.email, 'subject': subject, 'content': body})
        row.flags.name_set = True
        row.insert(ignore_permissions=True)
        frappe.sendmail(recipients=[lead.email], subject=subject, message=body, communication=row.name,
            reference_doctype='CRM Lead', reference_name=lead.name, now=False)
    value.update(ack_ref=name, ack_channel='Email')
    # Assignment waits for an actual Sent queue receipt, not just an enqueue.
    if frappe.db.exists('Email Queue', {'communication': name, 'status': 'Sent'}):
        value.update(ack_at=str(now_datetime()), phase='Queued')
    save_case(value)
    return bool(value.get('ack_at'))


def seconds(value, kind='wait'):
    demo = False
    if value.get('conversation'):
        demo = frappe.db.get_value(s.CONVERSATION, value['conversation'], 'platform') == 'Demo'
    # A customer's name must never shorten the real service policy.
    # Demo timing is selected only by the explicit platform metadata.
    key = 'hasaki_crm02_' + ('demo_' if demo else '') + kind + '_seconds'
    default = 60 if demo else (86400 if kind == 'wait' else 3 * 86400)
    number = cint(frappe.conf.get(key, default))
    if not 1 <= number <= 366 * 86400:
        c.fail('CRM02 timing configuration is outside the supported range')
    return number


def open_task(value, purpose, due, order=None):
    key = ('aftercare:' + order) if purpose == 'aftercare' else ('followup:' + value['lead'] + ':' + value['cycle'])
    previous = read_record('Task', key, lock=True)
    if previous:
        task = frappe.get_doc('CRM Task', previous['task'])
        if purpose == 'followup' and get_datetime(task.due_date) != get_datetime(due):
            c.fail('A follow-up is already scheduled for this contact cycle')
        return str(previous['task'])
    # Unique marker plus the lead row lock serialize different request IDs.
    reference_dt, reference_name = ('HSK Order', order) if order else ('CRM Lead', value['lead'])
    owner = value.get('care_owner') if purpose == 'aftercare' else value.get('assigned_to')
    if not owner:
        c.fail('Assign an active consultant before scheduling')
    conv = value.get('conversation') or value['lead']
    task = frappe.get_doc({'doctype': 'CRM Task', 'title': 'CRM02 ' + ('Aftercare ' if order else 'Follow-up ') + conv,
        'priority': 'Medium', 'status': 'Todo', 'start_date': now_datetime().date(), 'due_date': due,
        'assigned_to': owner, 'reference_doctype': reference_dt, 'reference_docname': reference_name,
        'description': 'HSK CRM02 ' + conv})
    scheduler_actor=frappe.session.user
    try:
        # The task is an automatic consequence of a validated case/order. Its
        # native after_insert assigns CSKH and must not grant Warehouse access
        # to a colleague's task merely to execute this system action.
        frappe.set_user('Administrator')
        task.insert()
    finally:
        frappe.set_user(scheduler_actor)
    order_row = frappe.get_doc('HSK Order', order) if order else None
    write_record('Task', key, 'CRM Task', task.name, {'task': str(task.name), 'purpose': purpose,
        'lead': value['lead'], 'deal': value.get('deal'), 'customer': order_row.customer if order_row else None,
        'order': order, 'conversation': value.get('conversation'), 'assigned_to': owner, 'due': str(due),
        'cycle': value.get('cycle'), 'outcome': None})
    return str(task.name)


def close_followup(value, completed=False, contact=None):
    name = value.get('followup_task')
    if name and frappe.db.exists('CRM Task', name):
        task = frappe.get_doc('CRM Task', name)
        if task.description == 'HSK CRM02 ' + (value.get('conversation') or value['lead']) and task.status not in ('Done', 'Canceled'):
            with internal_write():
                task.status = 'Done' if completed else 'Canceled'
                task.save(ignore_permissions=True)
            from frappe.desk.form.assign_to import close_all_assignments
            close_all_assignments('CRM Task', task.name, ignore_permissions=True)
            meta = task_metadata(task.name)
            if meta:
                meta.update(outcome='Contact performed' if completed else 'Follow-up no longer required', contact_reference=contact)
                write_record('Task', meta['key'], 'CRM Task', task.name, meta, replace=True)
    value['followup_task'] = None


def contact_performed(value, ref, at):
    if not value.get('ack_at') or not value.get('assigned_to'):
        return
    lead = frappe.get_doc('CRM Lead', value['lead'])
    if lead.converted or lead.status in TERMINAL or value['phase'] in ('Nurture', 'Closed', 'Aftercare'):
        return
    if ref == value.get('last_contact_message'):
        return
    if value.get('last_contact_at') and get_datetime(at) <= get_datetime(value['last_contact_at']):
        return
    if value['phase'] == 'Follow-up Due':
        if cint(value.get('followups')) >= 1:
            return
        value['followups'] = 1
        close_followup(value, completed=True, contact=ref)
    elif value['phase'] == 'Waiting':
        # A burst of agent messages is one contact, not extra follow-up attempts.
        return
    value.update(phase='Waiting', last_contact_at=str(at), last_contact_message=ref,
        wait_until=str(add_to_date(get_datetime(at), seconds=seconds(value))), cycle=value.get('cycle') or uuid.uuid4().hex,
        reminded_at=None)
    save_case(value)


def reply_received(value, message):
    lead = frappe.get_doc('CRM Lead', value['lead'])
    if lead.converted or lead.status in TERMINAL or value['phase'] in ('Closed', 'Aftercare', 'Nurture'):
        return
    if not value.get('last_contact_at') or get_datetime(message.sent_at) < get_datetime(value['last_contact_at']):
        return
    if message.name == value.get('last_reply_message') or value['phase'] not in ('Waiting', 'Follow-up Due'):
        return
    close_followup(value)
    lead.status = 'Contacted'
    lead.save(ignore_permissions=True)
    value.update(phase='Consulting', wait_until=None, last_reply_message=message.name,
        cycle=None, followups=0, reminded_at=None)
    save_case(value)


def message_changed(doc, method=None):
    from hasaki_social_inbox.business import schedule_intake
    schedule_intake(doc)
    if not enabled() or str(doc.external_message_id or '').startswith('crm02-ack-'):
        return
    conversation = frappe.get_doc(s.CONVERSATION, doc.conversation)
    if not conversation.lead:
        return
    value = case(conversation.lead, lock=True)
    if not value:
        return
    if doc.direction == 'Inbound' and doc.delivery_status == 'Received':
        reply_received(value, doc)
    elif doc.direction == 'Outbound' and doc.delivery_status in SUCCESS and doc.sender and frappe.db.exists('User', doc.sender):
        contact_performed(value, doc.name, doc.sent_at)


def tick():
    """Minute scheduler; state row locks and persisted markers make retries safe."""
    if not enabled():
        return {'processed': 0}
    names = frappe.get_all('Comment', filters={'subject': CASE_SUBJECT}, pluck='reference_name', limit_page_length=0)
    count = 0
    for lead in names:
        try:
            with s.inbound_transaction('Facebook'):
                value = case(lead, lock=True)
                if not value:
                    continue
                current = frappe.get_doc('CRM Lead', lead)
                if current.converted or current.status in TERMINAL:
                    continue
                if value['phase'] == 'Awaiting Acknowledgement':
                    if value.get('conversation'):
                        ack = value.get('ack_ref')
                        if ack and frappe.db.get_value(s.MESSAGE, ack, 'delivery_status') in SUCCESS:
                            value.update(ack_at=str(now_datetime()), phase='Queued')
                            save_case(value)
                    else:
                        queue_email_ack(value)
                value = case(lead, lock=True)
                if value['phase'] == 'Queued':
                    try_assign(value)
                elif value['phase'] == 'Waiting' and value.get('wait_until') and get_datetime(value['wait_until']) <= now_datetime():
                    # Recheck persisted messages: a reply that arrived before the
                    # deadline wins even if the event handler was delayed.
                    reply = frappe.get_all(s.MESSAGE, filters={'conversation': value.get('conversation'), 'direction': 'Inbound',
                        'sent_at': ['>=', value['last_contact_at']]}, fields=['name', 'sent_at'], order_by='sent_at desc', limit=1) if value.get('conversation') else []
                    if reply:
                        reply_received(value, frappe.get_doc(s.MESSAGE, reply[0].name))
                    elif cint(value.get('followups')) < 1:
                        due = add_to_date(now_datetime(), seconds=seconds(value))
                        task = open_task(value, 'followup', due)
                        value.update(phase='Follow-up Due', followup_task=task, task_due=str(due), wait_until=None)
                        save_case(value)
                    else:
                        close_followup(value)
                        current.status = 'Nurture'
                        current.save(ignore_permissions=True)
                        value.update(phase='Nurture', wait_until=None)
                        save_case(value)
                elif value['phase'] == 'Follow-up Due' and value.get('task_due') and get_datetime(value['task_due']) <= now_datetime() and not value.get('reminded_at'):
                    notify(value.get('assigned_to'), 'CRM02: đến lịch liên hệ lại', 'CRM Task', value['followup_task'])
                    value['reminded_at'] = str(now_datetime())
                    save_case(value)
                count += 1
        except Exception as error:
            frappe.db.rollback()
            # No customer content, peer ID, credentials or raw exception message.
            frappe.logger('hasaki_social_inbox').warning('CRM02 scheduler: %s', type(error).__name__)
    with s.inbound_transaction('Facebook'):
        remind_aftercare()
        from hasaki_social_inbox.business import assign_waiting_sales
        assign_waiting_sales()
    return {'processed': count}


@frappe.whitelist(methods=['POST'])
def record_activity(lead, purpose, channel, note, request_id, performed=0):
    """Explicit staff record for a completed phone contact, never a dial attempt.

    A queued email is not accepted here as proof of delivery; email receipts
    are handled by the Email Queue hook. DEMO records remain clearly TEST.
    """
    if purpose not in ('acknowledgement', 'contact', 'reply') or channel != 'Phone':
        c.fail('Select a completed phone acknowledgement, contact or reply')
    if str(performed) not in ('1', 'true', 'True'):
        c.fail('Confirm that the phone interaction actually occurred')
    with s.inbound_transaction('Facebook'):
        prospect = frappe.get_doc('CRM Lead', lead)
        prospect.check_permission('write')
        value = case(lead, lock=True)
        if not value:
            c.fail('CRM02 consultation required')
        if value.get('conversation'):
            s.get_conversation('Facebook', value['conversation'])
        elif not manager() and purpose != 'acknowledgement' and value.get('assigned_to') != frappe.session.user:
            frappe.throw('Assigned consultant required', frappe.PermissionError)
        if prospect.converted or prospect.status in TERMINAL:
            c.fail('Use the Deal for a closed or converted Lead')
        content = s.text(note, 2000)
        from hasaki_social_inbox.payments import request_id as valid_request
        valid_request(request_id)
        name = identifier('Phone', lead + ':' + request_id)
        if frappe.db.exists('Communication', name):
            old = frappe.get_doc('Communication', name)
            if old.subject != 'CRM02 Phone ' + purpose or old.content != '<p>' + escape(content) + '</p>':
                c.fail('Phone request ID reused with different content')
            return {'communication': name, 'performed': True, 'duplicate': True}
        comm = frappe.get_doc({'doctype': 'Communication', 'name': name, 'communication_type': 'Communication',
            'communication_medium': 'Phone', 'sent_or_received': 'Received' if purpose == 'reply' else 'Sent',
            'reference_doctype': 'CRM Lead', 'reference_name': lead, 'subject': 'CRM02 Phone ' + purpose,
            'content': '<p>' + escape(content) + '</p>', 'communication_date': now_datetime()})
        comm.flags.name_set = True
        comm.insert(ignore_permissions=True)
        if purpose == 'acknowledgement':
            if not value.get('ack_at'):
                value.update(ack_at=str(now_datetime()), ack_ref=comm.name, ack_channel='Phone', phase='Queued')
                save_case(value)
                try_assign(value)
        elif purpose == 'contact':
            contact_performed(value, comm.name, comm.communication_date)
        else:
            reply_received(value, frappe._dict(name=comm.name, sent_at=comm.communication_date))
        return {'communication': comm.name, 'performed': True}


def email_queue_changed(doc, method=None):
    if doc.status != 'Sent' or not doc.communication:
        return
    comm = frappe.get_doc('Communication', doc.communication)
    if comm.reference_doctype != 'CRM Lead':
        return
    value = case(comm.reference_name, lock=True)
    if not value:
        return
    if value.get('ack_ref') == comm.name and not value.get('ack_at'):
        value.update(ack_at=str(now_datetime()), phase='Queued')
        save_case(value)
        try_assign(value)
    elif comm.sent_or_received == 'Sent':
        contact_performed(value, comm.name, now_datetime())


def communication_received(doc, method=None):
    if doc.reference_doctype == 'CRM Lead' and doc.sent_or_received == 'Received' and doc.communication_medium == 'Email':
        value = case(doc.reference_name, lock=True)
        if value:
            reply_received(value, frappe._dict(name=doc.name, sent_at=doc.communication_date or now_datetime()))


def call_changed(doc, method=None):
    if doc.get('reference_doctype') != 'CRM Lead' or doc.get('status') != 'Completed':
        return
    value = case(doc.get('reference_docname'), lock=True)
    if not value:
        return
    at = doc.get('end_time') or doc.get('start_time') or now_datetime()
    if doc.get('type') == 'Outgoing':
        contact_performed(value, doc.name, at)
    elif doc.get('type') == 'Incoming':
        reply_received(value, frappe._dict(name=doc.name, sent_at=at))


def remind_aftercare():
    for row in frappe.get_all('Comment', filters={'subject': TASK_SUBJECT}, pluck='reference_name'):
        value = task_metadata(row)
        if not value or value['purpose'] != 'aftercare' or value.get('reminded_at'):
            continue
        task = frappe.get_doc('CRM Task', row)
        if task.status not in ('Done', 'Canceled') and task.due_date and get_datetime(task.due_date) <= now_datetime():
            notify(task.assigned_to, 'CRM02: đến lịch chăm sóc sau mua', 'CRM Task', row)
            value['reminded_at'] = str(now_datetime())
            write_record('Task', value['key'], 'CRM Task', row, value, replace=True)


def social_order(doc):
    key = doc.integration_key or ''
    match = re.fullmatch(r'social:(?:messenger|demo):([a-f0-9]{64}):[a-zA-Z0-9-]{16,64}', key)
    if doc.source_channel != 'Manual' or not match:
        return None
    if not frappe.db.exists(s.CONVERSATION, match.group(1)):
        c.fail('CRM02 order conversation is missing')
    conversation = frappe.get_doc(s.CONVERSATION, match.group(1))
    if not conversation.customer or doc.customer != conversation.customer or doc.lead != conversation.lead or doc.deal != conversation.deal:
        c.fail('CRM02 order must retain its verified Contact, Lead and Deal')
    return conversation


def finance(user=None):
    return social_roles.persona(user) in ('admin','manager','sales')


def warehouse(user=None):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): return policy.can('fulfill',user)
    return manager(user) or WAREHOUSE in frappe.get_roles(user or frappe.session.user)


def consultant(user=None):
    user = user or frappe.session.user
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): return policy.can('consult',user)
    roles = set(frappe.get_roles(user))
    return manager(user) or (bool(roles.intersection({'Sales User','CSKH Hasaki'}))
        and not roles.intersection({MARKETING,WAREHOUSE,CASHIER}))


def paid_total(order, proposed=None):
    rows = frappe.db.sql('SELECT name,status,amount,transaction_id FROM `tabHSK Payment` WHERE `order`=%s FOR UPDATE', (order.name,), as_dict=True)
    if proposed:
        rows = [r for r in rows if r.name != proposed.name] + [proposed]
    if any(r.status in ('Refunded', 'PartiallyRefunded') for r in rows):
        c.fail('CRM02 refund requires the separate exception workflow')
    return sum((Decimal(str(r.amount)) for r in rows if r.status == 'Paid'), Decimal(0))


def delivery(order):
    return read_record('Delivery', order) or {}


def complete_conditions(order):
    if order.status == 'Cancelled':
        return False
    return (Decimal(str(order.grand_total)) > 0 and delivery(order.name).get('status') == 'Delivered'
        and paid_total(order) == Decimal(str(order.grand_total)))


def order_validate(doc, method=None):
    before = doc.get_doc_before_save()
    if before and (before.integration_key or '').startswith(('social:messenger:', 'social:demo:')):
        if any(doc.get(f) != before.get(f) for f in ('source_channel', 'integration_key', 'customer', 'lead', 'deal')):
            c.fail('CRM02 order identity cannot be relinked or reclassified')
    conversation = social_order(doc)
    if not conversation:
        return
    if not manager() and not frappe.flags.get('crm02_finalizing') and {MARKETING,CASHIER}.intersection(frappe.get_roles()):
        frappe.throw('Sales or Warehouse permission required for order edits', frappe.PermissionError)
    if not manager() and not frappe.flags.get('crm02_finalizing'):
        conversation.check_permission('write')
    changed = doc.is_new() or not before or doc.status != before.status
    if before and (doc.integration_key != before.integration_key or doc.customer != before.customer or doc.lead != before.lead or doc.deal != before.deal):
        c.fail('CRM02 order identity cannot be relinked')
    if before and doc.status != before.status:
        from hasaki_social_inbox.workflow import ORDER_NEXT
        if doc.status not in ORDER_NEXT.get(before.status, ()):
            c.fail('Invalid CRM02 order status transition')
    if changed and doc.status in ('Shipping', 'Completed') and not warehouse() and not frappe.flags.get('crm02_finalizing'):
        frappe.throw('Warehouse permission required for delivery transitions', frappe.PermissionError)
    if doc.status == 'Completed' and (changed or before and doc.grand_total != before.grand_total) and not complete_conditions(doc):
        c.fail('Complete CRM02 only after successful delivery and full payment reconciliation')
    financial_changed = doc.is_new() or not before or any(doc.get(f) != before.get(f) for f in ('grand_total','shipping_total','discount_total'))
    if before and [(r.product,r.qty,r.unit_price,r.discount_amount,r.line_total) for r in doc.items] != [(r.product,r.qty,r.unit_price,r.discount_amount,r.line_total) for r in before.items]:
        financial_changed = True
    if financial_changed:
        from hasaki_social_inbox.business_policy import enabled as refactor_enabled
        if before and refactor_enabled() and read_record('Sale',conversation.name+':'+str(conversation.deal)):
            c.fail('Sản phẩm và giá trị đơn đã chốt được giữ theo báo giá đã xác nhận.')
        if not manager() and WAREHOUSE in frappe.get_roles():
            frappe.throw('Warehouse may update fulfillment, not prices or item quantities', frappe.PermissionError)
        total = sum((Decimal(str(r.line_total)) for r in doc.items), Decimal(0)) + Decimal(str(doc.shipping_total or 0))
        if total != Decimal(str(doc.grand_total)):
            c.fail('CRM02 total must match its item totals and shipping amount')


def deal_validate(doc, method=None):
    from hasaki_social_inbox import business_policy as policy
    before=doc.get_doc_before_save()
    if policy.enabled() and before and before.get('lead') and case(before.lead):
        if doc.get('lead')!=before.lead or [r.contact for r in doc.contacts]!=[r.contact for r in before.contacts]:
            c.fail('Không thay đổi khách hàng hoặc Lead của cơ hội đã được xác minh trong CRM02.')
    if policy.enabled() and policy.persona()=='care' and doc.get('lead') and case(doc.lead):
        conversation=frappe.flags.get('hsk_qualify_conversation')
        if not doc.is_new() or not conversation or frappe.db.get_value(s.CONVERSATION,conversation,'lead')!=doc.lead:
            frappe.throw('CSKH chỉ tạo cơ hội từ hồ sơ đủ điều kiện đang phụ trách.',frappe.PermissionError)
    if not manager() and not frappe.flags.get('crm02_finalizing') and {MARKETING,WAREHOUSE,CASHIER}.intersection(frappe.get_roles()):
        frappe.throw('This department may read Deals but cannot edit them', frappe.PermissionError)
    if doc.status != 'Won' or not doc.has_value_changed('status'):
        return
    orders = frappe.get_all('HSK Order', filters={'deal': doc.name, 'source_channel': 'Manual', 'integration_key': ['like', 'social:%']}, pluck='name')
    value = case(doc.lead) if doc.lead else None
    if not orders and not value:
        return  # Existing non-CRM02 Deals keep native CRM behavior.
    active = [frappe.get_doc('HSK Order', name, for_update=True) for name in orders]
    active = [r for r in active if r.status != 'Cancelled']
    if not active or any(r.status != 'Completed' or not complete_conditions(r) for r in active):
        c.fail('Deal Won requires completed, delivered and fully reconciled CRM02 orders')


def payment_validate(doc, method=None):
    before = doc.get_doc_before_save()
    if before and before.order != doc.order and social_order(frappe.get_doc('HSK Order', before.order)):
        c.fail('A CRM02 payment cannot be moved to another order')
    row = frappe.get_doc('HSK Order', doc.order, for_update=True)
    conversation = social_order(row)
    if not conversation:
        return
    changed = doc.is_new() or not before or any(doc.get(k) != before.get(k) for k in ('status', 'amount', 'transaction_id', 'paid_at', 'order', 'payment_method', 'payment_integration_key'))
    if not changed:
        return
    from hasaki_social_inbox.social_flow import cod_collection_scope
    scoped_cod=cod_collection_scope(doc,row)
    if not manager() and not scoped_cod:
        conversation.check_permission('write')
    if before and before.status == 'Paid' and any(doc.get(k) != before.get(k)
            for k in ('status','amount','transaction_id','paid_at','payment_method','payment_integration_key')):
        c.fail('A reconciled CRM02 receipt is immutable; use the separate exception workflow')
    if doc.status == 'Paid':
        if not finance() and not scoped_cod:
            frappe.throw('Chỉ Sale phụ trách hoặc Quản lý được đối soát thanh toán.', frappe.PermissionError)
        if row.status == 'Cancelled':
            c.fail('A cancelled CRM02 order cannot receive a payment')
        if not doc.transaction_id or not doc.paid_at or Decimal(str(doc.amount)) <= 0:
            c.fail('A confirmed payment needs amount, reconciliation reference and paid_at')
        if get_datetime(doc.paid_at) > now_datetime() or get_datetime(doc.paid_at) < get_datetime(row.order_date):
            c.fail('Invalid payment confirmation time')
        if c.test_order(row) and not str(doc.transaction_id).startswith('TEST-'):
            c.fail('TEST reconciliation references must start TEST-')
        if frappe.db.exists('HSK Payment', {'transaction_id': doc.transaction_id, 'name': ['!=', doc.name or '']}):
            c.fail('Reconciliation reference already used')
        # A deterministic primary key reserves the reconciliation reference in
        # the DB transaction, including concurrent native Desk/REST saves that
        # do not use the Payment API's Redis lock. No shared schema alteration.
        reserved = write_record('Reconciliation', doc.transaction_id, 'HSK Order', row.name,
            {'payment':doc.name,'order':row.name,'amount':str(doc.amount),'confirmed_by':frappe.session.user})
        if reserved.get('payment') != doc.name or reserved.get('order') != row.name:
            c.fail('Reconciliation reference already reserved by another payment')
    total = paid_total(row, doc)
    if total > Decimal(str(row.grand_total)):
        c.fail('Payment exceeds the remaining CRM02 balance')
    if row.status == 'Completed' and total != Decimal(str(row.grand_total)):
        c.fail('Reopen the CRM02 exception workflow before changing settled payments')


def finalize(order):
    if not social_order(order) or not complete_conditions(order):
        return False
    if order.status != 'Shipping' and order.status != 'Completed':
        return False
    old = frappe.flags.get('crm02_finalizing')
    try:
        frappe.flags.crm02_finalizing = True
        if order.status != 'Completed':
            order.status = 'Completed'
            order.save(ignore_permissions=True)
        from frappe.desk.form.assign_to import close_all_assignments
        close_all_assignments('HSK Order', order.name, ignore_permissions=True)
        ensure_aftercare(order)
        if order.deal:
            deal = frappe.get_doc('CRM Deal', order.deal, for_update=True)
            if deal.status not in ('Won', 'Lost'):
                others = frappe.get_all('HSK Order', filters={'deal': deal.name, 'source_channel': 'Manual', 'integration_key': ['like', 'social:%'], 'status': ['!=', 'Cancelled']}, pluck='name')
                if all(frappe.db.get_value('HSK Order', n, 'status') == 'Completed' and complete_conditions(frappe.get_doc('HSK Order', n)) for n in others):
                    deal.status = 'Won'
                    deal.save(ignore_permissions=True)
    finally:
        frappe.flags.crm02_finalizing = old
    return True


def payment_changed(doc, method=None):
    # COD collection and the new delivery evidence must finalize together. An
    # earlier Delivered/partial attempt must not complete the Order mid-action.
    collection=frappe.flags.get('hsk_cod_delivery_collection')
    if isinstance(collection,dict) and collection.get('actor')==frappe.session.user and collection.get('order')==doc.order and collection.get('payment')==doc.name:return
    row = frappe.get_doc('HSK Order', doc.order, for_update=True)
    if social_order(row) and doc.status == 'Paid':
        finalize(row)


def order_changed(doc, method=None):
    if social_order(doc) and doc.status == 'Completed' and not frappe.flags.get('crm02_finalizing'):
        finalize(doc)


def ensure_aftercare(order):
    if not order.lead:
        return
    value = case(order.lead, lock=True)
    if not value or not complete_conditions(order):
        return
    if social_roles.enabled() and value.get('conversation'):
        users=sorted(u for u in frappe.get_all('User',filters={'enabled':1,'user_type':'System User','crm_availability':'Available'},pluck='name') if social_roles.persona(u)=='care')
        if not users:c.fail('Chưa có nhân viên CSKH đang sẵn sàng nhận chăm sóc sau mua.')
        value['care_owner']=min(users,key=lambda u:(frappe.db.count('CRM Task',{'assigned_to':u,'status':['not in',['Done','Canceled']]}),u))
    due = add_to_date(now_datetime(), seconds=seconds(value, 'aftercare'))
    task = open_task(value, 'aftercare', due, order.name)
    if frappe.db.get_value('CRM Task', task, 'status') in ('Done', 'Canceled'):
        return
    value.update(phase='Aftercare', deal=order.deal, aftercare_task=task, aftercare_order=order.name, wait_until=None)
    close_followup(value)
    save_case(value)
    if value.get('conversation') and value.get('care_owner'):
        conv = frappe.get_doc(s.CONVERSATION, value['conversation'])
        if not social_roles.enabled():share_context(conv, value['care_owner'])
        if not social_roles.enabled() and conv.assigned_to != value['care_owner']:
            previous = conv.assigned_to
            conv.assigned_to = value['care_owner']
            s.internal(conv).save(ignore_permissions=True)
            assignment_audit(value, 'CSKH Aftercare', conv.assigned_to, previous, order.name)


def context(conversation, write=False):
    from hasaki_social_inbox.workflow import active
    doc = active(conversation, 'Facebook', write)
    if not doc.lead:
        c.fail('Link a consultation Lead first')
    value = case(doc.lead, lock=write)
    if not value:
        c.fail('This legacy conversation is not enrolled in CRM02; start consultation explicitly')
    if not frappe.flags.get('hsk_fulfillment_order'):
        frappe.get_doc('CRM Lead', doc.lead).check_permission('read')
    return doc, value


@frappe.whitelist(methods=['POST'])
def record_delivery(conversation, order, status, request_id, note='', confirmed=0):
    from hasaki_social_inbox import social_flow
    if social_flow.record(order) and social_roles.persona()!='warehouse':frappe.throw('Chỉ Kho được xác nhận giao hàng.',frappe.PermissionError)
    if not warehouse():
        frappe.throw('Warehouse permission required', frappe.PermissionError)
    if str(confirmed) not in ('1', 'true', 'True'):
        c.fail('Confirm the actual delivery result')
    if status not in ('Delivered', 'Failed'):
        c.fail('Select a delivery result')
    note = s.text(note, 1000)
    with s.inbound_transaction('Facebook'):
        doc, value = context(conversation, True)
        row = c.linked_order(doc, order)
        row.check_permission('write')
        from hasaki_social_inbox.payments import request_id as valid_request
        valid_request(request_id)
        historical = read_record('Outcome', request_id)
        if historical:
            if any(historical.get(k) != v for k,v in {'order':row.name,'conversation':doc.name,'status':status,'note':note}.items()):
                c.fail('Delivery request ID reused')
            return dict(historical, duplicate=True)
        previous = delivery(row.name)
        if previous.get('request_id') == request_id:
            if previous.get('status') != status or previous.get('note') != note:
                c.fail('Delivery request ID reused')
            return previous
        if row.status != 'Shipping':
            c.fail('Delivery result requires an order currently Shipping')
        if not manager() and not frappe.db.exists('ToDo', {'reference_type': 'HSK Order', 'reference_name': row.name, 'allocated_to': frappe.session.user, 'status': 'Open'}):
            frappe.throw('Receive the warehouse handoff first', frappe.PermissionError)
        from hasaki_social_inbox.payments import request_id as valid_request
        valid_request(request_id)
        data = {'order': row.name, 'conversation': doc.name, 'status': status, 'note': note,
            'verified_by': frappe.session.user, 'verified_at': str(now_datetime()), 'request_id': request_id}
        write_record('Delivery', row.name, 'HSK Order', row.name, data, replace=True)
        # Preserve every delivery attempt as a separate immutable audit record.
        write_record('Outcome', request_id, 'HSK Order', row.name, data)
        if status == 'Delivered':
            finalize(row)
        else:
            value.update(delivery_exception=row.name)
            save_case(value)
            notify(value.get('assigned_to'), 'CRM02: giao hàng thất bại, cần xử lý ngoại lệ', 'HSK Order', row.name)
        return dict(data, order_completed=frappe.db.get_value('HSK Order', row.name, 'status') == 'Completed',
            assigned_to=frappe.db.get_value(s.CONVERSATION, doc.name, 'assigned_to'))


@frappe.whitelist(methods=['POST'])
def handoff(conversation, department, user, order=None):
    from hasaki_social_inbox import business_policy as policy
    if department == 'Management' and policy.enabled(): c.fail('Đối soát thanh toán đã chuyển sang Quản lý.')
    if department not in ('Sales', 'Warehouse', 'CSKH', 'Management'):
        c.fail('Invalid handoff department')
    with s.inbound_transaction('Facebook'):
        doc, value = context(conversation, True)
        roles = set(frappe.get_roles(user))
        allowed = {'Sales': {'Sales User', 'Sales Manager'}, 'Warehouse': {WAREHOUSE}, 'CSKH': {'CSKH Hasaki'}, 'Management': {'Sales Manager'}}[department]
        if not roles.intersection(allowed) or not frappe.db.get_value('User', user, 'enabled') or frappe.db.get_value('User', user, 'crm_availability') != 'Available':
            c.fail('Choose an Available staff member in the receiving department')
        from frappe.desk.form.assign_to import _add
        previous = doc.assigned_to
        if department in ('Warehouse', 'Management'):
            if not order:
                c.fail('Select the Order to hand over')
            row = c.linked_order(doc, order)
            row.check_permission('write')
            if not manager() and not {'Sales User', 'CSKH Hasaki'}.intersection(frappe.get_roles()):
                frappe.throw('Sales handoff permission required', frappe.PermissionError)
            if row.status not in (('Pending', 'Processing') if department == 'Warehouse' else ('Pending', 'Processing', 'Shipping')):
                c.fail('Only open orders can be handed over')
            target_dt, target_name = 'HSK Order', order
            if doc.deal and department == 'Warehouse':
                deal = frappe.get_doc('CRM Deal', doc.deal)
                deal.check_permission('write')
                deal.status = 'Cho giao hang'
                deal.save()
        else:
            target_dt = 'CRM Lead' if policy.enabled() and department=='CSKH' else ('CRM Deal' if doc.deal else 'CRM Lead')
            target_name = doc.lead if target_dt=='CRM Lead' else doc.deal
            if policy.enabled() and department=='Sales' and policy.persona()=='care':
                # Handover is a separate business permission, not a grant to edit
                # commercial Deal fields. The caller must own this consultation.
                policy.require('handoff_sales')
                if doc.assigned_to!=frappe.session.user or frappe.db.get_value('CRM Lead',doc.lead,'lead_owner')!=frappe.session.user:
                    frappe.throw('Chỉ CSKH phụ trách được bàn giao hồ sơ tư vấn này.',frappe.PermissionError)
                if not doc.deal or frappe.db.get_value('CRM Deal',doc.deal,'lead')!=doc.lead:
                    c.fail('Chuyển đổi khách hàng tiềm năng trước khi bàn giao Kinh doanh.')
                frappe.get_doc(target_dt,target_name).check_permission('read')
            else:
                frappe.get_doc(target_dt, target_name).check_permission('write')
        if (previous == user or department in ('Management',)) and frappe.db.exists('ToDo', {'reference_type': target_dt, 'reference_name': target_name, 'allocated_to': user, 'status': 'Open'}):
            return {'assigned_to': user, 'duplicate': True}
        from frappe.desk.form.assign_to import clear
        if department == 'Warehouse':
            # Retired cashier assignments are migrated before account disablement.
            from frappe.desk.form.assign_to import remove
            existing = frappe.get_all('ToDo', filters={'reference_type':target_dt,
                'reference_name':target_name,'status':'Open'}, pluck='allocated_to')
            for assignee in set(existing):
                if CASHIER not in frappe.get_roles(assignee) and not (policy.enabled() and policy.can('reconcile',assignee)):
                    remove(target_dt, target_name, assignee)
        elif department not in ('Management',):
            clear(target_dt, target_name, ignore_permissions=True)
        _add({'assign_to': [user], 'doctype': target_dt, 'name': target_name,
            'description': 'CRM02 handoff: ' + department, 'notify': True}, ignore_permissions=True)
        share_context(doc, user)
        doc.reload()
        if department not in ('Management',) and not ((policy.enabled() or social_roles.enabled()) and department=='Warehouse'):
            doc.assigned_to = user
            s.internal(doc).save(ignore_permissions=True)
        if department == 'CSKH':
            value['care_owner'] = user
        if department in ('Sales','CSKH'):
            value['assigned_to'] = user
        assignment_audit(value, department, user, previous, order)
        save_case(value)
        if policy.enabled():
            policy.revoke_stale_shares(target_dt,target_name)
            if doc.customer:policy.revoke_stale_shares('Contact',doc.customer)
        return {'assigned_to': doc.assigned_to, 'duplicate': False}


def task_metadata(name):
    rows = frappe.get_all('Comment', filters={'subject': TASK_SUBJECT, 'reference_doctype': 'CRM Task', 'reference_name': str(name)}, fields=['content'])
    if not rows:
        return None
    try:
        key = json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>', rows[0].content, re.S).group(1)))['key']
    except (ValueError, KeyError, AttributeError):
        c.fail('Invalid CRM02 task metadata')
    return read_record('Task', key)


@frappe.whitelist(methods=['POST'])
def complete_task(conversation, task, outcome, complaint=0):
    with s.inbound_transaction('Facebook'):
        meta = task_metadata(task)
        row = frappe.get_doc('CRM Task', task);row.check_permission('write')
        if social_roles.enabled() and social_roles.persona()=='care':
            if not meta or meta.get('purpose')!='aftercare' or meta.get('conversation')!=conversation or row.assigned_to!=frappe.session.user:
                frappe.throw('Chỉ CSKH phụ trách được ghi kết quả sau mua.',frappe.PermissionError)
            doc=frappe.get_doc(s.CONVERSATION,conversation);value=case(doc.lead,lock=True)
        else:doc,value=context(conversation,True)
        if not meta or meta.get('conversation') != doc.name:
            frappe.throw('Task is not part of this consultation', frappe.PermissionError)
        row = frappe.get_doc('CRM Task', task)
        row.check_permission('write')
        if not manager() and row.assigned_to != frappe.session.user:
            frappe.throw('Only the assigned staff member may complete the task', frappe.PermissionError)
        if meta['purpose'] == 'followup':
            c.fail('A follow-up closes after an actual contact or customer reply, not a completion click')
        order = frappe.get_doc('HSK Order', meta['order'])
        if order.status != 'Completed' or not complete_conditions(order):
            c.fail('Aftercare requires a completed, reconciled order')
        note = s.text(outcome, 4000)
        if row.status == 'Done':
            if meta.get('outcome') != note or bool(meta.get('complaint_handoff')) != bool(cint(complaint)):
                c.fail('Aftercare already has a different result')
            return {'task': str(row.name), 'status': row.status, 'duplicate': True}
        meta.update(outcome=note, completed_at=str(now_datetime()), completed_by=frappe.session.user,
            complaint_handoff=bool(cint(complaint)), handoff_module='Nghi' if cint(complaint) else None)
        write_record('Task', meta['key'], 'CRM Task', row.name, meta, replace=True)
        with internal_write():
            row.status = 'Done'
            row.save()
        from frappe.desk.form.assign_to import close_all_assignments
        close_all_assignments('CRM Task', row.name, ignore_permissions=True)
        value.update(phase='Closed')
        save_case(value)
        return {'task': str(row.name), 'status': row.status, 'duplicate': False, 'complaint_handoff': bool(cint(complaint))}


def task_validate(doc, method=None):
    if not doc.is_new() and doc.has_value_changed('status') and doc.status == 'Done' and task_metadata(doc.name) and not frappe.flags.get('hsk_crm02_internal'):
        c.fail('Record the CRM02 task result through its consultation workflow')


def summary(conversation):
    doc = s.get_conversation('Facebook', conversation)
    value = case(doc.lead) if doc.lead else None
    if not value:
        return {'enrolled': False}
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and policy.persona()=='marketing':
        return {'enrolled':True,'phase':value['phase'],'acknowledged':bool(value.get('ack_at')),'ack_channel':value.get('ack_channel'),'assigned_to':doc.assigned_to,'tasks':[],'skin_profile':None,'handoffs':[],'can_deliver':False,'can_reconcile':False}
    tasks = []
    for row in frappe.get_all('Comment', filters={'subject': TASK_SUBJECT}, fields=['reference_name']):
        meta = task_metadata(row.reference_name)
        if meta and meta.get('lead') == doc.lead and frappe.has_permission('CRM Task', 'read', meta['task']):
            task = frappe.get_doc('CRM Task', meta['task'])
            tasks.append({**{f: task.get(f) for f in ('name', 'title', 'status', 'due_date', 'assigned_to')}, 'purpose': meta['purpose'], 'order': meta.get('order'), 'outcome': meta.get('outcome'), 'app_owned': True})
    profile = frappe.db.get_value('HSK Skin Profile', {'lead': doc.lead}, 'name')
    profile_data = None
    if profile and frappe.has_permission('HSK Skin Profile', 'read', profile):
        profile_data = frappe.get_doc('HSK Skin Profile', profile).as_dict()
    handoffs = frappe.get_all('Comment', filters={'subject': 'HSK CRM02 Handoff', 'reference_doctype': 'CRM Lead', 'reference_name': doc.lead}, fields=['content'], order_by='creation desc', limit=30)
    history = []
    for row in handoffs:
        key = json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>', row.content, re.S).group(1)))['key']
        history.append(read_record('Handoff', key))
    return {'enrolled': True, 'phase': value['phase'], 'acknowledged': bool(value.get('ack_at')),
        'ack_channel': value.get('ack_channel'), 'wait_until': value.get('wait_until'), 'followups': value.get('followups', 0),
        'assigned_to': value.get('assigned_to'), 'care_owner': value.get('care_owner'), 'tasks': tasks,
        'skin_profile': profile_data, 'handoffs': history, 'can_deliver': warehouse(), 'can_reconcile': finance()}


@frappe.whitelist(methods=['POST'])
def save_skin_profile(conversation, consent, skin_type='', skin_condition='', needs='', budget=0, notes='', allergies=''):
    if str(consent) not in ('1', 'true', 'True'):
        return {'stored': False, 'reason': 'Customer did not consent; consultation may continue'}
    with s.inbound_transaction('Facebook'):
        doc, value = context(conversation, True)
        if not consultant():
            frappe.throw('Consultant permission required', frappe.PermissionError)
        name = frappe.db.get_value('HSK Skin Profile', {'lead': doc.lead}, 'name')
        profile = frappe.get_doc('HSK Skin Profile', name) if name else frappe.new_doc('HSK Skin Profile')
        profile.update({'lead': doc.lead, 'customer': doc.customer, 'deal': doc.deal, 'conversation': doc.name,
            'skin_type': skin_type, 'skin_condition': skin_condition, 'needs': needs, 'budget': budget,
            'notes': notes, 'allergies': allergies, 'consent': 1})
        profile.save()
        return {'stored': True, 'name': profile.name}


def sync_profile_links(conversation):
    """Retain a consented Lead profile when Contact is verified later."""
    if not conversation.lead:
        return
    name = frappe.db.get_value('HSK Skin Profile', {'lead': conversation.lead}, 'name')
    if name:
        row = frappe.get_doc('HSK Skin Profile', name)
        if (row.customer or None, row.deal or None) != (conversation.customer or None, conversation.deal or None):
            row.customer, row.deal = conversation.customer, conversation.deal
            row.save(ignore_permissions=True)


def skin_query(user=None):
    user = user or frappe.session.user
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not policy.can('skin',user): return '1=0'
    if manager(user):
        return ''
    if not consultant(user):
        return '1=0'
    staff = frappe.db.escape(user)
    return ('(`tabHSK Skin Profile`.lead in (select name from `tabCRM Lead` where lead_owner=' + staff +
        ') OR `tabHSK Skin Profile`.conversation in (select name from `tabHSK Social Conversation` where assigned_to=' + staff + '))')


def skin_permission(doc, user=None, permission_type=None, ptype=None):
    user = user or frappe.session.user
    permission_type=permission_type or ptype
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not policy.can('skin',user): return False
    if permission_type in ('delete', 'share', 'submit', 'cancel'):
        return False
    if manager(user):
        return True
    if not consultant(user):
        return False
    if not doc.lead:
        return permission_type == 'create'
    return frappe.db.get_value('CRM Lead', doc.lead, 'lead_owner') == user or (doc.conversation and frappe.db.get_value(s.CONVERSATION, doc.conversation, 'assigned_to') == user)


@frappe.whitelist(methods=['GET'])
def roster():
    from hasaki_social_inbox.permissions import require_staff
    require_staff()
    roles = set(frappe.get_roles())
    result = {'Sales': [], 'Warehouse': [], 'CSKH': [],
        'can_consult': consultant(),
        'can_handoff': consultant()}
    for row in frappe.get_all('User', filters={'enabled': 1, 'user_type': 'System User', 'crm_availability': 'Available'}, fields=['name', 'full_name'], limit=500):
        staff = set(frappe.get_roles(row.name))
        for department, allowed in [('Sales', {'Sales User', 'Sales Manager'}), ('Warehouse', {WAREHOUSE}), ('CSKH', {'CSKH Hasaki'})]:
            if department == 'Sales' and not consultant(row.name):
                continue
            if staff.intersection(allowed):
                result[department].append(dict(row))
    return result


def cashier_access(conversation, user, write=False):
    """Explicit native order assignment grants finance collaboration only."""
    if CASHIER not in frappe.get_roles(user):
        return False
    return bool(frappe.db.sql("""SELECT 1 FROM `tabHSK Order` o JOIN `tabToDo` t
        ON t.reference_type='HSK Order' AND t.reference_name=o.name
        WHERE o.source_channel='Manual' AND o.integration_key LIKE %s
        AND t.allocated_to=%s AND t.status IN %s LIMIT 1""",
        ('social:%%:' + conversation + ':%%', user, ('Open',) if write else ('Open','Closed'))))


def share_context(conversation, user):
    """Native read-only shares retain context without changing Lead/Deal owners."""
    from frappe.share import add_docshare as add
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and policy.persona(user)=='warehouse': return
    for dt, name in [('CRM Lead',conversation.lead),('CRM Deal',conversation.deal),('Contact',conversation.customer)]:
        if name and not frappe.has_permission(dt,'read',name,user=user):
            if policy.enabled() and policy.document_permission(frappe.get_doc(dt,name),user,'read') is False:
                continue
            add(dt,name,user,read=1,write=0,share=0,notify=0,flags={'ignore_share_permission':True})


def department_permission(doc, user=None, permission_type=None, ptype=None):
    from hasaki_social_inbox.social_flow import order_permission,customer_lead_permission,delivery_stage_permission
    result=delivery_stage_permission(doc,user,permission_type or ptype or 'read')
    if result is not None:return result
    result=customer_lead_permission(doc,user,permission_type or ptype or 'read')
    if result is not None:return result
    result=order_permission(doc,user,permission_type or ptype or 'read')
    if result is not None:return result
    user = user or frappe.session.user
    from hasaki_social_inbox import business_policy as policy
    if policy.permissions_enabled():
        return policy.document_permission(doc,user,ptype,permission_type)
    action = permission_type or ptype or 'read'
    if manager(user) or action in ('read','print','report','export'):
        return None
    roles = set(frappe.get_roles(user))
    if not roles.intersection({MARKETING,WAREHOUSE,CASHIER}):
        return None
    if doc.doctype == 'CRM Lead' and MARKETING in roles and action in ('create','write'):
        return None
    if doc.doctype in ('HSK Order','HSK Payment') and action in ('create','write'):
        if doc.doctype=='HSK Payment' and CASHIER not in roles:return False
        if doc.doctype=='HSK Order' and (action=='create' or not roles.intersection({WAREHOUSE,CASHIER})):return False
        order=doc if doc.doctype=='HSK Order' else frappe.get_doc('HSK Order',doc.order)
        # New department grants never extend write access to Woo/frozen data.
        # Cashier needs the order write permission check for reconciliation,
        # while order_validate still rejects actual native Cashier order edits.
        if not social_order(order):return False
        return None if frappe.db.exists('ToDo',{'reference_type':'HSK Order','reference_name':order.name,'allocated_to':user,'status':'Open'}) else False
    return False
