"""Permission-scoped Messenger metrics; message/echo/retry dedup is source-owned.

Dates use the site's timezone and an exclusive next-day upper bound. Revenue is
Completed + Paid orders only; cash receipts are reported separately by paid_at.
No inferred employee attribution, Page Insights, invented product consultations,
or assignment history is used.
"""
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
import json
import frappe
from frappe.core.doctype.comment.comment import get_document_comments
from frappe.utils import getdate, get_datetime, now_datetime
from hasaki_social_inbox import services as s, commerce as c, workflow as w, workspace as ws
from hasaki_social_inbox.permissions import manager
from hasaki_social_inbox.data_scope import snapshot as data_scope


FORMULAS = {
 'conversations':'Hội thoại có tin nhắn hoặc được tạo trong kỳ, trong phạm vi được phép đọc.',
 'interactions':'Tin nhắn duy nhất không Failed/Pending + reaction/postback đã Applied; không cộng echo hoặc retry lần nữa.',
 'received':'HSK Message Log Inbound theo sent_at trong kỳ.',
 'sent':'Outbound Sent/Delivered/Read theo sent_at; gồm Page echo đã hợp nhất, loại Pending/Failed.',
 'response_rate':'Số lượt yêu cầu có phản hồi / tổng lượt yêu cầu bắt đầu trong kỳ. Một lượt gồm các inbound liên tiếp trước phản hồi tiếp theo, không lấy sent/received.',
 'response_seconds':'Trung bình thời gian từ inbound đầu lượt tới outbound hợp lệ tiếp theo trong cùng kỳ; lượt chưa phản hồi không đưa vào trung bình.',
 'leads':'CRM Lead liên kết rõ với hội thoại, creation trong kỳ; đếm distinct và kiểm tra quyền Lead.',
 'orders':'HSK Order thuộc khóa social của hội thoại + đúng Contact, order_date trong kỳ; loại Cancelled.',
 'revenue':'Tổng grand_total các đơn thuộc kỳ có status Completed và payment_status Paid. Loại Cancelled/Pending/Refunded; là chỉ số trạng thái hiện tại, chưa phải sổ kế toán khóa kỳ.',
 'cash_received':'HSK Payment Paid theo paid_at trong kỳ của đơn thuộc hội thoại, loại đơn Cancelled; không tính Payment Pending. Refund chưa có ledger hoàn tất: không suy ra net cash.',
 'agent':'Phân công là snapshot hiện tại. Thời gian trả lời chỉ quy cho sender là User CRM có bằng chứng; không quy toàn bộ lịch sử cho assignee hiện tại. Tỷ lệ theo agent chưa đủ lịch sử phân công nên để trống.',
 'products':'Báo giá từ snapshot Comment đã xác minh chữ ký; đặt hàng từ HSK Order Item. Lượt tư vấn là HSK Message Log Outbound có Product Card rõ ràng, Sent/Delivered/Read trong kỳ; không suy diễn từ văn bản.',
 'new_conversations':'Hội thoại có creation trong kỳ. Khác với tổng hội thoại hoạt động trong kỳ.',
 'new_inbound_conversations':'Hội thoại có inbound đầu tiên trong lịch sử CRM ghi nhận nằm trong kỳ; không đồng nghĩa khách mới của toàn Facebook Page.',
 'unlinked_conversations':'Hội thoại hoạt động chưa gắn Contact, Lead hoặc Deal, vẫn nằm trong tổng hội thoại và tin nhắn.',
 'customer_stages':'Trạng thái hiện tại, mỗi hội thoại hoạt động đúng một nhóm: đã mua (đơn social Paid không hủy), Deal đọc được, Lead đọc được, đang tư vấn (đã trả lời/có Contact/status khác New), còn lại mới/chưa tư vấn.',
 'conversion_rates':'Cohort hội thoại tạo trong kỳ. Tỷ lệ có đơn/đã thanh toán đếm distinct hội thoại qua mọi luồng, kể cả không có Lead hoặc Deal. Mẫu số rỗng trả null. Thanh toán theo paid_at trước cuối kỳ; liên kết là snapshot hiện tại.',
 'unread_conversations':'Hội thoại hoạt động trong kỳ còn tin chưa đọc bởi User đang xem; dấu đọc lưu trong Redis.',
 'deals':'CRM Deal liên kết rõ với hội thoại, creation trong kỳ và có quyền đọc.',
 'order_value':'Tổng grand_total của đơn đặt trong kỳ, loại Cancelled; chưa phải doanh thu hay tiền đã thu.',
 'outstanding':'Số dư hiện tại của đơn đặt trong kỳ: grand_total trừ tổng Payment Paid, loại Cancelled; không tính khi có trạng thái hoàn tiền chưa đủ ledger.',
 'paid_orders':'Số đơn đặt trong kỳ có payment_status Paid hiện tại; không đồng nghĩa Completed.',
 'unpaid_orders':'Số đơn đặt trong kỳ có payment_status Pending hiện tại, gồm cả thu một phần.',
 'funnel':'Cohort gồm hội thoại được tạo trong kỳ. Các bước nối tiếp dùng đúng hội thoại gốc, Lead/Deal/Order tạo trước cuối kỳ; thanh toán theo Paid.paid_at trước cuối kỳ. Bao gồm liên kết hiện tại và PreviousJourney có chữ ký; mỗi bước đếm hội thoại duy nhất, không nhân đôi khi mua lại. Đơn đi thẳng từ Contact không đưa vào funnel Lead→Deal.',
}



