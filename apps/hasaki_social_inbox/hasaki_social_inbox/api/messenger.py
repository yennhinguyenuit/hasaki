import frappe
from hasaki_social_inbox import services
CHANNEL = "Facebook"

@frappe.whitelist(methods=["GET"])
def conversations(mode="Demo", search="", status=None):
    return services.list_conversations(CHANNEL, mode, search, status)

@frappe.whitelist(methods=["GET"])
def history(conversation):
    return services.history(CHANNEL, conversation)

@frappe.whitelist(methods=["GET"])
def options():
    return services.options(CHANNEL)

@frappe.whitelist(methods=["POST"])
def receive_demo(external_user, message_content, event_id):
    services.require_staff()
    with services.inbound_transaction(CHANNEL):
        return services.demo_receive(CHANNEL, external_user, message_content, event_id)

@frappe.whitelist(methods=["POST"])
def send(conversation, message_content, request_id):
    return services.send(CHANNEL, conversation, message_content, request_id)

@frappe.whitelist(methods=["POST"])
def update(conversation, status=None, assigned_to=None, customer=None, lead=None, deal=None, consultation_request=None):
    return services.update_conversation(CHANNEL, conversation, status, assigned_to, customer, lead, deal, consultation_request)
