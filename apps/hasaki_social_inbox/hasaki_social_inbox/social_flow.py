"""Scoped COD/Banking policy over native CRM02 documents; no schema changes."""
from contextlib import contextmanager
from decimal import Decimal
import frappe
from frappe.utils import cint,now_datetime
from hasaki_social_inbox import crm02 as b,services as s,commerce as c,social_roles as roles


def enabled():return cint(frappe.conf.get('hasaki_messenger_sales_flow',0))==1

def require_sales():
    if not enabled() or roles.persona() not in ('sales','manager','admin'):
        frappe.throw('Chỉ Sale hoặc Quản lý xử lý hội thoại bán hàng.',frappe.PermissionError)

def record(order):return b.read_record('CheckoutOrder',order) if order and enabled() else None

def method(order):
    value=record(order)
    return value.get('payment_method') if value else None

def ready(order):
    value=record(order.name)
    if not value or order.status=='Cancelled':return False
    if value['payment_method']=='COD':return True
    rows=frappe.get_all('HSK Payment',filters={'order':order.name},fields=['status','amount','payment_method'])
    return bool(rows) and all(r.payment_method=='Bank Transfer' for r in rows) and sum((Decimal(str(r.amount)) for r in rows if r.status=='Paid'),Decimal(0))==Decimal(str(order.grand_total))

def assigned(order,user=None):
    user=user or frappe.session.user
    return bool(b.read_record('WarehouseRelease',order) and frappe.db.exists('ToDo',{'reference_type':'HSK Order','reference_name':order,'allocated_to':user,'status':['in',['Open','Closed']]}))

def warehouse_query(user=None):
    user=user or frappe.session.user
    if not enabled() or roles.persona(user)!='warehouse':return None
    u=frappe.db.escape(user)
    return ("EXISTS (SELECT 1 FROM `tabToDo` ft WHERE ft.reference_type='HSK Order' AND ft.reference_name=`tabHSK Order`.name AND ft.allocated_to="+u+" AND ft.status IN ('Open','Closed')) "
        "AND EXISTS (SELECT 1 FROM `tabComment` fc WHERE fc.reference_doctype='HSK Order' AND fc.reference_name=`tabHSK Order`.name AND fc.subject='HSK CRM02 WarehouseRelease') "
        "AND NOT EXISTS (SELECT 1 FROM `tabHSK Payment` fp WHERE fp.`order`=`tabHSK Order`.name AND fp.payment_method='Bank Transfer' AND fp.status='Pending')")


def customer_lead_permission(doc,user=None,action='read'):
    """Only synchronize collected identity through the Sales-owned open Deal.

    No general converted-Lead grant, DocShare, impersonation or client doc flag.
    The request-local context is set only around four cleaned customer fields.
    """
    user=user or frappe.session.user;ctx=frappe.flags.get('hsk_sales_customer_sync')
    if not enabled() or doc.doctype!='CRM Lead' or action!='write' or roles.persona(user)!='sales' or not isinstance(ctx,dict):return None
    if ctx.get('actor')!=user or ctx.get('lead')!=doc.name or not doc.converted:return None
    conv=frappe.get_doc(s.CONVERSATION,ctx['conversation'])
    if conv.lead!=doc.name or not conv.deal or conv.assigned_to!=user:return None
    deal=frappe.get_doc('CRM Deal',conv.deal)
    if deal.lead!=doc.name or deal.deal_owner!=user or not frappe.has_permission('CRM Deal','write',doc=deal):return None
    before=frappe.get_doc('CRM Lead',doc.name)
    allowed={'first_name','last_name','lead_name','email','mobile_no','modified','modified_by'}
    if any(doc.get(k)!=before.get(k) for k in doc.meta.get_valid_columns() if k not in allowed):return None
    return True


def order_permission(doc,user=None,action='read'):
    if not enabled() or doc.doctype not in ('HSK Order','HSK Payment'):return None
    user=user or frappe.session.user;role=roles.persona(user)
    row=doc if doc.doctype=='HSK Order' else frappe.get_doc('HSK Order',doc.order) if doc.get('order') else None
    if not row or not record(row.name):return None
    read=action in ('read','print','select','report')
    if role in ('manager','admin'):return None
    if role=='warehouse':
        if doc.doctype=='HSK Payment':return action=='write' and cod_collection_scope(doc,row,user)
        return action in ('read','write','print','select') and assigned(row.name,user) and ready(row)
    if role=='sales':
        own=owned_by_sales(row,user)
        if not own:return False
        if read:return True
        if doc.doctype=='HSK Payment':
            if frappe.flags.get('hsk_sales_payment_order')==row.name and method(row.name)=='COD':return action in ('write','create')
            return None if frappe.flags.get('hsk_payment_request_order')==row.name else False
        return action=='write' and frappe.flags.get('hsk_sales_payment_order')==row.name
    if role=='care':return read and bool(frappe.db.exists('CRM Task',{'reference_doctype':'HSK Order','reference_docname':row.name,'assigned_to':user}))
    return False

