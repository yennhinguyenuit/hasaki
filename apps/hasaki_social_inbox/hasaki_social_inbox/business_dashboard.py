"""Protect native CRM aggregate RPCs without modifying CRM core."""
import frappe
from hasaki_social_inbox import business_policy as policy
from crm.api import dashboard as native


def _guard():
    if policy.permissions_enabled() and not policy.technical():
        # Native aggregates have no DEMO/TEST cohort and can mix synthetic sales
        # with business revenue. Business users use scoped Home/Tracking APIs.
        frappe.throw('Dùng Trang chủ hoặc Theo dõi hiệu quả với phạm vi dữ liệu đã chọn.',frappe.PermissionError)

@frappe.whitelist()
def get_dashboard(*args,**kwargs):
    _guard()
    return frappe.call(native.get_dashboard,*args,**kwargs)

@frappe.whitelist()
def get_chart(*args,**kwargs):
    _guard()
    return frappe.call(native.get_chart,*args,**kwargs)

@frappe.whitelist()
def get_total_leads(*args,**kwargs):
    _guard()
    return frappe.call(native.get_total_leads,*args,**kwargs)

@frappe.whitelist()
def get_ongoing_deals(*args,**kwargs):
    _guard()
    return frappe.call(native.get_ongoing_deals,*args,**kwargs)

@frappe.whitelist()
def get_average_ongoing_deal_value(*args,**kwargs):
    _guard()
    return frappe.call(native.get_average_ongoing_deal_value,*args,**kwargs)

@frappe.whitelist()
def get_won_deals(*args,**kwargs):
    _guard()
    return frappe.call(native.get_won_deals,*args,**kwargs)

@frappe.whitelist()
def get_average_won_deal_value(*args,**kwargs):
    _guard()
    return frappe.call(native.get_average_won_deal_value,*args,**kwargs)

@frappe.whitelist()
def get_average_deal_value(*args,**kwargs):
    _guard()
    return frappe.call(native.get_average_deal_value,*args,**kwargs)

@frappe.whitelist()
def get_average_time_to_close_a_lead(*args,**kwargs):
    _guard()
    return frappe.call(native.get_average_time_to_close_a_lead,*args,**kwargs)

@frappe.whitelist()
def get_average_time_to_close_a_deal(*args,**kwargs):
    _guard()
    return frappe.call(native.get_average_time_to_close_a_deal,*args,**kwargs)

@frappe.whitelist()
def get_sales_trend(*args,**kwargs):
    _guard()
    return frappe.call(native.get_sales_trend,*args,**kwargs)

@frappe.whitelist()
def get_forecasted_revenue(*args,**kwargs):
    _guard()
    return frappe.call(native.get_forecasted_revenue,*args,**kwargs)

@frappe.whitelist()
def get_funnel_conversion(*args,**kwargs):
    _guard()
    return frappe.call(native.get_funnel_conversion,*args,**kwargs)

@frappe.whitelist()
def get_deals_by_stage_axis(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deals_by_stage_axis,*args,**kwargs)

@frappe.whitelist()
def get_deals_by_stage_donut(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deals_by_stage_donut,*args,**kwargs)

@frappe.whitelist()
def get_lost_deal_reasons(*args,**kwargs):
    _guard()
    return frappe.call(native.get_lost_deal_reasons,*args,**kwargs)

@frappe.whitelist()
def get_leads_by_source(*args,**kwargs):
    _guard()
    return frappe.call(native.get_leads_by_source,*args,**kwargs)

@frappe.whitelist()
def get_deals_by_source(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deals_by_source,*args,**kwargs)

@frappe.whitelist()
def get_deals_by_territory(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deals_by_territory,*args,**kwargs)

@frappe.whitelist()
def get_deals_by_salesperson(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deals_by_salesperson,*args,**kwargs)

@frappe.whitelist()
def get_base_currency_symbol(*args,**kwargs):
    _guard()
    return frappe.call(native.get_base_currency_symbol,*args,**kwargs)

@frappe.whitelist()
def get_deal_status_change_counts(*args,**kwargs):
    _guard()
    return frappe.call(native.get_deal_status_change_counts,*args,**kwargs)

@frappe.whitelist()
def reset_to_default(*args,**kwargs):
    _guard()
    return frappe.call(native.reset_to_default,*args,**kwargs)