def is_test_conversation(doc):
    """Explicit TEST identity, independent of permission to open its CRM record.

    Meta App roles and message text are never used as TEST labels. Unlinked
    real webhook senders remain in business scope; Demo is a separate platform.
    """
    # Practice is signed checkout metadata, never inferred from a customer's
    # Facebook name. Live transport and TEST business cohort are independent.
    from hasaki_social_inbox import crm02
    for row in frappe.get_all('HSK Order',filters={'integration_key':['like',c.order_prefix(doc)+'%']},fields=['name']):
        checkout=crm02.read_record('CheckoutOrder',row.name)
        if checkout and checkout.get('conversation')==doc.name and checkout.get('is_test'):return True
    if doc.customer and c.test_customer(doc.customer):
        return True
    first = frappe.db.get_value('CRM Lead', doc.lead, 'first_name') if doc.lead else ''
    return str(first or '').upper().startswith(('TEST - DEMO', 'TEST – DEMO'))


def customer_lifecycle(conversations, messages, orders, leads, deals, active):
    """Exclusive current stages for active Page+PSID threads, without CRM joins."""
    lead_names = {d.name for d in leads}; deal_names = {d.name for d in deals}
    answered = {m.conversation for m in messages if m.direction == 'Outbound' and m.delivery_status in ('Sent','Delivered','Read')}
    purchased = {o.conversation for o in orders if o.status != 'Cancelled' and o.payment_status == 'Paid'}
    counts = dict.fromkeys(('new','consulting','lead','deal','purchased'), 0); stages = {}; unlinked = 0
    for doc in conversations:
        if doc.name not in active:
            continue
        stage = ('purchased' if doc.name in purchased else 'deal' if doc.deal in deal_names
                 else 'lead' if doc.lead in lead_names else 'consulting'
                 if doc.name in answered or doc.customer or doc.status != 'New' else 'new')
        stages[doc.name] = stage; counts[stage] += 1
        unlinked += not any((doc.customer, doc.lead, doc.deal))
    return {'counts': counts, 'stages': stages, 'unlinked': unlinked}


def conversion_rates(cohort, orders, payments, refund_orders, end):
    """New-thread cohort; direct Contact orders are not lost at Lead/Deal steps."""
    eligible = [o for o in orders if o.conversation in cohort and o.status != 'Cancelled' and get_datetime(o.order_date) < end]
    ordered = {o.conversation for o in eligible}; paid = defaultdict(Decimal)
    for row in payments:
        if row.status == 'Paid' and row.paid_at and get_datetime(row.paid_at) < end:
            paid[row.order] += amount(row.amount)
    paid_threads = {o.conversation for o in eligible if o.name not in refund_orders and paid[o.name] >= amount(o.grand_total)}
    denominator = len(cohort)
    return {'cohort': denominator, 'ordered_conversations': len(ordered), 'paid_conversations': len(paid_threads),
            'to_order': round(len(ordered)/denominator*100,1) if denominator else None,
            'to_paid': round(len(paid_threads)/denominator*100,1) if denominator else None}


def bounds(start_date,end_date):
    try:
        start=getdate(start_date);end=getdate(end_date)
    except Exception:c.fail('Invalid date range')
    if end<start or (end-start).days>365:c.fail('Date range must be 1 to 366 days')
    return get_datetime(start),get_datetime(end+timedelta(days=1))


def within(value,start,end):
    return bool(value and start<=get_datetime(value)<end)


