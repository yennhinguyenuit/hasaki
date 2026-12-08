"""Inbound identity uses platform + Page + PSID, never name/phone matching."""
import frappe
from frappe.utils import now_datetime
from hasaki_social_inbox import services as s,crm02 as b,social_roles as roles,social_flow as flow


def identity_key(doc):return s.key(doc.platform,doc.provider_account_id,doc.external_user_id)


def open_lead(doc):
    if not doc.lead or not frappe.db.exists('CRM Lead',doc.lead):return None
    lead=frappe.get_doc('CRM Lead',doc.lead)
    if not lead.converted and lead.status not in ('Unqualified','Junk','Lost','Converted'):return lead
    if doc.deal and frappe.db.get_value('CRM Deal',doc.deal,'status') not in ('Won','Lost'):return lead
    return None


def ensure(doc):
    if not flow.enabled():return None
    if doc.platform not in ('Facebook','Demo') or (doc.platform=='Demo' and doc.demo_channel!='Facebook'):return None
    # The caller holds the conversation row lock in the existing inbound transaction.
    if not doc.lead:
        index=b.read_record('MessengerIdentityIndex',identity_key(doc))
        if index and index.get('conversation')==doc.name and frappe.db.exists('CRM Lead',index.get('lead')):
            identity=b.read_record('MessengerIdentity',index['lead'])
            if identity and identity.get('facebook_user_id')==doc.external_user_id and identity.get('page_id')==doc.provider_account_id:
                doc.lead=index['lead'];s.internal(doc).save(ignore_permissions=True)
    current=open_lead(doc)
    if current:
        sync_profile(doc.name);return current
    from hasaki_social_inbox import profiles
    profile=profiles.load(doc.name);name=profile.get('facebook_name') or 'Khách Messenger (chờ tên Facebook)'
    users=roles.available_sales()
    preferred=None
    if doc.platform=='Demo':
        from pathlib import Path
        import json
        marker=Path(frappe.get_site_path('private','crm02_username_logins.json'))
        preferred=json.loads(marker.read_text()).get('users',{}).get('sales') if marker.exists() else None
    owner=doc.assigned_to if doc.assigned_to in users else preferred if preferred in users else (min(users,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u)) if users else None)
    if doc.lead or doc.deal:
        b.write_record('PreviousJourney',doc.name+':'+str(doc.lead),'HSK Social Conversation',doc.name,
            {'conversation':doc.name,'lead':doc.lead,'deal':doc.deal,'customer':doc.customer,'at':str(now_datetime())})
        doc.lead=None;doc.deal=None;s.internal(doc).save(ignore_permissions=True)
    lead=frappe.get_doc({'doctype':'CRM Lead','first_name':name,'source':'Facebook','status':'New','lead_owner':owner,'image':profile.get('avatar') or None})
    lead.flags.crm02_conversation=doc.name;lead.flags.crm02_ack={}
    prior=frappe.flags.get('hsk_intake_conversation');frappe.flags.hsk_intake_conversation=doc.name
    try:lead.insert()  # Administrator webhook purpose; native owner/ToDo hooks remain authoritative.
    finally:frappe.flags.hsk_intake_conversation=prior
    doc.reload();doc.lead=lead.name;doc.assigned_to=owner;s.internal(doc).save(ignore_permissions=True)
    if doc.platform=='Demo':b.write_record('DemoIdentity','CRM Lead:'+lead.name,'CRM Lead',lead.name,{'conversation':doc.name,'platform':'Demo'})
    value={'conversation':doc.name,'lead':lead.name,'platform':doc.platform,'page_id':doc.provider_account_id,
           'facebook_user_id':doc.external_user_id,'facebook_display_name':profile.get('facebook_name') or '',
           'auto_name':name,'avatar':profile.get('avatar') or '', 'created_at':str(now_datetime())}
    b.write_record('MessengerIdentity',lead.name,'CRM Lead',lead.name,value)
    b.write_record('MessengerIdentityIndex',identity_key(doc),'HSK Social Conversation',doc.name,{'conversation':doc.name,'lead':lead.name},replace=True)
    state=b.case(lead.name,True)
    if state:
        state.update(intake_accepted=True,intake_owner=owner,assigned_to=owner,care_owner=owner,phase='Consulting')
        b.save_case(state)
    from hasaki_social_inbox.commerce_notifications import queue_intake
    queue_intake(doc.name,lead.name)
    return lead


def received(doc,method=None):
    if not flow.enabled() or doc.direction!='Inbound' or doc.delivery_status!='Received':return
    conv=frappe.get_doc(s.CONVERSATION,doc.conversation,for_update=True)
    old=frappe.session.user
    try:
        # This hook runs only after an authenticated webhook/native DEMO ingest;
        # no whitelisted impersonation or caller-supplied ownership is exposed.
        frappe.set_user('Administrator');ensure(conv)
        from hasaki_social_inbox.conversation_state import inbound_received
        inbound_received(conv.name)
    finally:frappe.set_user(old)


def sync_profile(conversation):
    if not flow.enabled():return
    conv=frappe.get_doc(s.CONVERSATION,conversation)
    if not conv.lead:return
    value=b.read_record('MessengerIdentity',conv.lead)
    if not value or value.get('conversation')!=conv.name or value.get('facebook_user_id')!=conv.external_user_id:return
    from hasaki_social_inbox.profiles import load
    profile=load(conv.name);lead=frappe.get_doc('CRM Lead',conv.lead)
    changed=False
    # Renaming by Sale wins over a late Graph reply. The provider identity never changes.
    if profile.get('facebook_name') and not value.get('crm_name_edited') and lead.first_name==value.get('auto_name'):
        lead.first_name=profile['facebook_name'];value['auto_name']=lead.first_name;changed=True
    if profile.get('avatar') and lead.image!=profile['avatar']:lead.image=profile['avatar'];changed=True
    if changed:
        actor=frappe.session.user
        try:frappe.set_user('Administrator');lead.save()
        finally:frappe.set_user(actor)
    value.update(facebook_display_name=profile.get('facebook_name') or value.get('facebook_display_name',''),avatar=profile.get('avatar') or value.get('avatar',''))
    b.write_record('MessengerIdentity',conv.lead,'CRM Lead',conv.lead,value,replace=True)
