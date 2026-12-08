"""One server-owned CRM02 capability and document-scope policy.

Activated explicitly after isolated acceptance. No identity/username grants,
no replacement authentication, and no change to shared transaction enums.
"""
import frappe
from hasaki_social_inbox import social_roles
from frappe.utils import cint

MARKETING = 'HSK CRM02 Marketing'
WAREHOUSE = 'HSK CRM02 Warehouse'
RETIRED_CASHIER = 'HSK CRM02 Cashier'


def enabled():
    return cint(frappe.conf.get('hasaki_crm02_refactor_enabled', 0)) == 1


def permissions_enabled():
    return enabled() or social_roles.enabled()


def technical(user=None):
    user = user or frappe.session.user
    return user == 'Administrator' or 'System Manager' in frappe.get_roles(user)


def persona(user=None):
    user = user or frappe.session.user
    if user == 'Guest':
        return None
    roles = set(frappe.get_roles(user))
    if technical(user): return 'admin'
    if 'Sales Manager' in roles: return 'manager'
    if RETIRED_CASHIER in roles: return None
    if WAREHOUSE in roles: return 'warehouse'
    if MARKETING in roles: return 'marketing'
    if 'CSKH Hasaki' in roles: return 'care'
    if 'Sales User' in roles: return 'sales'
    return None


CAPABILITIES = {
    'marketing': {'inbox', 'intake', 'lead', 'tasks'},
    'care': {'inbox', 'consult', 'lead', 'contact', 'skin', 'qualify', 'handoff_sales', 'followup', 'aftercare', 'tasks', 'products', 'order_read'},
    'sales': {'inbox', 'consult', 'contact', 'deal', 'products', 'quote', 'close_sale', 'payment_request', 'handoff_warehouse', 'order_read', 'tasks'},
    'warehouse': {'order_read', 'fulfill', 'tasks'},
    'manager': {'inbox', 'intake', 'consult', 'lead', 'contact', 'skin', 'qualify', 'handoff_sales', 'followup', 'aftercare', 'deal', 'products', 'quote', 'close_sale', 'payment_request', 'handoff_warehouse', 'order_read', 'fulfill', 'reconcile', 'tracking', 'reports', 'assign', 'tasks'},
}
ALL = set().union(*CAPABILITIES.values()) | {'configure', 'simulate'}


def role_actions(role):
    from hasaki_social_inbox import social_roles
    actions = set(CAPABILITIES.get(role, set()))
    if social_roles.enabled():
        if role == 'marketing': return {'tracking'}
        if role == 'sales': actions.update({'intake','lead','skin','qualify','followup','aftercare','handoff_sales','reconcile'})
        if role == 'care': return {'aftercare','tasks','order_read'}
    if role != 'warehouse': actions.discard('fulfill')
    return actions


def can(action, user=None):
    role = persona(user)
    return role == 'admin' or action in role_actions(role)


def require(action, user=None):
    if not can(action, user):
        frappe.throw('Bạn không có quyền thực hiện thao tác này.', frappe.PermissionError)


NAV = [
    ('home', 'Trang chủ', '/crm/workspace', 'box'),
    ('inbox', 'Messenger', '/crm/messenger', 'message'),
    ('lead', 'Khách hàng tiềm năng', '/crm/leads/view/list', 'link'),
    ('contact', 'Liên hệ', '/crm/contacts/view/list', 'user'),
    ('deal', 'Cơ hội bán hàng', '/crm/deals/view/list', 'bag'),
    ('skin', 'Hồ sơ da', '/crm/skin-profiles', 'box'),
    ('products', 'Sản phẩm', '/crm/products', 'bag'),
    ('quote', 'Báo giá', '/crm/messenger?panel=quotes', 'file'),
    ('order_read', 'Đơn hàng', '/crm/orders', 'cart'),
    ('fulfill', 'Giao hàng', '/crm/orders?view=delivery', 'truck'),
    ('reconcile', 'Thanh toán', '/crm/orders?view=payments', 'credit'),
    ('tasks', 'Công việc', '/crm/tasks/view/list', 'check'),
    ('tracking', 'Theo dõi hiệu quả', '/crm/social-tracking', 'chart'),
    ('reports', 'Báo cáo', '/crm/social-tracking?view=reports', 'file'),
]


