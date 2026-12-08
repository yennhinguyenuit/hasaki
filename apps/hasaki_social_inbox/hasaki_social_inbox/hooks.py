doc_events = {
    "HSK Social Conversation": {"after_insert": ["hasaki_social_inbox.realtime.changed","hasaki_social_inbox.profiles.on_conversation_insert"], "on_update": "hasaki_social_inbox.realtime.changed"},
    "HSK Message Log": {"after_insert": ["hasaki_social_inbox.realtime.changed", "hasaki_social_inbox.crm02.message_changed"], "on_update": ["hasaki_social_inbox.realtime.changed", "hasaki_social_inbox.crm02.message_changed"]},
}

app_name = "hasaki_social_inbox"
app_title = "Hasaki CRM"
app_publisher = "Hasaki Team"
app_description = "Messenger inbox and CRM02"
app_email = "team@hasaki.example"
app_license = "mit"
required_apps = ["crm", "hasaki_integration"]
after_install = ["hasaki_social_inbox.setup.migrate_social_inbox", "hasaki_social_inbox.branding.apply_all"]
after_migrate = ["hasaki_social_inbox.setup.migrate_social_inbox", "hasaki_social_inbox.branding.apply_all"]
page_renderer = ["hasaki_social_inbox.website.CRMInboxRenderer"]
permission_query_conditions = {
    "HSK Social Conversation": "hasaki_social_inbox.permissions.conversation_query",
    "HSK Message Log": "hasaki_social_inbox.permissions.message_query",
}
has_permission = {
    "HSK Social Conversation": "hasaki_social_inbox.permissions.has_permission",
    "HSK Message Log": "hasaki_social_inbox.permissions.has_permission",
}
override_whitelisted_methods = {"frappe.apps.get_apps": "hasaki_social_inbox.branding.get_apps"}

after_request = ["hasaki_social_inbox.messenger_settings.protect_response"]

permission_query_conditions["HSK Messenger Event"] = "hasaki_social_inbox.messenger_events.event_query"
has_permission["HSK Messenger Event"] = "hasaki_social_inbox.messenger_events.event_permission"

# CRM02 owns these extensions; A4.8 controllers and core remain unchanged.
override_doctype_class = {"Assignment Rule": "hasaki_social_inbox.crm02_assignment.CRM02AssignmentRule"}
doc_events.update({
    "CRM Lead": {"after_insert": "hasaki_social_inbox.crm02.lead_inserted", "validate": "hasaki_social_inbox.crm02.lead_validate", "on_update": "hasaki_social_inbox.crm02.lead_changed", "on_change": "hasaki_social_inbox.crm02.lead_changed"},
    "CRM Deal": {"validate": "hasaki_social_inbox.crm02.deal_validate", "after_insert": "hasaki_social_inbox.crm02.deal_inserted"},
    "HSK Order": {"validate": "hasaki_social_inbox.crm02.order_validate", "on_update": "hasaki_social_inbox.crm02.order_changed"},
    "HSK Payment": {"validate": "hasaki_social_inbox.crm02.payment_validate", "on_update": "hasaki_social_inbox.crm02.payment_changed"},
    "CRM Task": {"validate": "hasaki_social_inbox.crm02.task_validate"},
    "Comment": {"validate": "hasaki_social_inbox.crm02.protect_record", "on_trash": "hasaki_social_inbox.crm02.protect_record"},
    "Communication": {"after_insert": "hasaki_social_inbox.crm02.communication_received"},
    "Email Queue": {"on_update": "hasaki_social_inbox.crm02.email_queue_changed"},
    "CRM Call Log": {"after_insert": "hasaki_social_inbox.crm02.call_changed", "on_update": "hasaki_social_inbox.crm02.call_changed"},
})
scheduler_events = {"cron": {"* * * * *": ["hasaki_social_inbox.crm02.tick"]}}
permission_query_conditions["HSK Skin Profile"] = "hasaki_social_inbox.crm02.skin_query"
has_permission["HSK Skin Profile"] = "hasaki_social_inbox.crm02.skin_permission"
for _dt in ("CRM Lead", "CRM Deal", "Contact", "HSK Order", "HSK Payment"):
    has_permission[_dt] = "hasaki_social_inbox.crm02.department_permission"

# Capability policy is activated only on an accepted CRM02 workspace.
for _dt, _query in {'CRM Lead':'lead_query','CRM Deal':'deal_query','Contact':'contact_query',
        'HSK Order':'order_query','HSK Payment':'payment_query','CRM Task':'task_query','CRM Product':'product_query'}.items():
    permission_query_conditions[_dt] = 'hasaki_social_inbox.business_policy.' + _query
for _dt in ('CRM Task','CRM Product'):
    has_permission[_dt] = 'hasaki_social_inbox.business_policy.document_permission'

doc_events['DocShare'] = {'validate':'hasaki_social_inbox.business_policy.validate_share'}