def validate_order(doc,method=None):
    value=record(doc.name)
    if not value:return
    before=doc.get_doc_before_save()
    if before and any(doc.get(k)!=before.get(k) for k in ('customer','lead','deal','grand_total','discount_total','shipping_total','currency','source_store','integration_key')):
        c.fail('Đơn đã chốt: không sửa khách hàng, định danh hoặc giá trị đã xác nhận.')
    if before and [(i.product,i.qty,i.unit_price,i.discount_amount,i.line_total) for i in doc.items]!=[(i.product,i.qty,i.unit_price,i.discount_amount,i.line_total) for i in before.items]:c.fail('Không sửa sản phẩm/giá trị của đơn đã chốt.')
    if doc.status in ('Processing','Shipping','Completed') and not ready(doc):c.fail('Banking chưa thanh toán đủ; chưa được xử lý giao nhận.')
    if before and doc.status!=before.status and not frappe.flags.get('crm02_finalizing') and roles.persona()!='warehouse':frappe.throw('Chỉ Kho được cập nhật tiến trình giao nhận.',frappe.PermissionError)
    if roles.persona()=='warehouse' and not assigned(doc.name):frappe.throw('Đơn chưa bàn giao cho bạn.',frappe.PermissionError)


def validate_payment(doc,method=None):
    value=record(doc.order)
    if not value:return
    if doc.payment_method!=value['payment_method']:c.fail('Không đổi phương thức thanh toán sau khi chốt đơn.')
    if doc.status=='Paid' and value['payment_method']=='Bank Transfer' and frappe.flags.get('hsk_verified_payment_event')!=doc.order:
        before=doc.get_doc_before_save()
        if doc.is_new() or not before or any(doc.get(k)!=before.get(k) for k in ('status','amount','transaction_id','paid_at')):
            frappe.throw('Banking chỉ xác nhận qua sự kiện thanh toán đã xác thực.',frappe.PermissionError)


def release(order):
    """Atomic native assignment/task, same locked Order transaction as settlement."""
    row=frappe.get_doc('HSK Order',order,for_update=True);value=record(order)
    if not value or not ready(row):return {'released':False}
    old=b.read_record('WarehouseRelease',order,True)
    if old:return dict(old,duplicate=True)
    candidates=frappe.get_all('User',filters={'enabled':1,'crm_availability':'Available'},pluck='name')
    candidates=[u for u in candidates if roles.persona(u)=='warehouse']
    if not candidates:return {'released':False,'waiting_staff':True}
    user=min(candidates,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u))
    row.check_permission('read')
    if roles.persona() not in ('admin','manager') and not (roles.persona()=='sales' and owned_by_sales(row,frappe.session.user)):frappe.throw('Ch? Sale ph? tr?ch ???c b?n giao ??n.',frappe.PermissionError)
    task=frappe.get_doc({'doctype':'CRM Task','title':'Xử lý giao nhận '+order,'status':'Todo','priority':'Medium','assigned_to':None,
        'reference_doctype':'HSK Order','reference_docname':order,'description':'Đơn COD hoặc Banking đã đủ điều kiện bàn giao.'}).insert()
    result={'order':order,'conversation':value['conversation'],'assigned_to':user,'task':task.name,'released':True,'released_by':frappe.session.user,'at':str(now_datetime())}
    b.write_record('WarehouseRelease',order,'HSK Order',order,result)
    # The native ToDo grants the assignee existing scoped read permission once
    # this release record exists. _add therefore needs no document sharing.
    from frappe.desk.form.assign_to import _add
    _add({'assign_to':[user],'doctype':'CRM Task','name':str(task.name),'description':task.title,'notify':False})
    _add({'assign_to':[user],'doctype':'HSK Order','name':order,'description':'Xử lý đơn '+order,'notify':False})
    return result


