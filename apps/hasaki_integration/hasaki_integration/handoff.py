"""Synthetic clean-site prerequisites and read-only handoff health.

Not an install/migration hook. Never bootstrap production or a populated site.
No real names, phone numbers, provider credentials or transaction replacement.
"""
import json,secrets
from collections import Counter
import frappe

def isolated():
 if not frappe.conf.get('hasaki_handoff_demo_site') or frappe.local.site=='crm.localhost':frappe.throw('Synthetic bootstrap is restricted to an explicitly marked isolated site')

def bootstrap_demo():
 isolated()
 if frappe.db.exists('DocType','HSK Order') and frappe.db.count('HSK Order') and not frappe.conf.get('hasaki_handoff_masters_ready'):frappe.throw('Transactions already exist; refusing to adopt or replace masters')
 # New sites have not run the interactive setup wizard. Integration timestamps
 # require an explicit business timezone, independent of the host/container TZ.
 settings=frappe.get_single('System Settings')
 changed=False
 for field,value in [('time_zone','Asia/Ho_Chi_Minh'),('language','en')]:
  if not settings.get(field):settings.set(field,value);changed=True
 if changed:settings.save(ignore_permissions=True)
 from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
 # Pre-install masters must not pre-create the App's Module Def: Frappe owns
 # that insert during install-app. Custom is the native custom-data module.
 master_module='Hasaki Integration' if frappe.db.exists('Module Def','Hasaki Integration') else 'Custom'
 if not frappe.db.exists('DocType','HSK Product Category'):
  frappe.get_doc({'doctype':'DocType','name':'HSK Product Category','module':master_module,'custom':1,'autoname':'field:category_id','fields':[{'fieldname':'category_id','fieldtype':'Data','label':'Category ID','reqd':1,'unique':1},{'fieldname':'category_name','fieldtype':'Data','label':'Category Name','reqd':1}], 'permissions':[{'role':'System Manager','read':1,'write':1,'create':1,'delete':1},{'role':'Sales User','read':1},{'role':'Sales Manager','read':1}]}).insert(ignore_permissions=True)
 fields={'Contact':[{'fieldname':'custom_customer_id','fieldtype':'Data','label':'Hasaki Customer ID','unique':1}], 'CRM Product':[{'fieldname':'custom_cost_price','fieldtype':'Currency','label':'Cost Price'},{'fieldname':'custom_product_category','fieldtype':'Link','options':'HSK Product Category','label':'Product Category'}], 'User':[{'fieldname':'crm_availability','fieldtype':'Link','options':'CRM Availability Status','label':'CRM Availability'}]}
 for name in ('custom_brand','custom_category','custom_skin_type','custom_capacity'):fields['CRM Product'].append({'fieldname':name,'fieldtype':'Data','label':name.replace('custom_','').replace('_',' ').title()})
 for name in ('custom_benefits','custom_ingredients','custom_usage_instructions'):fields['CRM Product'].append({'fieldname':name,'fieldtype':'Small Text','label':name.replace('custom_','').replace('_',' ').title()})
 for dt,rows in fields.items():
  for row in rows:
   field=frappe.get_meta(dt).get_field(row['fieldname'])
   if field:
    if field.fieldtype!=row['fieldtype'] or (row.get('options') and row['fieldtype']=='Link' and field.options!=row['options']):frappe.throw('Existing shared field differs: '+dt+'.'+row['fieldname'])
   else:create_custom_fields({dt:[row]})
 from hasaki_integration.validate_demo_data import load
 data=load();master=data['master_snapshot']
 for category in master['categories']:
  if not frappe.db.exists('HSK Product Category',category['category_id']):frappe.get_doc({'doctype':'HSK Product Category',**category}).insert(ignore_permissions=True)
 for code in sorted({r['customer_id'] for r in data['orders']}):
  if not frappe.db.exists('Contact',{'custom_customer_id':code}):frappe.get_doc({'doctype':'Contact','first_name':'Demo Customer '+code,'custom_customer_id':code}).insert(ignore_permissions=True)
 for product in master['products']:
  if not frappe.db.exists('CRM Product',{'product_code':product['product_code']}):frappe.get_doc({'doctype':'CRM Product',**product,'image':'/assets/hasaki_integration/demo-product.svg'}).insert(ignore_permissions=True)
 for dt,field,values in [('CRM Lead Source','source_name',['Web Form','Website','WooCommerce','Facebook','Hotline','App Hasaki','TikTok Shop']),('CRM Lead Status','lead_status',['New','Contacted','Nurture','Qualified','Converted','Unqualified','Junk']),('CRM Deal Status','deal_status',['Qualification','Demo/Making','Proposal/Quotation','Negotiation','Ready to Close','Cho giao hang','Won','Lost'])]:
  meta=frappe.get_meta(dt);type_field=meta.get_field('type');options=(type_field.options or '').splitlines() if type_field else []
  for pos,value in enumerate(values,1):
   if frappe.db.exists(dt,value):continue
   row={'doctype':dt,field:value,'position':pos,'color':'gray'}
   if type_field:row['type']=value if value in options else 'Open' if 'Open' in options else options[0]
   frappe.get_doc(row).insert(ignore_permissions=True)
 for role in ('Sales User','Sales Manager','CSKH Hasaki'):
  if not frappe.db.exists('Role',role):frappe.get_doc({'doctype':'Role','role_name':role,'desk_access':1}).insert(ignore_permissions=True)
 if not frappe.db.exists('CRM Availability Status','Available'):
  frappe.get_doc({'doctype':'CRM Availability Status','availability_status':'Available','category':'Active','enabled':1,'color':'green','position':4}).insert(ignore_permissions=True)
 for email,role in [('tuvan@hasaki.example','Sales User'),('cskh1@hasaki.example','Sales User'),('cskh2@hasaki.example','Sales User'),('manager@hasaki.example','Sales Manager')]:
  if not frappe.db.exists('User',email):
   user=frappe.get_doc({'doctype':'User','email':email,'first_name':'Synthetic Hasaki Staff','enabled':1,'send_welcome_email':0,'user_type':'System User','crm_availability':'Available','roles':[{'role':role}]});user.insert(ignore_permissions=True)
  user=frappe.get_doc('User',email)
  if email in ('tuvan@hasaki.example','cskh1@hasaki.example') and not user.api_key:
   user.api_key=secrets.token_hex(16);user.api_secret=secrets.token_urlsafe(32);user.save(ignore_permissions=True)
 if not frappe.db.exists('Assignment Rule','Hasaki Synthetic Lead Assignment'):
  frappe.get_doc({'doctype':'Assignment Rule','name':'Hasaki Synthetic Lead Assignment','description':'Synthetic isolated handoff assignment','document_type':'CRM Lead','assign_condition':'True','rule':'Round Robin','priority':1,'users':[{'user':'tuvan@hasaki.example'}],'assignment_days':[{'day':day} for day in ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')]}).insert(ignore_permissions=True)
 from frappe.installer import update_site_config
 update_site_config('hasaki_handoff_masters_ready',1);frappe.db.commit()
 return {'synthetic_masters_ready':True,'contacts':100,'products':200,'categories':14,'existing_master_rows_overwritten':False}

def health():
 required=('HSK Order','HSK Order Item','HSK Payment','HSK Order Status History','HSK Integration Event','HSK Social Conversation','HSK Message Log','HSK Messenger Event')
 missing=[dt for dt in required if not frappe.db.exists('DocType',dt)]
 if missing:frappe.throw('Missing DocTypes: '+', '.join(missing))
 data={'site':frappe.local.site,'apps':frappe.get_installed_apps(),'doctypes':len(required),'social_demo_enabled':bool(frappe.conf.get('hasaki_social_demo_enabled')),'dataset_enabled':bool(frappe.conf.get('hasaki_enable_demo_data'))}
 if data['dataset_enabled']:
  from hasaki_integration.seed_demo_data import reconcile
  result=reconcile();data['dataset_matches_frozen']=result['matches_frozen_dataset']
  if not result['matches_frozen_dataset']:frappe.throw('Dataset drift; existing records were not overwritten')
 return data

def install_probe_state():
 isolated()
 import hashlib
 targets=('HSK Order','HSK Order Item','HSK Payment','HSK Order Status History')
 hashes={dt:hashlib.sha256(json.dumps(frappe.get_all(dt,fields=['*'],order_by='name',limit_page_length=0),sort_keys=True,default=str).encode()).hexdigest() for dt in targets}
 from hasaki_integration.seed_demo_data import reconcile
 return {'orders':frappe.db.count('HSK Order'),'items':frappe.db.count('HSK Order Item'),'payments':frappe.db.count('HSK Payment'),'hashes':hashes,'matches_frozen_dataset':reconcile().get('matches_frozen_dataset',False) if frappe.conf.get('hasaki_enable_demo_data') else False,'patch_marked':bool(frappe.db.exists('Patch Log',{'patch':'hasaki_integration.patches.seed_demo_transactions_v1'}))}
