"""Authorized Marketing aggregates, without chat bodies or customer identifiers.

All reads are bounded and server-side. Never switches to Administrator and never
returns peer IDs, CRM document names, attachment URLs or monetary values.
"""
from collections import Counter
from datetime import timedelta
import json
import frappe
from hasaki_social_inbox import social_roles, services as s, commerce as c
from hasaki_social_inbox.data_scope import snapshot
from frappe.utils import get_datetime, now_datetime


def bounded(doctype, **kwargs):
    limit = 10001 if doctype == s.CONVERSATION else 100001
    rows = frappe.get_all(doctype, limit_page_length=limit, **kwargs)
    if len(rows) >= limit: c.fail('Thu hẹp khoảng dữ liệu để thống kê.')
    return rows


def dashboard(start_date,end_date,scope='live',assigned_to='',status=''):
    social_roles.require_tracking()
    if not social_roles.enabled() or social_roles.persona() != 'marketing':
        frappe.throw('Marketing analytics access required', frappe.PermissionError)
    if scope == 'business': scope = 'live'  # Existing bookmarks open all actual webhook traffic.
    if scope not in ('live','test','demo'): c.fail('Invalid data scope')
    if status not in ('','New','Open','Pending','Resolved','Closed'): c.fail('Invalid conversation status')
    from hasaki_social_inbox.tracking import bounds,within,period_summary,is_test_conversation,FORMULAS
    start,end=bounds(start_date,end_date);previous_start=start-(end-start)
    filters=s.mode_filters('Facebook','Demo' if scope=='demo' else 'Live')
    if assigned_to: filters['assigned_to']=assigned_to
    if status: filters['status']=status
    conversations=bounded(s.CONVERSATION,filters=filters,
        fields=['name','creation','status','assigned_to','customer','lead','deal','platform'])
    if scope=='test':conversations=[d for d in conversations if is_test_conversation(d)]
    names=[d.name for d in conversations];messages=[]
    for pos in range(0,len(names),200):
        # No body, peer identity, provider ID or reaction content is selected.
        messages.extend(bounded(s.MESSAGE,filters={'conversation':['in',names[pos:pos+200]],'sent_at':['<',end]},
            fields=['name','conversation','direction','delivery_status','sent_at','creation','sender','attachments_json']))
    if len(messages)>100000:c.fail('Thu hẹp khoảng dữ liệu để thống kê.')
    from hasaki_social_inbox.conversation_state import journey_references
    journey_links={d.name:journey_references(d) for d in conversations}
    lead_names={j['lead'] for links in journey_links.values() for j in links if j['lead']};deal_names={j['deal'] for links in journey_links.values() for j in links if j['deal']}
    leads=bounded('CRM Lead',filters={'name':['in',list(lead_names)]},fields=['name','creation']) if lead_names else []
    deals=bounded('CRM Deal',filters={'name':['in',list(deal_names)]},fields=['name','creation']) if deal_names else []
    lead_map={d.name:d for d in leads};deal_map={d.name:d for d in deals}
    # Aggregate order counts only; test financial documents never become live revenue.
    orders=[]
    for doc in conversations:
        if not doc.customer:continue
        rows=bounded('HSK Order',filters={'customer':doc.customer,'source_channel':'Manual',
            'integration_key':['like',c.order_prefix(doc)+'%']},fields=['name','order_date','status','payment_status'])
        for row in rows:row['conversation']=doc.name
        orders.extend(rows)
    current=period_summary(conversations,messages,[],leads,start,end)
    previous=period_summary(conversations,messages,[],leads,previous_start,start)
    for period in (current,previous):
        for key in ('order_value','revenue'):period.pop(key,None)
    for result,lower,upper in ((current,start,end),(previous,previous_start,start)):
        result['orders']=sum(o.status!='Cancelled' and within(o.order_date,lower,upper) for o in orders)
        result['deals']=sum(within(d.creation,lower,upper) for d in deals)
        result['new_conversations']=sum(within(d.creation,lower,upper) for d in conversations)
    active={m.conversation for m in messages if within(m.sent_at,start,end)}|{d.name for d in conversations if within(d.creation,start,end)}
    first={}
    for row in messages:
        if row.direction=='Inbound' and (row.conversation not in first or get_datetime(row.sent_at)<get_datetime(first[row.conversation])):first[row.conversation]=row.sent_at
    current['new_inbound_conversations']=sum(within(v,start,end) for v in first.values())
    current['unlinked_conversations']=sum(d.name in active and not any((d.customer,d.lead,d.deal)) for d in conversations)
    stages=Counter();answered={m.conversation for m in messages if m.direction=='Outbound' and m.delivery_status in ('Sent','Delivered','Read')}
    purchased={o.conversation for o in orders if o.status!='Cancelled' and o.payment_status=='Paid'}
    for doc in conversations:
        if doc.name in active:
            stages['purchased' if doc.name in purchased else 'deal' if doc.deal in deal_map else 'lead' if doc.lead in lead_map
                   else 'consulting' if doc.name in answered or doc.customer or doc.status!='New' else 'new']+=1
    types=Counter()
    for row in messages:
        if not within(row.sent_at,start,end) or row.delivery_status in ('Failed','Pending'):continue
        try:attachments=json.loads(row.attachments_json or '[]')
        except (ValueError,TypeError):attachments=[]
        if not attachments:types['text']+=1
        for item in attachments:
            if isinstance(item,dict):types['image' if item.get('type')=='image' else 'product' if item.get('type')=='product' else 'file']+=1
    if names:
        from zoneinfo import ZoneInfo
        zone=ZoneInfo(frappe.utils.get_system_timezone());lo=int(start.replace(tzinfo=zone).timestamp()*1000);hi=int(end.replace(tzinfo=zone).timestamp()*1000)
        event_rows=frappe.db.sql("SELECT e.event_type,COUNT(DISTINCT e.name) AS total FROM `tabHSK Messenger Event` e WHERE e.processing_status=%(state)s AND CAST(e.occurred_ms AS UNSIGNED)>=%(lo)s AND CAST(e.occurred_ms AS UNSIGNED)<%(hi)s AND e.event_type IN ('message_reactions','messaging_postbacks') AND EXISTS (SELECT 1 FROM `tabHSK Social Conversation` v WHERE v.name IN %(names)s AND v.provider_account_id=e.provider_account_id AND v.external_user_id=e.external_user_id) GROUP BY e.event_type",{'state':'Applied','lo':lo,'hi':hi,'names':tuple(names)},as_dict=True)
        for event in event_rows:types[{'message_reactions':'reaction','messaging_postbacks':'postback'}[event.event_type]]+=event.total
    current['interactions']+=types['reaction']+types['postback'];previous['interactions']=None
    daily=[];day=start
    while day<end:
        rows=[m for m in messages if within(m.sent_at,day,day+timedelta(days=1))]
        daily.append({'date':str(day.date()),'received':sum(m.direction=='Inbound' for m in rows),
            'sent':sum(m.direction=='Outbound' and m.delivery_status in ('Sent','Delivered','Read') for m in rows),
            'conversations':sum(within(d.creation,day,day+timedelta(days=1)) for d in conversations)})
        day+=timedelta(days=1)
    cohort={d.name for d in conversations if within(d.creation,start,end)}
    lc={d.name for d in conversations if d.name in cohort and any(j['lead'] in lead_map and get_datetime(lead_map[j['lead']].creation)<end for j in journey_links[d.name])}
    dc={d.name for d in conversations if d.name in lc and any(j['deal'] in deal_map and get_datetime(deal_map[j['deal']].creation)<end for j in journey_links[d.name])}
    oc={o.conversation for o in orders if o.conversation in dc and o.status!='Cancelled' and get_datetime(o.order_date)<end}
    return {'analytics_only':True,'period':{'start':str(start.date()),'end':str((end-timedelta(days=1)).date()),'scope':scope},
        'data_scope':snapshot(),'current':current,'previous':previous,'daily':daily,
        'statuses':dict(Counter(d.status for d in conversations if d.name in active)),
        'interaction_types':dict(types),'customer_stages':dict(stages),
        'funnel':{'conversations':len(cohort),'leads':len(lc),'deals':len(dc),'orders':len(oc)},
        'agents':[],'products':[],'recent':[],'payment_mix':{},'formulas':FORMULAS,
        'can_filter_agents':False,'can_refresh_page':True,'page_engagement':__import__('hasaki_social_inbox.page_engagement',fromlist=['cached']).cached(),
        'generated_at':str(now_datetime())}