def payment_changed(doc,method=None):
    if not record(doc.order):return
    row=frappe.get_doc('HSK Order',doc.order)
    if row.payment_status=='Paid' and ready(row):
        release(row.name)
        from hasaki_social_inbox.commerce_notifications import queue
        queue(row.name,'paid')


def order_changed(doc,method=None):
    if not record(doc.name):return
    before=doc.get_doc_before_save()
    if before and before.status==doc.status:return
    sync_deal_stage(doc)
    if doc.status in ('Shipping','Completed'):
        from hasaki_social_inbox.commerce_notifications import queue
        queue(doc.name,'shipping' if doc.status=='Shipping' else 'completed')


@contextmanager
def fulfillment_context(row):
    if roles.persona() not in ('warehouse','manager','admin'):frappe.throw('Không có quyền giao nhận.',frappe.PermissionError)
    if not ready(row) or (roles.persona()=='warehouse' and not assigned(row.name)):frappe.throw('Đơn chưa đủ điều kiện giao nhận.',frappe.PermissionError)
    old=frappe.flags.get('hsk_fulfillment_order');old_flow=frappe.flags.get('hsk_flow_fulfillment_order')
    frappe.flags.hsk_fulfillment_order=row.name;frappe.flags.hsk_flow_fulfillment_order=row.name
    try:yield
    finally:frappe.flags.hsk_fulfillment_order=old;frappe.flags.hsk_flow_fulfillment_order=old_flow


@frappe.whitelist(methods=['POST'])
def fulfill(order,action,request_id,note='',confirmed_result=0,address='',method='',shipping_version='',status='',cod_collected=0,collected_amount=None):
    if not enabled():frappe.throw('Luồng chưa bật.',frappe.PermissionError)
    if action in ('delivery','failed') and roles.persona()!='warehouse':frappe.throw('Chỉ Kho được xác nhận kết quả giao nhận.',frappe.PermissionError)
    with s.inbound_transaction('Facebook'):
        row=frappe.get_doc('HSK Order',order,for_update=True)
        with fulfillment_context(row):
            row.check_permission('write');value=record(order);doc=frappe.get_doc(s.CONVERSATION,value['conversation'])
            key=order+':'+s.identity(request_id);old=b.read_record('FlowFulfillment',key)
            fingerprint=s.key(action,str(note),str(confirmed_result),str(cod_collected),str(collected_amount),str(address),str(method),str(shipping_version),str(status))
            if old:
                if old.get('action')!=action or old.get('fingerprint') not in (None,fingerprint):c.fail('Request ID đã dùng với nội dung khác.')
                return dict(old,duplicate=True)
            if row.status=='Completed' and action=='delivery' and b.complete_conditions(row):return {'order':order,'action':action,'status':'Completed','duplicate':True}
            collected=None;collection_state=None
            if action in ('confirm','ship'):
                expected,target=('Pending','Processing') if action=='confirm' else ('Processing','Shipping')
                if row.status!=expected:c.fail('Trạng thái đã thay đổi; tải lại đơn.')
                row.status=target;row.save()
            elif action in ('delivery','failed'):
                if action=='delivery' and globals()['method'](order)=='COD':
                    from hasaki_social_inbox import payments as pay
                    _,_,left=pay.totals(row);amount=c.amount(collected_amount or 0)
                    if amount>left:c.fail('Số tiền thu hộ vượt số tiền còn phải thu.')
                    confirmed=str(cod_collected) in ('1','true','True')
                    if confirmed and amount!=left:c.fail('Xác nhận thu đủ phải khớp toàn bộ số tiền COD còn lại.')
                    if not confirmed and amount==left and left>0:c.fail('Cần xác nhận đã thu đủ số tiền COD.')
                    if confirmed and left>0:collected=collect_cod(row,request_id,amount)
                    collection_state='Full' if confirmed or left==0 else 'Partial' if amount>0 else 'Uncollected'
                b.record_delivery(doc.name,order,'Delivered' if action=='delivery' else 'Failed',request_id,note,confirmed_result)
                if collection_state in ('Partial','Uncollected'):
                    state=b.case(row.lead,True) if row.lead else None
                    if state:state['delivery_exception']=order;b.save_case(state)
            elif action=='shipping':
                from hasaki_social_inbox.fulfilment import save
                save(doc.name,order,address,method,note,shipping_version)
            else:c.fail('Thao tác giao nhận không hợp lệ.')
            released=b.read_record('WarehouseRelease',order)
            if released and action in ('confirm','ship','delivery'):
                task=frappe.get_doc('CRM Task',released['task']);task.status='Done' if action=='delivery' and frappe.db.get_value('HSK Order',order,'status')=='Completed' else 'In Progress';task.save()
            result={'order':order,'action':action,'status':frappe.db.get_value('HSK Order',order,'status'),'by':frappe.session.user,'note':note,'collection_status':collection_state,'collected_amount':str(collected_amount or 0),'collection':collected,'fingerprint':fingerprint}
            b.write_record('FlowFulfillment',key,'HSK Order',order,result);return result