def response_episodes(messages,start,end):
    """One first inbound per unanswered burst, completed only by a real reply."""
    grouped=defaultdict(list)
    for msg in messages:grouped[msg.conversation].append(msg)
    result=[]
    for conv,rows in grouped.items():
        pending=None
        for row in sorted(rows,key=lambda m:(get_datetime(m.sent_at),str(m.get('creation') or ''),m.name)):
            if get_datetime(row.sent_at)>=end:break
            if row.direction=='Inbound' and pending is None:pending=row
            elif row.direction=='Outbound' and row.delivery_status in ('Sent','Delivered','Read') and pending:
                if within(pending.sent_at,start,end):
                    result.append({'conversation':conv,'seconds':max(0,(get_datetime(row.sent_at)-get_datetime(pending.sent_at)).total_seconds()),'sender':row.get('sender')})
                pending=None
        if pending and within(pending.sent_at,start,end):result.append({'conversation':conv,'seconds':None,'sender':None})
    return result


def order_scope(conversations):
    result=[]
    for doc in conversations:
        if not doc.customer:continue
        rows=frappe.get_list('HSK Order',filters={'customer':doc.customer,'integration_key':['like',c.order_prefix(doc)+'%']},
            fields=['name','order_date','status','payment_status','grand_total','customer','lead','deal','source_store'],page_length=10001)
        if len(rows)>10000:c.fail('Too many orders in the selected scope')
        for row in rows:row['conversation']=doc.name
        result.extend(rows)
    return result


def amount(value):return Decimal(str(value or 0))


def period_summary(conversations,messages,orders,leads,start,end):
    in_period=[m for m in messages if within(m.sent_at,start,end)]
    received=[m for m in in_period if m.direction=='Inbound']
    sent=[m for m in in_period if m.direction=='Outbound' and m.delivery_status in ('Sent','Delivered','Read')]
    active={m.conversation for m in in_period}|{d.name for d in conversations if within(d.creation,start,end)}
    episodes=response_episodes(messages,start,end);answered=[e for e in episodes if e['seconds'] is not None]
    selected=[o for o in orders if within(o.order_date,start,end) and o.status!='Cancelled']
    return {'conversations':len(active),'received':len(received),'sent':len(sent),'interactions':len(received)+len(sent),
        'response_rate':round(len(answered)/len(episodes)*100,1) if episodes else None,
        'response_seconds':round(sum(e['seconds'] for e in answered)/len(answered)) if answered else None,
        'leads':sum(within(d.creation,start,end) for d in leads), 'orders':len(selected),
        'order_value':str(sum((amount(o.grand_total) for o in selected),Decimal(0))),
        'revenue':str(sum((amount(o.grand_total) for o in selected if o.status=='Completed' and o.payment_status=='Paid'),Decimal(0))),
        'request_episodes':len(episodes),'answered_episodes':len(answered)}


