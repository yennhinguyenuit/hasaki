"""Assigned CSKH work, without granting general Messenger or finance access."""
import frappe
from hasaki_social_inbox import business_policy as p, crm02 as b


"""Narrow aftercare projection, authorized by signed assignment even after Done."""
def _projection(task):
    p.require('aftercare')
    meta=b.task_metadata(task)
    if not meta or meta.get('purpose')!='aftercare':frappe.throw('Không tìm thấy công việc chăm sóc.',frappe.PermissionError)
    privileged=p.persona() in ('admin','manager')
    if not privileged and (p.persona()!='care' or meta.get('assigned_to')!=frappe.session.user):
        frappe.throw('Chỉ được xem công việc chăm sóc trong phạm vi được giao.',frappe.PermissionError)
    row=frappe.get_doc('CRM Task',task)
    if row.reference_doctype!='HSK Order' or row.reference_docname!=meta.get('order'):
        frappe.throw('Liên kết chăm sóc không hợp lệ.',frappe.PermissionError)
    order=frappe.get_doc('HSK Order',meta['order'])
    if order.lead!=meta.get('lead') or order.customer!=meta.get('customer'):
        frappe.throw('Liên kết khách hàng không hợp lệ.',frappe.PermissionError)
    return {'name':str(row.name),'title':'Chăm sóc sau mua – '+order.name,'order':order.name,
        'customer_name':frappe.db.get_value('Contact',order.customer,'full_name') or 'Khách hàng',
        'due_date':row.due_date,'status':row.status,'assigned_to_name':frappe.db.get_value('User',meta['assigned_to'],'full_name'),
        'completed_at':meta.get('completed_at'),'completed_by_name':frappe.db.get_value('User',meta.get('completed_by'),'full_name') if meta.get('completed_by') else None,
        'outcome':meta.get('outcome') or '', 'can_complete':row.status not in ('Done','Canceled') and meta.get('assigned_to')==frappe.session.user}


@frappe.whitelist(methods=['GET'])
def detail(task):
    return _projection(task)


@frappe.whitelist(methods=['GET'])
def listing(include_completed=0):
    p.require('aftercare')
    if p.persona() not in ('care','admin','manager'):frappe.throw('Không có quyền xem lịch sử chăm sóc.',frappe.PermissionError)
    result=[]
    for r in frappe.get_all('Comment',filters={'subject':b.TASK_SUBJECT,'reference_doctype':'CRM Task'},fields=['reference_name'],order_by='creation desc',page_length=500):
        meta=b.task_metadata(r.reference_name)
        if not meta or meta.get('purpose')!='aftercare':continue
        if p.persona() not in ('admin','manager') and meta.get('assigned_to')!=frappe.session.user:continue
        status=frappe.db.get_value('CRM Task',r.reference_name,'status')
        if status=='Canceled' or (not frappe.utils.cint(include_completed) and status=='Done'):continue
        result.append(_projection(r.reference_name))
    return sorted(result,key=lambda row:str(row['due_date'] or ''),reverse=True)


@frappe.whitelist(methods=['POST'])
def complete(task,outcome,complaint=0):
    p.require('aftercare')
    meta=b.task_metadata(task)
    if not meta or meta['purpose']!='aftercare' or meta['assigned_to']!=frappe.session.user:
        frappe.throw('Chỉ nhân viên phụ trách được ghi kết quả chăm sóc.',frappe.PermissionError)
    row=frappe.get_doc('CRM Task',task)
    if row.status=='Done':
        from hasaki_social_inbox import services as s,commerce as c
        if meta.get('completed_by')!=frappe.session.user or meta.get('outcome')!=s.text(outcome,4000) or bool(meta.get('complaint_handoff'))!=bool(frappe.utils.cint(complaint)):
            c.fail('Công việc đã hoàn tất với kết quả khác.')
        return {'task':str(row.name),'status':'Done','duplicate':True}
    row.check_permission('write')
    return b.complete_task(meta['conversation'],task,outcome,complaint)