def protect_response(response,request):
    if not enabled() or roles.persona()!='warehouse':return
    from urllib.parse import unquote
    path=unquote(request.path);dt=frappe.form_dict.get('doctype')
    private={'HSK Payment','HSK Order','HSK Order Item','HSK Social Conversation','HSK Message Log'}
    if dt in private or any(path.startswith(prefix+name) for prefix in ('/api/resource/','/api/v2/document/','/api/v2/doctype/') for name in private):
        import json
        response.status_code=403;response.content_type='application/json';response.set_data(json.dumps({'exc_type':'PermissionError','message':'Kho thao tác qua giao diện Đơn hàng được bàn giao.'}));response.headers['Cache-Control']='no-store'


def order_query(user=None):
    condition=warehouse_query(user)
    if condition is not None:return condition
    try:
        from hasaki_social_inbox import business_policy as p
        return p.order_query(user) if p.permissions_enabled() else ''
    except ImportError:return ''


def payment_query(user=None):
    if enabled() and roles.persona(user)=='warehouse':return '1=0'
    try:
        from hasaki_social_inbox import business_policy as p
        return p.payment_query(user) if p.permissions_enabled() else ''
    except ImportError:return ''


def delivery_projection(row):
    from hasaki_social_inbox.fulfilment import snapshot
    shipping=snapshot(row.name)
    return {**{k:row.get(k) for k in ('name','order_date','status','payment_status','grand_total','shipping_total','currency','source_store')},
        'modified':str(row.modified),'fulfillment_only':True,'flow_managed':True,'can_fulfill':ready(row),'can_deliver':roles.persona()=='warehouse' and assigned(row.name),
        'shipping_address':shipping.get('shipping_address'),'shipping_method':shipping.get('shipping_method'),'shipping_note':shipping.get('shipping_note'),
        'customer_info':{'display_name':shipping.get('recipient_name') or 'Người nhận','phone':shipping.get('recipient_phone') or ''},
        'items':[{k:i.get(k) for k in ('sku','qty','unit_price','discount_amount','line_total')}|{'product_name':frappe.db.get_value('CRM Product',i.product,'product_name')} for i in row.items],
        'status_history':[{k:h.get(k) for k in ('status','changed_at','changed_by')} for h in row.status_history],
        'delivery_result':b.delivery(row.name),'collect_on_delivery':method(row.name)=='COD','payment_method':method(row.name),'outstanding_total':str(max(Decimal(0),Decimal(str(row.grand_total))-b.paid_total(row))),'source_label':'Messenger','is_test':c.test_order(row)}


def ensure_templates():
    if not enabled():return
    for event in ('created','paid','shipping','completed'):
        name='Hasaki Social '+event+' VN'
        if not frappe.db.exists('Email Template',name):
            frappe.get_doc({'doctype':'Email Template','name':name,'subject':'Hasaki — {{ order_name }}','response':'<p>{{ message|e }}</p>'}).insert(ignore_permissions=True)


def task_permission(doc,user=None,action='read'):
    user=user or frappe.session.user
    if not enabled() or roles.persona(user)!='sales' or action not in ('read','select','print'):return None
    if doc.get('reference_doctype')!='HSK Order':return None
    value=record(doc.reference_docname);released=b.read_record('WarehouseRelease',doc.reference_docname)
    if value and released and value.get('created_by')==user and str(released.get('task'))==str(doc.name) and doc.owner==user:return True
    return None


def validate_task(doc,method=None):
    if not enabled() or doc.get('reference_doctype')!='HSK Order' or not record(doc.reference_docname):return
    if roles.persona(doc.assigned_to)=='warehouse' and not ready(frappe.get_doc('HSK Order',doc.reference_docname)):
        frappe.throw('Banking chưa thanh toán đủ; không tạo công việc giao nhận.',frappe.PermissionError)