@frappe.whitelist(methods=['GET'])
def dashboard(start_date,end_date,scope='business',assigned_to='',status=''):
    from hasaki_social_inbox import social_roles
    social_roles.require_tracking()
    if social_roles.enabled() and social_roles.persona() == 'marketing':
        from hasaki_social_inbox.social_analytics import dashboard as aggregate_dashboard
        return aggregate_dashboard(start_date,end_date,scope,assigned_to,status)
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): policy.require('tracking')
    if scope not in ('business','test','demo'):c.fail('Invalid data scope')
    if status not in ('','New','Open','Pending','Resolved','Closed'):c.fail('Invalid conversation status')
    start,end=bounds(start_date,end_date);previous_start=start-(end-start)
    conversations=ws.visible_conversations('Demo' if scope=='demo' else 'Live')
    if assigned_to:
        if not manager() and assigned_to!=frappe.session.user:frappe.throw('Manager permission required',frappe.PermissionError)
        conversations=[d for d in conversations if d.assigned_to==assigned_to]
    conversations=[d for d in conversations if scope=='demo' or is_test_conversation(d)==(scope=='test')]
    if status:conversations=[d for d in conversations if d.status==status]
    names=[d.name for d in conversations];messages=ws.messages_for(names);orders=order_scope(conversations)
    if scope in ('business','test'):orders=[o for o in orders if c.test_order(o)==(scope=='test')]
    from hasaki_social_inbox.conversation_state import journey_references
    journey_links={d.name:journey_references(d) for d in conversations}
    lead_names={j['lead'] for links in journey_links.values() for j in links if j['lead']}
    leads=[d for n in lead_names if (d:=ws.readable('CRM Lead',n))]
    current=period_summary(conversations,messages,orders,leads,start,end)
    previous=period_summary(conversations,messages,orders,leads,previous_start,start)
    daily=[];day=start
    while day<end:
        day_end=day+timedelta(days=1)
        subset=[m for m in messages if within(m.sent_at,day,day_end)]
        daily.append({'date':str(day.date()),'received':sum(m.direction=='Inbound' for m in subset),
            'sent':sum(m.direction=='Outbound' and m.delivery_status in ('Sent','Delivered','Read') for m in subset),
            'conversations':sum(within(d.creation,day,day_end) for d in conversations)})
        day=day_end
    activity={m.conversation for m in messages if within(m.sent_at,start,end)}|{d.name for d in conversations if within(d.creation,start,end)}
    statuses=Counter(d.status for d in conversations if d.name in activity)
    types=Counter()
    for msg in messages:
        if not within(msg.sent_at,start,end) or msg.delivery_status in ('Failed','Pending'):continue
        try:attachments=json.loads(msg.attachments_json or '[]')
        except (TypeError,ValueError):attachments=[]
        if attachments:
            for item in attachments:types['image' if item.get('type')=='image' else 'product' if item.get('type')=='product' else 'text' if item.get('type')=='quote' and not item.get('private_file') else 'file']+=1
        else:types['text']+=1
    # Event ledger contains deduped technical events. Content is never returned.
    event_counts=Counter()
    if names:
        peers={(frappe.db.get_value(s.CONVERSATION,d.name,'provider_account_id'),frappe.db.get_value(s.CONVERSATION,d.name,'external_user_id')) for d in conversations}
        # occurred_ms uses epoch UTC; convert site-naive dates before comparing.
        from zoneinfo import ZoneInfo
        zone=ZoneInfo(frappe.utils.get_system_timezone())
        lower=int(start.replace(tzinfo=zone).timestamp()*1000);upper=int(end.replace(tzinfo=zone).timestamp()*1000)
        # occurred_ms is a Data field; explicit numeric bounds avoid Frappe's
        # date-only BETWEEN formatter and compare epoch milliseconds correctly.
        events=frappe.db.sql('SELECT event_type,provider_account_id,external_user_id FROM `tabHSK Messenger Event` WHERE processing_status=%s AND CAST(occurred_ms AS UNSIGNED)>=%s AND CAST(occurred_ms AS UNSIGNED)<%s LIMIT 100001',('Applied',lower,upper),as_dict=True)
        if len(events)>100000:c.fail('Too many events in the selected period')
        for event in events:
            if (event.provider_account_id,event.external_user_id) in peers and event.event_type in ('message_reactions','messaging_postbacks'):event_counts[{'message_reactions':'reaction','messaging_postbacks':'postback'}[event.event_type]]+=1
    types.update(event_counts);current['interactions']+=sum(event_counts.values())
    # Previous interaction deltas cannot include events without the same query;
    # omit that delta rather than compare different definitions.
    previous['interactions']=None
    cash=Decimal(0)
    valid_orders={o.name for o in orders if o.status!='Cancelled'}
    if valid_orders:
        payments=frappe.get_list('HSK Payment',filters={'order':['in',list(valid_orders)],'status':'Paid','paid_at':['between',[start,end-timedelta(microseconds=1)]]},fields=['amount'],page_length=100001)
        cash=sum((amount(p.amount) for p in payments),Decimal(0))
    current['cash_received']=str(cash)
    selected_orders=[o for o in orders if o.status!='Cancelled' and within(o.order_date,start,end)]
    all_payments=frappe.get_list('HSK Payment',filters={'order':['in',list(valid_orders)]},fields=['order','status','amount','paid_at','payment_method'],page_length=100001) if valid_orders else []
    if len(all_payments)>100000:c.fail('Too many payments')
    paid_by_order=defaultdict(Decimal)
    for payment in all_payments:
        if payment.status=='Paid':paid_by_order[payment.order]+=amount(payment.amount)
    refund_orders={p.order for p in all_payments if p.status in ('Refunded','PartiallyRefunded')}
    current['outstanding']=None if any(o.name in refund_orders for o in selected_orders) else str(sum((max(Decimal(0),amount(o.grand_total)-paid_by_order[o.name]) for o in selected_orders),Decimal(0)))
    current['paid_orders']=sum(o.payment_status=='Paid' for o in selected_orders)
    current['unpaid_orders']=sum(o.payment_status=='Pending' for o in selected_orders)
    payment_mix={method:{'orders':len({p.order for p in all_payments if p.payment_method==method and p.order in {o.name for o in selected_orders}}),'cash':str(sum((amount(p.amount) for p in all_payments if p.payment_method==method and p.status=='Paid' and within(p.paid_at,start,end)),Decimal(0)))} for method in ('COD','Bank Transfer')}

    episodes=response_episodes(messages,start,end);agents={}
    for doc in conversations:
        if doc.assigned_to:
            user=ws.readable('User',doc.assigned_to)
            agents.setdefault(doc.assigned_to,{'name':doc.assigned_to,'full_name':user.full_name if user else doc.assigned_to,'assigned':0,'resolved':0,'response_rate':None,'seconds':[],'leads':0,'orders':0,'order_value':'0'})
            if doc.name in activity:
                agents[doc.assigned_to]['assigned']+=1
                agents[doc.assigned_to]['resolved']+=doc.status in ('Resolved','Closed')
    for episode in episodes:
        sender=episode['sender']
        if episode['seconds'] is not None and sender and frappe.db.exists('User',sender):
            user=ws.readable('User',sender)
            agents.setdefault(sender,{'name':sender,'full_name':user.full_name if user else sender,'assigned':0,'resolved':0,'response_rate':None,'seconds':[],'leads':0,'orders':0,'order_value':'0'})['seconds'].append(episode['seconds'])
    for agent in agents.values():
        agent['response_seconds']=round(sum(agent['seconds'])/len(agent['seconds'])) if agent['seconds'] else None;agent.pop('seconds')
        agent['leads']=sum(d.owner==agent['name'] and within(d.creation,start,end) for d in leads)
        owned=[o for o in orders if within(o.order_date,start,end) and o.status!='Cancelled' and frappe.db.get_value('HSK Order',o.name,'owner')==agent['name']]
        agent['orders']=len(owned);agent['order_value']=str(sum((amount(o.grand_total) for o in owned),Decimal(0)))
    products={}
    for msg in messages:
        if msg.direction!='Outbound' or msg.delivery_status not in ('Sent','Delivered','Read') or not within(msg.sent_at,start,end):continue
        try:advice=json.loads(msg.attachments_json or '[]')
        except (ValueError,TypeError):continue
        for code in {a.get('product') for a in advice if a.get('type')=='product' and a.get('product')}:
            product=ws.readable('CRM Product',code)
            if product:products.setdefault(product.name,{'name':product.name,'product_name':product.product_name,'image':product.image,'consultations':0,'quotes':0,'ordered_qty':0})['consultations']+=1
    for order in orders:
        if order.status=='Cancelled' or not within(order.order_date,start,end):continue
        for row in frappe.get_doc('HSK Order',order.name).items:
            product=ws.readable('CRM Product',row.product)
            if not product:continue
            products.setdefault(product.name,{'name':product.name,'product_name':product.product_name,'image':product.image,'consultations':0,'quotes':0,'ordered_qty':0})['ordered_qty']+=row.qty
    from hasaki_social_inbox import quotations
    for doc in conversations:
        # Conversation quotations exist before Deal conversion. Count each
        # immutable revision once, including revisions made before checkout.
        for quote in quotations.listing(doc):
            if not within(quote['creation'],start,end):continue
            data=quotations.read(doc,quote['name'])
            for row in data['items']:
                product=ws.readable('CRM Product',row['product'])
                if product:products.setdefault(product.name,{'name':product.name,'product_name':product.product_name,'image':product.image,'consultations':0,'quotes':0,'ordered_qty':0})['quotes']+=1
        if not doc.deal or not ws.readable('CRM Deal',doc.deal):continue
        comments=get_document_comments('CRM Deal',doc.deal,fields=['name'],extra_filters=[['subject','like',w.quote_subject(doc)+'%'],['creation','between',[start,end-timedelta(microseconds=1)]]],page_length=10001)
        for comment in comments:
            try:data=w.read_quote(doc,comment.name)
            except (frappe.ValidationError,frappe.PermissionError):continue
            for row in data['items']:
                product=ws.readable('CRM Product',row['product'])
                if product:products.setdefault(product.name,{'name':product.name,'product_name':product.product_name,'image':product.image,'consultations':0,'quotes':0,'ordered_qty':0})['quotes']+=1
    recent=ws.list_projection('Demo' if scope=='demo' else 'Live')
    recent=[r for r in recent if r.name in activity]
    deals=[d for n in {j['deal'] for links in journey_links.values() for j in links if j['deal']} if (d:=ws.readable('CRM Deal',n))]
    current['new_conversations']=sum(within(d.creation,start,end) for d in conversations)
    first_inbound={}
    for row in messages:
        if row.direction=='Inbound' and (row.conversation not in first_inbound or get_datetime(row.sent_at)<get_datetime(first_inbound[row.conversation])):first_inbound[row.conversation]=row.sent_at
    current['new_inbound_conversations']=sum(within(value,start,end) for value in first_inbound.values())
    lifecycle=customer_lifecycle(conversations,messages,orders,leads,deals,activity)
    current['unlinked_conversations']=lifecycle['unlinked']
    for row in recent:row['customer_stage']=lifecycle['stages'].get(row.name)
    current['unread_conversations']=sum(bool(r.unread_count) for r in recent)
    current['deals']=sum(within(d.creation,start,end) for d in deals)
    from hasaki_social_inbox import crm02
    current['consultation_requests']=sum(within(d.creation,start,end) and bool(crm02.case(d.name)) for d in leads)
    current['converted_leads']=sum(within(d.creation,start,end) and bool(d.converted) for d in leads)
    current['won_deals']=sum(within(d.creation,start,end) and d.status=='Won' for d in deals)
    current['lost_deals']=sum(within(d.creation,start,end) and d.status=='Lost' for d in deals)
    current['delivered_orders']=sum(within(o.order_date,start,end) and o.status!='Cancelled' and crm02.delivery(o.name).get('status')=='Delivered' for o in orders)
    current['completed_orders']=sum(within(o.order_date,start,end) and o.status=='Completed' and o.payment_status=='Paid' for o in orders)
    cohort={d.name for d in conversations if within(d.creation,start,end)}
    lead_cohort={d.name for d in conversations if d.name in cohort and any(x.name==j['lead'] and get_datetime(x.creation)<end for x in leads for j in journey_links[d.name])}
    deal_cohort={d.name for d in conversations if d.name in lead_cohort and any(x.name==j['deal'] and get_datetime(x.creation)<end for x in deals for j in journey_links[d.name])}
    cohort_orders=[o for o in orders if o.conversation in deal_cohort and o.status!='Cancelled' and get_datetime(o.order_date)<end]
    order_cohort={o.conversation for o in cohort_orders}
    paid_end=defaultdict(Decimal)
    for payment in all_payments:
        if payment.status=='Paid' and payment.paid_at and get_datetime(payment.paid_at)<end:paid_end[payment.order]+=amount(payment.amount)
    paid_cohort={o.conversation for o in cohort_orders if paid_end[o.name]>=amount(o.grand_total) and o.name not in refund_orders}
    funnel={'conversations':len(cohort),'leads':len(lead_cohort),'deals':len(deal_cohort),'orders':len(order_cohort),'paid':len(paid_cohort)}
    for agent in agents.values():
        agent['deals']=sum(d.owner==agent['name'] and within(d.creation,start,end) for d in deals)
        # Only signed reconciliation records prove the actual collector.
        from hasaki_social_inbox.payments import records
        receipts=[r for o in orders for r in records('Confirmation',o.name) if r.get('confirmed_by')==agent['name'] and within(r.get('paid_at'),start,end)]
        agent['cash_received']=str(sum((amount(r['amount']) for r in receipts),Decimal(0))) if receipts else None
    conversion=conversion_rates(cohort,orders,all_payments,refund_orders,end)
    return {'period':{'start':str(start.date()),'end':str((end-timedelta(days=1)).date()),'scope':scope},
        'data_scope':data_scope(),'customer_stages':lifecycle['counts'],'conversion_rates':conversion,
        'current':current,'previous':previous,'daily':daily,'statuses':dict(statuses),'interaction_types':dict(types),
        'agents':sorted(agents.values(),key=lambda r:r['assigned'],reverse=True),
        'products':sorted(products.values(),key=lambda r:(r['ordered_qty'],r['quotes']),reverse=True)[:10],
        'recent':recent[:8], 'payment_mix':payment_mix,'page_engagement':__import__('hasaki_social_inbox.page_engagement',fromlist=['cached']).cached() if manager() else {'available':False,'reason':'Not Available'}, 'funnel':funnel,'formulas':FORMULAS,'can_filter_agents':manager(),'can_refresh_page':frappe.session.user=='Administrator' or 'System Manager' in frappe.get_roles(),'generated_at':str(now_datetime())}
