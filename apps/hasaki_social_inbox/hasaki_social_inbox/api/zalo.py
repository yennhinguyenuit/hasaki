"""Retired compatibility endpoints. No read, write, ingest or provider calls."""
import frappe

def removed():
    frappe.throw("Zalo integration has been removed",frappe.PermissionError)

@frappe.whitelist(methods=['GET'])
def conversations(mode='Demo',search='',status=None):return removed()
@frappe.whitelist(methods=['GET'])
def history(conversation):return removed()
@frappe.whitelist(methods=['GET'])
def options():return removed()
@frappe.whitelist(methods=['POST'])
def receive_demo(external_user,message_content,event_id):return removed()
@frappe.whitelist(methods=['POST'])
def send(conversation,message_content,request_id):return removed()
@frappe.whitelist(methods=['POST'])
def update(conversation,status=None,assigned_to=None,customer=None,lead=None,deal=None,consultation_request=None):return removed()