def task_permission_chain(doc,user=None,permission_type=None,ptype=None):
    action=permission_type or ptype or 'read';user=user or frappe.session.user
    if enabled() and roles.persona(user)=='warehouse':
        # Native CRMTask.after_insert checks creator read while automatically
        # assigning aftercare. This request-local allowance exposes no CRM data
        # and grants no share or persistent Warehouse access to the Sales task.
        active=frappe.flags.get('hsk_flow_fulfillment_order')
        if action in ('read','select') and active and doc.owner==user and doc.reference_doctype=='HSK Order' and doc.reference_docname==active and assigned(active,user):
            order=frappe.get_doc('HSK Order',active);value=record(active);state=b.case(order.lead) if order.lead else None
            if value and state and b.complete_conditions(order) and doc.assigned_to==state.get('care_owner') and doc.title=='CRM02 Aftercare '+value['conversation'] and doc.description=='HSK CRM02 '+value['conversation']:return True
        if doc.get('reference_doctype')!='HSK Order' or doc.get('assigned_to')!=user:return False
        released=b.read_record('WarehouseRelease',doc.reference_docname)
        return action in ('read','write','select') and bool(released and str(released.get('task'))==str(doc.name) and ready(frappe.get_doc('HSK Order',doc.reference_docname)))
    result=task_permission(doc,user,action)
    if result is not None:return result
    try:
        from hasaki_social_inbox import business_policy as p
        return p.document_permission(doc,user,action) if p.permissions_enabled() else None
    except ImportError:return None


def task_query(user=None):
    user=user or frappe.session.user
    if enabled() and roles.persona(user)=='warehouse':
        return "`tabCRM Task`.assigned_to="+frappe.db.escape(user)+" AND `tabCRM Task`.reference_doctype='HSK Order' AND EXISTS (SELECT 1 FROM `tabComment` fc WHERE fc.reference_doctype='HSK Order' AND fc.reference_name=`tabCRM Task`.reference_docname AND fc.subject='HSK CRM02 WarehouseRelease')"
    try:
        from hasaki_social_inbox import business_policy as p
        return p.task_query(user) if p.permissions_enabled() else ''
    except ImportError:return ''


def validate_todo(doc,method=None):
    if not enabled() or roles.persona(doc.allocated_to)!='warehouse' or doc.status!='Open':return
    order=doc.reference_name if doc.reference_type=='HSK Order' else None
    if doc.reference_type=='CRM Task':
        task=frappe.db.get_value('CRM Task',doc.reference_name,['reference_doctype','reference_docname'],as_dict=True)
        if task and task.reference_doctype=='HSK Order':order=task.reference_docname
    if order and record(order) and not ready(frappe.get_doc('HSK Order',order)):
        frappe.throw('Không phân công Kho khi Banking chưa thanh toán đủ.',frappe.PermissionError)


def seed_demo():
    """Idempotent two new leads, no contacts, orders, fake phones or Meta calls."""
    if frappe.local.site=='crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):
        frappe.throw('Chỉ site DEMO độc lập do installer quản lý.',frappe.PermissionError)
    if not enabled():return {'skipped':True}
    from hasaki_social_inbox import profiles
    result=[]
    for scenario,label in [('cod','Khách thực hành COD'),('banking','Khách thực hành Banking')]:
        peer='hasaki-sales-flow-'+scenario+'-v1'
        name=frappe.db.get_value(s.CONVERSATION,{'platform':'Demo','provider_account_id':'demo-facebook','external_user_id':peer},'name')
        if not name:
            value=s.ingest('Facebook','demo-facebook',peer,peer,'hasaki-sales-flow-'+scenario+'-v1','Tôi muốn được tư vấn sản phẩm.',demo=True);name=value['conversation']
            profiles.save(name,{'facebook_name':label,'first_name':label,'last_name':'','avatar':''})
        result.append({'scenario':scenario,'conversation':name})
    return {'scenarios':result,'meta_calls':0}



def owned_by_sales(row,user=None):
    user=user or frappe.session.user
    owner=frappe.db.get_value('CRM Deal',row.deal,'deal_owner') if row.get('deal') else frappe.db.get_value('CRM Lead',row.lead,'lead_owner') if row.get('lead') else row.owner
    return owner==user or bool(frappe.db.exists('ToDo',{'reference_type':'HSK Order','reference_name':row.name,'allocated_to':user,'status':['in',['Open','Closed']]}))