def _home_scope(doctype,row):
    """Classify only a caller-readable native record; never by message content."""
    from hasaki_social_inbox import crm02,commerce
    if doctype=='HSK Order':
        if row.get('source_store')=='hasaki-demo-v1' or (row.get('integration_key') or '').startswith('social:demo:'):return 'demo'
        return 'test' if commerce.test_order(row) else 'business'
    if crm02.read_record('DemoIdentity',doctype+':'+row.name):return 'demo'
    # Legacy explicit fixture metadata/name marker; never a customer's keywords.
    lead=row if doctype=='CRM Lead' else frappe.db.get_value('CRM Lead',row.get('lead'),'first_name') if row.get('lead') else ''
    first=lead.get('first_name') if isinstance(lead,dict) else lead
    return 'test' if str(first or '').upper().startswith(('TEST - DEMO','TEST – DEMO')) else 'business'


@frappe.whitelist(methods=['GET'])
def workspace(scope='business'):
    from decimal import Decimal
    from frappe.utils import today,add_days,get_datetime
    from hasaki_social_inbox.permissions import require_staff
    from hasaki_social_inbox import crm02,workspace as ws
    require_staff()
    if policy.permissions_enabled() and not policy.persona():frappe.throw('Chưa được cấp vai trò nghiệp vụ.',frappe.PermissionError)
    if scope not in ('business','demo','test'):frappe.throw('Phạm vi dữ liệu không hợp lệ.')
    role=policy.persona();metrics=[]
    def rows(dt,fields,filters=None):
        values=frappe.get_list(dt,fields=fields,filters=filters or {},page_length=10001)
        if len(values)>10000:frappe.throw('Phạm vi quá lớn; cần lọc trước khi tổng hợp.')
        return values
    def add(key,label,value,money=False):metrics.append({'key':key,'label':label,'value':None if value is None else str(value),'money':money})
    def cohort(dt,values):return [r for r in values if _home_scope(dt,r)==scope]
    tasks=rows('CRM Task',['name','title','due_date','status'],{'assigned_to':frappe.session.user,'status':['not in',['Done','Canceled']]})
    add('tasks','Công việc cá nhân đang mở',len(tasks))
    if role in ('marketing','care'):
        from hasaki_social_inbox.tracking import is_test_conversation
        conv=rows('HSK Social Conversation',['name','platform','assigned_to','status','lead','deal','customer'])
        conv=[d for d in conv if (d.platform=='Demo' if scope=='demo' else d.platform!='Demo' and is_test_conversation(d)==(scope=='test'))]
        if role=='marketing':
            queue=[d for d in conv if d.status in ('New','Pending') and not d.deal and policy.conversation_allowed(d,write=True)]
            add('queue','Hội thoại chờ tiếp nhận',len(queue))
            leads=cohort('CRM Lead',rows('CRM Lead',['name','first_name','converted']))
            add('intake','Lead cần tiếp nhận',sum(not d.converted for d in leads));add('recorded','Lead trong phạm vi phụ trách',len(leads))
        else:
            own=[d for d in conv if d.assigned_to==frappe.session.user]
            add('customers','Khách hàng được phân công',len({d.customer or d.name for d in own}))
            last={}
            for message in ws.messages_for([d.name for d in own]):
                if message.delivery_status not in ('Received','Sent','Delivered','Read'):continue
                rank=(get_datetime(message.sent_at),str(message.get('creation') or ''),message.name)
                if message.conversation not in last or rank>last[message.conversation][0]:last[message.conversation]=(rank,message.direction)
            add('reply','Hội thoại cần phản hồi',sum(v[1]=='Inbound' for v in last.values()))
            metadata=[crm02.task_metadata(t.name) for t in tasks]
            add('followup','Lịch theo dõi',sum(bool(m and m.get('purpose')=='followup') for m in metadata));add('aftercare','Công việc chăm sóc sau mua',sum(bool(m and m.get('purpose')=='aftercare') for m in metadata))
    orders=[]
    if role in ('sales','warehouse','manager','admin'):
        orders=cohort('HSK Order',rows('HSK Order',['name','status','payment_status','grand_total','integration_key','source_store','customer','lead','deal','order_date']))
        add('orders','Đơn hàng trong phạm vi',len(orders))
        if role=='warehouse':
            for state,label in [('Pending','Đơn chờ xử lý'),('Processing','Đơn đang chuẩn bị'),('Shipping','Đơn đang giao')]:add(state,label,sum(o.status==state for o in orders))
            deliveries=[crm02.delivery(o.name) or {} for o in orders]
            add('delivered','Đã giao thành công',sum(d.get('status')=='Delivered' for d in deliveries));add('failed','Giao hàng thất bại',sum(d.get('status')=='Failed' for d in deliveries))
        if role in ('sales','manager','admin'):
            deals=cohort('CRM Deal',rows('CRM Deal',['name','status','lead']))
            add('deals','Cơ hội bán hàng',len(deals));add('quotes','Cơ hội đang báo giá',sum(d.status=='Proposal/Quotation' for d in deals));add('negotiation','Khách đang thương lượng',sum(d.status=='Negotiation' for d in deals))
    if role in ('manager','admin'):
        start=get_datetime(add_days(today(),-29));end=get_datetime(add_days(today(),1))
        leads=cohort('CRM Lead',rows('CRM Lead',['name','first_name','creation']))
        add('leads','Lead mới (30 ngày)',sum(start<=get_datetime(d.creation)<end for d in leads))
        valid=[o for o in orders if o.status!='Cancelled'];names=[o.name for o in valid]
        payments=rows('HSK Payment',['order','status','amount','paid_at'],{'order':['in',names]}) if names else []
        paid={}
        for item in payments:
            if item.status=='Paid':paid[item.order]=paid.get(item.order,Decimal(0))+Decimal(str(item.amount))
        selected=[o for o in valid if start<=get_datetime(o.order_date)<end]
        cash=sum((Decimal(str(p.amount)) for p in payments if p.status=='Paid' and p.paid_at and start<=get_datetime(p.paid_at)<end),Decimal(0))
        revenue=sum((Decimal(str(o.grand_total)) for o in selected if o.status=='Completed' and o.payment_status=='Paid'),Decimal(0))
        refunded={p.order for p in payments if p.status in ('Refunded','PartiallyRefunded')}
        outstanding=None if refunded else sum((max(Decimal(0),Decimal(str(o.grand_total))-paid.get(o.name,Decimal(0))) for o in selected),Decimal(0))
        add('cash_received','Tiền đã thu (30 ngày)',cash,True);add('revenue','Doanh thu đủ điều kiện (30 ngày)',revenue,True);add('outstanding','Còn phải thu (đơn 30 ngày)',outstanding,True)
    return {'capabilities':policy.capabilities(),'tasks':sorted(tasks,key=lambda t:str(t.due_date or ''))[:30],'metrics':metrics,'scope':scope,'currency':frappe.db.get_single_value('FCRM Settings','currency') or 'VND'}


