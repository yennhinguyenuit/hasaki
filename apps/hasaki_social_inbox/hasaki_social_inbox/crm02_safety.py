"""Reviewed additive hooks for Dataset preflight; frozen V1.0 is unchanged."""
import copy
import hashlib
import json
from pathlib import Path

APPROVED = {
    'HSK Order': {'validate': ['hasaki_social_inbox.crm02.order_validate', 'hasaki_social_inbox.social_flow.validate_order'], 'on_update': ['hasaki_social_inbox.crm02.order_changed', 'hasaki_social_inbox.social_flow.order_changed', 'hasaki_social_inbox.conversation_state.document_changed']},
    'HSK Payment': {'validate': ['hasaki_social_inbox.crm02.payment_validate', 'hasaki_social_inbox.social_flow.validate_payment'], 'on_update': ['hasaki_social_inbox.crm02.payment_changed', 'hasaki_social_inbox.social_flow.payment_changed']},
}


def validate_hooks(baseline, actual):
    root = Path(__file__).parent
    policy = json.loads((root / 'crm02_dataset_safety.json').read_text())
    if policy.get('doc_events') != APPROVED:
        return False
    files = ('crm02.py', 'crm02_assignment.py', 'crm02_safety.py', 'social_roles.py', 'social_flow.py', 'messenger_intake.py', 'sales_checkout.py', 'commerce_notifications.py', 'payment_events.py', 'conversation_state.py')
    if set(policy.get('source_sha256', {})) != set(files):
        return False
    for name in files:
        content = (root / name).read_text(encoding='utf-8')
        if hashlib.sha256(content.encode()).hexdigest() != policy['source_sha256'][name]:
            return False
    expected = copy.deepcopy(baseline)
    for dt, events in APPROVED.items():
        for event, methods in events.items():
            expected.setdefault(dt, {}).setdefault(event, []).extend(methods)
    return actual == expected