def cod_collection_scope(payment,row,user=None):
    user=user or frappe.session.user;ctx=frappe.flags.get('hsk_cod_delivery_collection')
    return bool(isinstance(ctx,dict) and ctx.get('actor')==user and roles.persona(user)=='warehouse' and ctx.get('order')==row.name and ctx.get('payment')==payment.name and method(row.name)=='COD' and assigned(row.name,user) and payment.order==row.name and payment.payment_method=='COD' and payment.status=='Paid' and Decimal(str(payment.amount))==Decimal(ctx['amount']))


def collect_cod(row,request_id,amount):
    from hasaki_social_inbox import payments as pay
    if roles.persona()!='warehouse' or not assigned(row.name) or method(row.name)!='COD':frappe.throw('Chỉ Kho được phân công ghi nhận thu hộ COD.',frappe.PermissionError)
    previous=b.read_record('FlowFulfillment',row.name+':cod-collection')
    if previous:return previous
    _,paid,left=pay.totals(row);received=c.amount(amount)
    if received!=left or left<=0:c.fail('Chỉ ghi nhận thu hộ khi đã thu đủ số tiền COD còn lại.')
    pending=frappe.get_all('HSK Payment',filters={'order':row.name,'status':'Pending','payment_method':'COD'},pluck='name')
    if len(pending)!=1:c.fail('Cần đúng một Payment COD đang chờ để ghi nhận thu hộ.')
    payment=frappe.get_doc('HSK Payment',pending[0],for_update=True)
    if Decimal(str(payment.amount))!=left:c.fail('Số dư Payment đã thay đổi; tải lại đơn.')
    old=frappe.flags.get('hsk_cod_delivery_collection');frappe.flags.hsk_cod_delivery_collection={'actor':frappe.session.user,'order':row.name,'payment':payment.name,'amount':str(left)}
    try:
        payment.status='Paid';payment.transaction_id=('TEST-' if c.test_order(row) else '')+'COD-'+s.key(row.name,request_id)[:32];payment.paid_at=now_datetime();payment.save()
    finally:frappe.flags.hsk_cod_delivery_collection=old
    value={'order':row.name,'payment':payment.name,'amount':str(left),'confirmed_by':frappe.session.user,'at':str(now_datetime()),'request_id':request_id,'action':'cod_collection'}
    b.write_record('FlowFulfillment',row.name+':cod-collection','HSK Order',row.name,value);return value


def sync_deal_stage(row):
    if not record(row.name) or not row.deal or row.status not in ('Processing','Shipping') or not ready(row):return
    deal=frappe.get_doc('CRM Deal',row.deal,for_update=True)
    if deal.status in ('Won','Lost','Cho giao hang') or not frappe.db.exists('CRM Deal Status','Cho giao hang'):return
    old=frappe.flags.get('hsk_deal_delivery_stage');finalizing=frappe.flags.get('crm02_finalizing')
    try:
        frappe.flags.hsk_deal_delivery_stage={'order':row.name,'deal':deal.name,'actor':frappe.session.user}
        frappe.flags.crm02_finalizing=True;deal.status='Cho giao hang';deal.save()
    finally:frappe.flags.hsk_deal_delivery_stage=old;frappe.flags.crm02_finalizing=finalizing


def delivery_stage_permission(doc,user=None,action='read'):
    scope=frappe.flags.get('hsk_deal_delivery_stage');user=user or frappe.session.user
    if not scope or doc.doctype!='CRM Deal' or doc.name!=scope.get('deal') or user!=scope.get('actor') or user!=frappe.session.user:return None
    row=frappe.get_doc('HSK Order',scope['order'])
    if row.deal!=doc.name or row.status not in ('Processing','Shipping') or not ready(row) or not record(row.name):return False
    if roles.persona(user) not in ('admin','manager') and not (roles.persona(user)=='warehouse' and assigned(row.name,user)):return False
    if action in ('read','select'):return True
    if action!='write' or doc.status!='Cho giao hang':return False
    before=doc.get_doc_before_save() or frappe.get_doc('CRM Deal',doc.name)
    ignored={'modified','modified_by','status','_liked_by','_comments','_assign','_user_tags'}
    return all(doc.get(field.fieldname)==before.get(field.fieldname) for field in doc.meta.fields if field.fieldname not in ignored and field.fieldtype not in ('Table','Table MultiSelect','Section Break','Column Break','Tab Break','HTML','Button','Fold','Heading'))