@frappe.whitelist()
def get_exchange_rate(from_currency,to_currency,date=None):
    # Same-currency conversion is an identity, including when fully offline.
    if from_currency and from_currency==to_currency:return 1
    from crm.api.exchange_rate import get_exchange_rate as original
    return original(from_currency,to_currency,date)



@frappe.whitelist()
def search(text, start=0, limit=20, doctype=''):
    """Native index includes full content: filter each document before returning."""
    from frappe.utils.global_search import search as native_search
    rows=native_search(text,start,limit,doctype)
    if not policy.permissions_enabled() or policy.technical():return rows
    result=[]
    for row in rows:
        if policy.persona()=='warehouse' and row.doctype in ('HSK Order','HSK Order Item','HSK Order Status History','HSK Payment'):continue
        try:
            if frappe.has_permission(row.doctype,'read',row.name):result.append(row)
        except frappe.DoesNotExistError:
            continue # A stale native index must not break scoped search.
    return result


@frappe.whitelist(methods=['GET'])
def directory(kind,search=''):
    from hasaki_social_inbox.permissions import require_staff
    require_staff()
    if kind=='products':
        policy.require('products');dt='CRM Product';fields=['name','product_name','product_code','standard_rate','image'];filters={'disabled':0}
        if search:filters['product_name']=['like','%'+str(search)[:100]+'%']
        rows=frappe.get_list(dt,filters=filters,fields=fields,page_length=200,order_by='product_name asc')
    elif kind=='skin-profiles':
        policy.require('skin');dt='HSK Skin Profile';fields=['name','lead','conversation','consent','consent_at','skin_type','skin_condition','needs','budget','notes','allergies','updated_at']
        rows=frappe.get_list(dt,filters={'consent':1},fields=fields,page_length=200,order_by='modified desc')
        rows=[r for r in rows if frappe.has_permission(dt,'read',r.name)]
        for row in rows:
            lead=frappe.get_doc('CRM Lead',row.lead)
            row['customer_name']=lead.lead_name if frappe.has_permission('CRM Lead','read',lead) else 'Khách hàng được phân công'
            row.pop('lead',None)
            if row.conversation and not policy.conversation_allowed(frappe.get_doc('HSK Social Conversation',row.conversation)):row['conversation']=None
    else:frappe.throw('Danh mục không hợp lệ.')
    return {'kind':kind,'rows':rows,'read_only':True}


@frappe.whitelist(methods=['GET'])
def native_record_policy(doctype,name):
    if doctype not in ('CRM Lead','CRM Deal','Contact','CRM Task'):frappe.throw('Hồ sơ không hợp lệ.')
    doc=frappe.get_doc(doctype,name);doc.check_permission('read')
    from hasaki_social_inbox import crm02
    return {'can_write':frappe.has_permission(doctype,'write',doc),'social_case':bool(crm02.case(name)) if doctype=='CRM Lead' else False}