def capabilities(user=None):
    role = persona(user)
    actions = ALL if role == 'admin' else role_actions(role)
    hidden = set()
    return {'enabled': enabled(), 'permissions_enabled': permissions_enabled(), 'role': role, 'user': user or frappe.session.user,
        'user_label': frappe.get_cached_value('User', user or frappe.session.user, 'full_name'),
        'actions': {a: a in actions for a in sorted(ALL)},
        'navigation': [{'key': k, 'label': label, 'url': url, 'icon': icon}
            for k, label, url, icon in NAV if k == 'home' or (k in actions and k not in hidden)]}


def own_assignment(dt, name, user, write=False):
    if not name: return False
    return bool(frappe.db.exists('ToDo', {'reference_type': dt, 'reference_name': name,
        'allocated_to': user, 'status': ['in', ['Open'] if write else ['Open', 'Closed']]}))


def conversation_condition(user=None, alias='`tabHSK Social Conversation`'):
    user = user or frappe.session.user
    role = persona(user)
    if role in ('admin', 'manager'): return ''
    if role not in ('marketing', 'care', 'sales'): return '1=0'
    u = frappe.db.escape(user)
    own = f'{alias}.assigned_to={u}'
    from hasaki_social_inbox import social_roles
    if social_roles.enabled():
        condition = social_roles.conversation_condition(user, alias)
        if condition is not None: return condition
    if role == 'marketing':
        queue = f"({alias}.assigned_to IS NULL OR {alias}.assigned_to='' OR {alias}.assigned_to='Administrator' OR EXISTS (SELECT 1 FROM `tabHas Role` br WHERE br.parent={alias}.assigned_to AND br.parenttype='User' AND br.role='System Manager')) AND {alias}.status IN ('New','Pending') AND ({alias}.deal IS NULL OR {alias}.deal='')"
        history = f"EXISTS (SELECT 1 FROM `tabComment` bi WHERE bi.reference_doctype='HSK Social Conversation' AND bi.reference_name={alias}.name AND bi.subject='HSK CRM02 Intake' AND bi.owner={u})"
        return f'({own} OR ({queue}) OR {history})'
    historical = (f"EXISTS (SELECT 1 FROM `tabCRM Lead` bl WHERE bl.name={alias}.lead AND bl.lead_owner={u})" if role=='care' else f"EXISTS (SELECT 1 FROM `tabCRM Deal` bd WHERE bd.name={alias}.deal AND bd.deal_owner={u})")
    return f'({own} OR {historical})'


def conversation_allowed(doc, user=None, write=False):
    user = user or frappe.session.user
    role = persona(user)
    if role in ('admin', 'manager'): return True
    from hasaki_social_inbox import social_roles
    if social_roles.enabled():
        result = social_roles.document_permission(doc, user, 'write' if write else 'read')
        if result is not None: return result
    # An order action can use its conversation internally, never expose its
    # message history or permit a direct Messenger request by Warehouse.
    order = frappe.flags.get('hsk_fulfillment_order')
    if role == 'warehouse' and order:
        key = frappe.db.get_value('HSK Order', order, 'integration_key') or ''
        return key.startswith('social:') and (':' + doc.name + ':') in key and own_assignment('HSK Order', order, user, write)
    if role not in ('marketing', 'care', 'sales'): return False
    if doc.assigned_to == user: return True
    if role != 'marketing':
        if write: return False
        dt,field,name=('CRM Lead','lead_owner',doc.lead) if role=='care' else ('CRM Deal','deal_owner',doc.deal)
        return bool(name and frappe.db.get_value(dt,name,field)==user)
    unassigned = (not doc.assigned_to or technical(doc.assigned_to)) and doc.status in ('New', 'Pending') and not doc.deal
    if unassigned: return True
    if write: return False
    return bool(frappe.db.exists('Comment', {'reference_doctype': 'HSK Social Conversation',
        'reference_name': doc.name, 'subject': 'HSK CRM02 Intake', 'owner': user}))


def _related_conversations(dt, name):
    field = {'CRM Lead': 'lead', 'CRM Deal': 'deal', 'Contact': 'customer'}.get(dt)
    return frappe.get_all('HSK Social Conversation', filters={field: name}, fields=['name','assigned_to','lead','deal','customer']) if field and name else []