# Aggregate reports are a management capability, including direct native RPCs.
override_whitelisted_methods['crm.api.dashboard.get_dashboard']='hasaki_social_inbox.business_dashboard.get_dashboard'
override_whitelisted_methods['crm.api.dashboard.get_chart']='hasaki_social_inbox.business_dashboard.get_chart'
override_whitelisted_methods['crm.api.dashboard.get_total_leads']='hasaki_social_inbox.business_dashboard.get_total_leads'
override_whitelisted_methods['crm.api.dashboard.get_ongoing_deals']='hasaki_social_inbox.business_dashboard.get_ongoing_deals'
override_whitelisted_methods['crm.api.dashboard.get_average_ongoing_deal_value']='hasaki_social_inbox.business_dashboard.get_average_ongoing_deal_value'
override_whitelisted_methods['crm.api.dashboard.get_won_deals']='hasaki_social_inbox.business_dashboard.get_won_deals'
override_whitelisted_methods['crm.api.dashboard.get_average_won_deal_value']='hasaki_social_inbox.business_dashboard.get_average_won_deal_value'
override_whitelisted_methods['crm.api.dashboard.get_average_deal_value']='hasaki_social_inbox.business_dashboard.get_average_deal_value'
override_whitelisted_methods['crm.api.dashboard.get_average_time_to_close_a_lead']='hasaki_social_inbox.business_dashboard.get_average_time_to_close_a_lead'
override_whitelisted_methods['crm.api.dashboard.get_average_time_to_close_a_deal']='hasaki_social_inbox.business_dashboard.get_average_time_to_close_a_deal'
override_whitelisted_methods['crm.api.dashboard.get_sales_trend']='hasaki_social_inbox.business_dashboard.get_sales_trend'
override_whitelisted_methods['crm.api.dashboard.get_forecasted_revenue']='hasaki_social_inbox.business_dashboard.get_forecasted_revenue'
override_whitelisted_methods['crm.api.dashboard.get_funnel_conversion']='hasaki_social_inbox.business_dashboard.get_funnel_conversion'
override_whitelisted_methods['crm.api.dashboard.get_deals_by_stage_axis']='hasaki_social_inbox.business_dashboard.get_deals_by_stage_axis'
override_whitelisted_methods['crm.api.dashboard.get_deals_by_stage_donut']='hasaki_social_inbox.business_dashboard.get_deals_by_stage_donut'
override_whitelisted_methods['crm.api.dashboard.get_lost_deal_reasons']='hasaki_social_inbox.business_dashboard.get_lost_deal_reasons'
override_whitelisted_methods['crm.api.dashboard.get_leads_by_source']='hasaki_social_inbox.business_dashboard.get_leads_by_source'
override_whitelisted_methods['crm.api.dashboard.get_deals_by_source']='hasaki_social_inbox.business_dashboard.get_deals_by_source'
override_whitelisted_methods['crm.api.dashboard.get_deals_by_territory']='hasaki_social_inbox.business_dashboard.get_deals_by_territory'
override_whitelisted_methods['crm.api.dashboard.get_deals_by_salesperson']='hasaki_social_inbox.business_dashboard.get_deals_by_salesperson'
override_whitelisted_methods['crm.api.dashboard.get_base_currency_symbol']='hasaki_social_inbox.business_dashboard.get_base_currency_symbol'
override_whitelisted_methods['crm.api.dashboard.get_deal_status_change_counts']='hasaki_social_inbox.business_dashboard.get_deal_status_change_counts'
override_whitelisted_methods['crm.api.dashboard.reset_to_default']='hasaki_social_inbox.business_dashboard.reset_to_default'

for _dt in ('CRM Lead','CRM Deal'):
    doc_events[_dt]['before_validate']='hasaki_social_inbox.business_policy.before_validate_owner'
doc_events['CRM Deal']['on_update']='hasaki_social_inbox.business_policy.clear_pending_owner'

after_request.append('hasaki_social_inbox.business_policy.protect_response')

override_whitelisted_methods["frappe.utils.global_search.search"]="hasaki_social_inbox.business_dashboard.search"

before_request = ["hasaki_social_inbox.business_policy.before_request"]
override_whitelisted_methods["crm.api.exchange_rate.get_exchange_rate"]="hasaki_social_inbox.business_dashboard.get_exchange_rate"

after_request.append("hasaki_social_inbox.business_policy.protect_desk_response")

# Native Sales User also has note/call/company access; scope every backend surface.
permission_query_conditions['CRM Organization']='hasaki_social_inbox.business_policy.organization_query'
has_permission['CRM Organization']='hasaki_social_inbox.business_policy.organization_permission'
for _dt,_query in {'CRM Call Log':'call_log_query','FCRM Note':'note_query'}.items():
    permission_query_conditions[_dt]='hasaki_social_inbox.business_policy.'+_query
    has_permission[_dt]='hasaki_social_inbox.business_policy.activity_permission'

# Messenger sales intake + COD/Banking; all actions scoped to explicit flow orders.
def _flow_hook(doctype,event,method):
    current=doc_events.setdefault(doctype,{}).get(event,[])
    if isinstance(current,str):current=[current]
    doc_events[doctype][event]=list(current)+[method]
_flow_hook('HSK Message Log','after_insert','hasaki_social_inbox.messenger_intake.received')
_flow_hook('HSK Order','validate','hasaki_social_inbox.social_flow.validate_order')
_flow_hook('HSK Order','on_update','hasaki_social_inbox.social_flow.order_changed')
_flow_hook('HSK Payment','validate','hasaki_social_inbox.social_flow.validate_payment')
_flow_hook('HSK Payment','on_update','hasaki_social_inbox.social_flow.payment_changed')
permission_query_conditions['HSK Order']='hasaki_social_inbox.social_flow.order_query'
permission_query_conditions['HSK Payment']='hasaki_social_inbox.social_flow.payment_query'
after_request.append('hasaki_social_inbox.social_flow.protect_response')
after_migrate.append('hasaki_social_inbox.social_flow.ensure_templates')

_flow_hook('CRM Task','validate','hasaki_social_inbox.social_flow.validate_task')

_flow_hook('ToDo','validate','hasaki_social_inbox.social_flow.validate_todo')
has_permission['CRM Task']='hasaki_social_inbox.social_flow.task_permission_chain'
permission_query_conditions['CRM Task']='hasaki_social_inbox.social_flow.task_query'

# Conversation state follows CRM02 business events, not dashboard rendering.
for _dt in ("CRM Lead","CRM Deal","HSK Order"):
    _flow_hook(_dt,"on_update","hasaki_social_inbox.conversation_state.document_changed")
