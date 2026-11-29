doc_events = {
    "HSK Social Conversation": {"after_insert": ["hasaki_social_inbox.realtime.changed","hasaki_social_inbox.profiles.on_conversation_insert"], "on_update": "hasaki_social_inbox.realtime.changed"},
    "HSK Message Log": {"after_insert": "hasaki_social_inbox.realtime.changed", "on_update": "hasaki_social_inbox.realtime.changed"},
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