def document_permission(doc, user=None, ptype=None, permission_type=None):
    if not permissions_enabled(): return None
    from hasaki_social_inbox import social_flow
    for resolver in (social_flow.delivery_stage_permission,social_flow.order_permission,social_flow.customer_lead_permission):
        scoped=resolver(doc,user,permission_type or ptype or 'read')
        if scoped is not None:return scoped
    # Existing authenticated/signed A4.8 endpoints retain native permissions.
    # The real HTTP path is server-owned; REST saves cannot opt into this scope.
    user=user or frappe.session.user
    request=getattr(frappe.local,'request',None)
    path=getattr(request,'path','')
    if user==frappe.session.user and getattr(request,'method','')=='POST' and (
        (path=='/api/method/hasaki_integration.wordpress.receive_lead' and doc.doctype=='CRM Lead' and doc.get('source')=='Web Form') or
        (path=='/api/method/hasaki_integration.woocommerce.receive_order' and doc.doctype in ('HSK Order','HSK Payment'))):
        return None
    user = user or frappe.session.user
    role = persona(user)
    action = permission_type or ptype or 'read'
    if role == 'admin': return None
    if role is None: return False
    if role == 'manager': return None
    dt, name = doc.doctype, doc.get('name')
    read = action in ('read', 'print', 'report', 'select')
    if action in ('delete', 'share', 'export', 'import'): return False
    if dt == 'CRM Product': return read and role in ('care', 'sales')
    if dt == 'CRM Task':
        from hasaki_social_inbox.social_flow import task_permission
        scoped=task_permission(doc,user,action)
        if scoped is not None:return scoped
        return doc.assigned_to == user if name else action == 'create' and role in ('care', 'sales', 'marketing')
    if dt in ('CRM Lead', 'CRM Deal', 'Contact'):
        if role == 'warehouse': return False
        if action == 'create':
            return (dt == 'CRM Lead' and (role == 'marketing' or role == 'sales' and social_roles.enabled())) or (dt == 'CRM Deal' and (role == 'care' or role == 'sales' and social_roles.enabled())) or (dt == 'Contact' and role in ('care','sales'))
        related = _related_conversations(dt, name)
        current = any(r.assigned_to == user for r in related)
        if dt=='CRM Lead' and not related:
            current=doc.get('lead_owner')==user or own_assignment(dt,name,user,True)
        if dt == 'CRM Lead':
            if role == 'marketing':
                from hasaki_social_inbox.crm02 import case
                state = case(name) if name else None
                intake = bool(state and state.get('phase') in ('Queued','Awaiting Acknowledgement') and not doc.get('converted') and not doc.get('lead_owner'))
                own = doc.get('lead_owner') == user or own_assignment(dt,name,user,not read)
                history = any(frappe.db.exists('Comment',{'reference_doctype':'HSK Social Conversation','reference_name':r.name,'subject':'HSK CRM02 Intake','owner':user}) for r in related)
                return bool((own or intake) if read else current and own and not doc.get('converted'))
            native_owner=doc.get('lead_owner')==user or own_assignment(dt,name,user,not read)
            if not read:return (role=='care' or role=='sales' and social_roles.enabled()) and current and native_owner and not frappe.db.get_value('CRM Lead',name,'converted')
            return native_owner or (role=='sales' and any(r.deal and frappe.db.get_value('CRM Deal',r.deal,'deal_owner')==user and frappe.db.get_value('CRM Deal',r.deal,'lead')==name for r in related))
        if dt == 'CRM Deal':
            if role == 'marketing': return False
            owned=doc.get('deal_owner')==user or own_assignment(dt,name,user,not read)
            if not read:return role=='sales' and owned and (current or not related) and frappe.db.get_value('CRM Deal',name,'status') not in ('Won','Lost')
            return owned or (role=='care' and bool(doc.get('lead') and frappe.db.get_value('CRM Lead',doc.lead,'lead_owner')==user))
        # A pointer in a conversation is not proof of customer ownership.
        # Native Contact creator / CRM Contacts -> Deal -> Lead are authoritative.
        if role not in ('care','sales'):return False
        valid_contact=doc.owner==user or native_contact_scope(name,user)
        if not read:return valid_contact and (current or not related)
        return valid_contact
    if dt in ('HSK Order','HSK Payment'):
        order = doc if dt == 'HSK Order' else frappe.get_doc('HSK Order', doc.order) if doc.get('order') else None
        if dt == 'HSK Payment' and action == 'create':
            pending = frappe.flags.get('hsk_pending_payment_order')
            return role == 'sales' and bool(pending) and (not order or order.name == pending) and doc.get('status') in (None,'','Pending')
        if dt=='HSK Order' and action=='create': return role=='sales' and bool(frappe.flags.get('hsk_confirm_sale'))
        if not order: return False
        if not read:
            request_scope=role=='sales' and frappe.flags.get('hsk_payment_request_order')==order.name and order.status in ('Pending','Processing','Shipping') and bool(order.get('deal') and frappe.db.get_value('CRM Deal',order.deal,'deal_owner')==user)
            if dt == 'HSK Payment':
                if not request_scope or action!='write':return False
                old=frappe.db.get_value('HSK Payment',name,['status','amount','order','transaction_id','paid_at','payment_integration_key'],as_dict=True) if name else None
                return bool(old and old.status=='Pending' and doc.status=='Pending' and all(doc.get(k)==old.get(k) for k in old) and doc.payment_method in ('COD','Bank Transfer'))
            if request_scope and action=='write':return True
            if role == 'warehouse': return (order.integration_key or '').startswith(('social:messenger:','social:demo:')) and own_assignment('HSK Order',order.name,user,True)
            return role == 'sales' and order.owner == user and order.status in ('Pending','Processing')
        if role == 'warehouse': return dt == 'HSK Order' and own_assignment('HSK Order',order.name,user)
        if role not in ('care','sales'): return False
        if order.owner == user or own_assignment('HSK Order',order.name,user): return True
        return bool(order.get('deal') and frappe.db.get_value('CRM Deal',order.deal,'deal_owner') == user) or bool(order.get('lead') and frappe.db.get_value('CRM Lead',order.lead,'lead_owner') == user)
    return None


