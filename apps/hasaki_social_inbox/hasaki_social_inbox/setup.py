import frappe

def sync_optional_link():
    # Never provision the consultation module or change its schema.
    if frappe.db.exists("DocType", "HSK Consultation Request"):
        from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
        create_custom_fields({"HSK Social Conversation": [{
            "fieldname": "consultation_request", "label": "Consultation Request",
            "fieldtype": "Link", "options": "HSK Consultation Request", "insert_after": "deal"}]})


def sync_messenger_indexes():
    frappe.db.add_index("HSK Message Log", ["conversation", "provider_message_id"], "social_provider_lookup")
    frappe.db.add_index("HSK Messenger Event", ["provider_account_id", "external_user_id", "processing_status"], "messenger_pending_lookup")


def migrate_social_inbox():
    sync_optional_link()
    sync_messenger_indexes()
    from hasaki_social_inbox.crm02_setup import migrate
    migrate()

    from hasaki_social_inbox.business_setup import migrate as migrate_business
    migrate_business()