def document_query(doctype, user=None):
    if not permissions_enabled(): return ''
    user = user or frappe.session.user
    role = persona(user)
    if role in ('admin','manager'): return ''
    t='`tab'+doctype+'`';u=frappe.db.escape(user)
    if role is None: return '1=0'
    if doctype=='CRM Product': return '' if role in ('care','sales') else '1=0'
    if doctype=='CRM Task': return f'{t}.assigned_to={u}'
    if doctype in ('CRM Lead','CRM Deal'):
        if role=='warehouse' or (doctype=='CRM Deal' and role=='marketing'): return '1=0'
        owner='lead_owner' if doctype=='CRM Lead' else 'deal_owner'
        return f"({t}.{owner}={u} OR EXISTS (SELECT 1 FROM `tabToDo` bt WHERE bt.reference_type='{doctype}' AND bt.reference_name={t}.name AND bt.allocated_to={u} AND bt.status IN ('Open','Closed')))"
    if doctype=='Contact':
        if role not in ('care','sales'): return '1=0'
        return f"({t}.owner={u} OR EXISTS (SELECT 1 FROM `tabCRM Contacts` nc JOIN `tabCRM Deal` nd ON nd.name=nc.parent LEFT JOIN `tabCRM Lead` nl ON nl.name=nd.lead WHERE nc.parenttype='CRM Deal' AND nc.contact={t}.name AND (nd.deal_owner={u} OR nl.lead_owner={u})))"
    if doctype in ('HSK Order','HSK Payment'):
        if role=='marketing' or (doctype=='HSK Payment' and role=='warehouse'): return '1=0'
        order=t if doctype=='HSK Order' else 'bo'
        condition=f"({order}.owner={u} OR EXISTS (SELECT 1 FROM `tabToDo` bt WHERE bt.reference_type='HSK Order' AND bt.reference_name={order}.name AND bt.allocated_to={u} AND bt.status IN ('Open','Closed')))"
        if role!='warehouse':
            condition=condition[:-1]+f" OR EXISTS (SELECT 1 FROM `tabCRM Lead` bl WHERE bl.name={order}.lead AND bl.lead_owner={u}) OR EXISTS (SELECT 1 FROM `tabCRM Deal` bd WHERE bd.name={order}.deal AND bd.deal_owner={u}))"
        return condition if doctype=='HSK Order' else f'EXISTS (SELECT 1 FROM `tabHSK Order` bo WHERE bo.name={t}.order AND {condition})'
    return ''


def lead_query(user=None): return document_query('CRM Lead',user)
def deal_query(user=None): return document_query('CRM Deal',user)
def contact_query(user=None): return document_query('Contact',user)
def order_query(user=None): return document_query('HSK Order',user)
def payment_query(user=None): return document_query('HSK Payment',user)
def task_query(user=None): return document_query('CRM Task',user)
def product_query(user=None): return document_query('CRM Product',user)


def redact_links(value):
    if not permissions_enabled(): return value
    for field, dt in [('customer','Contact'),('lead','CRM Lead'),('deal','CRM Deal')]:
        name=value.get(field)
        if name and not frappe.has_permission(dt,'read',name): value[field]=None
    return value


def validate_share(doc,method=None):
    """A native DocShare must not resurrect a prohibited business capability."""
    if not permissions_enabled() or not any(doc.get(k) for k in ('read','write','share','submit')): return
    if doc.share_doctype not in ('CRM Lead','CRM Deal','Contact','CRM Product','HSK Order','HSK Payment','HSK Skin Profile','CRM Task','HSK Social Conversation','HSK Message Log'): return
    if doc.everyone: frappe.throw('Không chia sẻ công khai hồ sơ nghiệp vụ CRM02.',frappe.PermissionError)
    role=persona(doc.user)
    if role in (None,'admin','manager'): return
    target=frappe.get_doc(doc.share_doctype,doc.share_name)
    if target.doctype in ('HSK Social Conversation','HSK Message Log'):
        conversation=target if target.doctype=='HSK Social Conversation' else frappe.get_doc('HSK Social Conversation',target.conversation)
        permitted=message_allowed(target,doc.user) if target.doctype=='HSK Message Log' else conversation_allowed(conversation,doc.user,False)
    elif target.doctype=='HSK Skin Profile':
        permitted=can('skin',doc.user)
    else:
        permitted=document_permission(target,doc.user,'read') is not False
    if not permitted:
        pending=frappe.flags.get('hsk_pending_native_owners',{}).get((target.doctype,target.name))
        permitted=bool(pending and pending.get('owner')==doc.user)
    if not permitted:frappe.throw('Chia sẻ này vượt phạm vi quyền của bộ phận nhận.',frappe.PermissionError)

    # Native CRM creates write shares for an owner before after_insert links the
    # case. Business mutations must always use the current controller scope;
    # a persistent DocShare must never preserve write rights after handover.
    doc.write=0
    doc.share=0
    doc.submit=0


def message_condition(user=None):
    user=user or frappe.session.user
    if persona(user)!='marketing':return ''
    u=frappe.db.escape(user);m='`tabHSK Message Log`'
    intake=f"bi.reference_doctype='HSK Social Conversation' AND bi.reference_name={m}.conversation AND bi.subject='HSK CRM02 Intake' AND bi.owner={u}"
    return f"(NOT EXISTS (SELECT 1 FROM `tabComment` bi WHERE {intake}) OR EXISTS (SELECT 1 FROM `tabHSK Social Conversation` bc WHERE bc.name={m}.conversation AND bc.assigned_to={u}) OR EXISTS (SELECT 1 FROM `tabComment` bi WHERE {intake} AND ({m}.sent_at<=bi.creation OR ({m}.direction='Outbound' AND {m}.sender={u} AND {m}.external_message_id LIKE 'crm02-ack-%'))))"


def message_allowed(message,user=None):
    user=user or frappe.session.user
    conversation=frappe.get_doc('HSK Social Conversation',message.conversation)
    if not conversation_allowed(conversation,user):return False
    if persona(user)!='marketing' or conversation.assigned_to==user:return True
    accepted=frappe.db.get_value('Comment',{'reference_doctype':'HSK Social Conversation','reference_name':conversation.name,'subject':'HSK CRM02 Intake','owner':user},'creation')
    if not accepted:return True
    return frappe.utils.get_datetime(message.sent_at)<=frappe.utils.get_datetime(accepted) or (message.direction=='Outbound' and message.sender==user and str(message.external_message_id).startswith('crm02-ack-'))


def revoke_stale_shares(doctype,name):
    if not permissions_enabled() or not name:return
    target=frappe.get_doc(doctype,name)
    for share in frappe.get_all('DocShare',filters={'share_doctype':doctype,'share_name':name},fields=['name','user','read','write','share','submit']):
        if persona(share.user) in (None,'admin','manager'):continue
        valid=(message_allowed(target,share.user) if doctype=='HSK Message Log' else conversation_allowed(target,share.user) if doctype=='HSK Social Conversation' else document_permission(target,share.user,'read') is not False)
        values={'write':0,'share':0,'submit':0}
        if not valid:values['read']=0
        if any(share.get(k)!=v for k,v in values.items()):frappe.db.set_value('DocShare',share.name,values,update_modified=False)


def before_validate_owner(doc,method=None):
    """Native CRM shares with a new owner during validate, before the DB save.

    Register the server Document only after native create/write authorization.
    Client JSON flags cannot manufacture this request-local registry.
    """
    if not permissions_enabled() or doc.doctype not in ('CRM Lead','CRM Deal') or not doc.name:return
    pending=frappe.flags.setdefault('hsk_pending_native_owners',{})
    key=(doc.doctype,doc.name);pending.pop(key,None)
    field='lead_owner' if doc.doctype=='CRM Lead' else 'deal_owner'
    owner=doc.get(field)
    if not owner or not doc.has_value_changed(field):return
    permitted_roles={'marketing','care','sales','manager','admin'} if doc.doctype=='CRM Lead' else {'care','sales','manager','admin'}
    if persona(owner) not in permitted_roles:return
    if can('assign') or (doc.is_new() and owner==frappe.session.user):
        pending[key]={'owner':owner,'actor':frappe.session.user}


def clear_pending_owner(doc,method=None):
    if permissions_enabled():frappe.flags.get('hsk_pending_native_owners',{}).pop((doc.doctype,doc.name),None)


def native_contact_scope(contact,user):
    if not contact:return False
    return bool(frappe.db.sql("SELECT 1 FROM `tabCRM Contacts` cc JOIN `tabCRM Deal` d ON d.name=cc.parent LEFT JOIN `tabCRM Lead` l ON l.name=d.lead WHERE cc.parenttype='CRM Deal' AND cc.contact=%s AND (d.deal_owner=%s OR l.lead_owner=%s) LIMIT 1",(contact,user,user)))


def protect_response(response,request):
    """Warehouse reads a purpose projection, not unrestricted native Order JSON.

    Base Sales User is required by CRM's shell. Native generic APIs would expose
    customer/Lead/Deal links, cost and financial comments at that role's level 0.
    Keep shared schema/controllers unchanged and refuse these HTTP surfaces.
    Internal ORM checks and the scoped workspace/fulfill APIs remain available.
    """
    if not permissions_enabled() or persona()!='warehouse':return
    from urllib.parse import unquote,quote
    import json
    path=unquote(request.path)
    if path=='/app/hsk-order' or path.startswith('/app/hsk-order/'):
        name=path.removeprefix('/app/hsk-order').strip('/')
        response.status_code=302;response.headers['Location']='/crm/orders'+('/'+quote(name,safe='') if name else '')
        response.set_data('');return
    protected={'HSK Order','HSK Order Item','HSK Order Status History','HSK Payment','CRM Lead','CRM Deal','Contact','CRM Product','HSK Skin Profile','HSK Social Conversation','HSK Message Log','CRM Organization','CRM Call Log','FCRM Note'}
    doctype=frappe.form_dict.get('doctype')
    raw=doctype in protected
    if any(path.startswith(prefix+dt) for prefix in ('/api/resource/','/api/v2/document/','/api/v2/doctype/') for dt in protected):raw=True
    if not raw:return
    response.status_code=403;response.content_type='application/json'
    response.set_data(json.dumps({'exc_type':'PermissionError','message':'Kho chỉ xem dữ liệu giao nhận qua màn hình Đơn hàng được phân công.'},ensure_ascii=False))
    response.headers['Cache-Control']='no-store'


def before_request():
    """Reject generic payload APIs BEFORE mutations, not just response masking.

    The projection/fulfillment APIs perform their own capability + row checks.
    Generic ORM/Desk/resource routes cannot opt into that purpose via JSON.
    """
    if not permissions_enabled() or technical() or frappe.session.user == 'Guest':return
    from urllib.parse import unquote
    import json
    request=getattr(frappe.local,'request',None)
    if not request:return
    path=unquote(request.path);cmd=frappe.form_dict.get('cmd') or path.removeprefix('/api/method/')
    if path.startswith('/api/method/hasaki_integration.'):return # signed/authenticated A4.8 owns authorization
    if cmd.startswith(('frappe.desk.query_report.','frappe.desk.reportview.export_query','frappe.core.doctype.data_export.')):
        require('reports')
    if persona()!='warehouse':return
    if cmd.startswith('crm.api.dashboard.'):
        frappe.throw('Kho không có quyền xem báo cáo doanh thu.',frappe.PermissionError)
    protected={'HSK Order','HSK Order Item','HSK Order Status History','HSK Payment','CRM Lead','CRM Deal','Contact','CRM Product','HSK Skin Profile','HSK Social Conversation','HSK Message Log','CRM Organization','CRM Call Log','FCRM Note'}
    if path.startswith('/api/method/hasaki_social_inbox.'):
        # Only purpose-checked warehouse endpoints may handle protected records.
        return
    requested={frappe.form_dict.get(k) for k in ('doctype','dt','parenttype') if isinstance(frappe.form_dict.get(k),str)}
    for field in ('doc','docs','data'):
        value=frappe.form_dict.get(field)
        if isinstance(value,str):
            try:value=json.loads(value)
            except (ValueError,TypeError):continue
        rows=value if isinstance(value,list) else [value]
        for row in rows:
            if isinstance(row,dict) and isinstance(row.get('doctype'),str):requested.add(row['doctype'])
    raw=bool(requested & protected) or any(path.startswith(prefix+dt) for prefix in ('/api/resource/','/api/v2/document/','/api/v2/doctype/') for dt in protected)
    if raw:frappe.throw('Kho chỉ xử lý dữ liệu giao nhận qua màn hình Đơn hàng được phân công.',frappe.PermissionError)


def protect_desk_response(response,request):
    """Business staff stay in the bounded CRM shell, including direct Desk URLs."""
    if not permissions_enabled() or technical() or frappe.session.user=='Guest':return
    from urllib.parse import unquote
    path=unquote(request.path)
    if path!='/app' and not path.startswith('/app/'):return
    slug=path.removeprefix('/app/').split('/')[0]
    routes={'crm-product':('products','/crm/products'),'hsk-skin-profile':('skin','/crm/skin-profiles'),'hsk-order':('order_read','/crm/orders'),'crm-lead':('lead','/crm/leads/view/list'),'crm-deal':('deal','/crm/deals/view/list'),'contact':('contact','/crm/contacts/view/list'),'crm-task':('tasks','/crm/tasks/view/list')}
    capability,url=routes.get(slug,('', '/crm/workspace'))
    response.status_code=302;response.headers['Location']=url if capability and can(capability) else '/crm/workspace'
    if slug=='hsk-order' and can('order_read') and path.startswith('/app/hsk-order/'):response.headers['Location']='/crm/orders/'+path.split('/app/hsk-order/',1)[1]
    response.headers['Cache-Control']='no-store';response.set_data('')


def organization_query(user=None):
    return '' if not permissions_enabled() or technical(user) else '1=0'


def organization_permission(doc,user=None,ptype=None,permission_type=None):
    return None if not permissions_enabled() or technical(user) else False


def activity_permission(doc,user=None,ptype=None,permission_type=None):
    if not permissions_enabled():return None
    user=user or frappe.session.user
    if technical(user):return None
    if persona(user) in (None,'warehouse'):return False
    parent,name=doc.get('reference_doctype'),doc.get('reference_docname')
    if parent not in ('CRM Lead','CRM Deal') or not name:return False
    action=permission_type or ptype or 'read'
    if action in ('delete','share','export','import'):return False
    return frappe.has_permission(parent,'read' if action in ('read','print','select','report') else 'write',name,user=user)


def activity_query(doctype,user=None):
    if not permissions_enabled():return ''
    user=user or frappe.session.user;role=persona(user)
    if technical(user) or role=='manager':return ''
    if role in (None,'warehouse'):return '1=0'
    table='`tab'+doctype+'`';parts=[]
    for parent in ('CRM Lead','CRM Deal'):
        condition=document_query(parent,user) or '1=1'
        parts.append(f"({table}.reference_doctype='{parent}' AND {table}.reference_docname IN (SELECT name FROM `tab{parent}` WHERE {condition}))")
    return '('+' OR '.join(parts)+')'


def call_log_query(user=None):return activity_query('CRM Call Log',user)
def note_query(user=None):return activity_query('FCRM Note',user)
