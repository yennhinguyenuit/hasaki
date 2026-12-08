"""Opt-in clean-site regression; never modifies live Messenger credentials."""
import importlib,json,unittest,traceback
from pathlib import Path
import frappe

def _guard():
 if frappe.local.site=='crm.localhost' or frappe.conf.get('hasaki_handoff_demo_site') not in (True,1):frappe.throw('Handoff tests require an isolated marked site, never crm.localhost')

def backend():
 _guard();modules=['inbox','messenger_events','messenger_settings','meta_checks','commerce','workflow','zalo_removed','workspace','provider_health','profile_lifecycle','payments','social_commerce','branding','tracking_ingestion','team_theme','offline_demo','crm02']
 _backend_fixtures()
 class SafeResult(unittest.TestResult):
  def __init__(self):super().__init__();self.cases=[]
  def addSuccess(self,t):super().addSuccess(t);self.cases.append({'case':t.id(),'status':'Passed'})
  def addError(self,t,e):self.errors.append((t,'suppressed'));self.cases.append({'case':t.id(),'status':'Failed','type':e[0].__name__,'line':traceback.extract_tb(e[2])[-1].lineno})
  def addFailure(self,t,e):self.failures.append((t,'suppressed'));self.cases.append({'case':t.id(),'status':'Failed','type':e[0].__name__,'line':traceback.extract_tb(e[2])[-1].lineno})
 result=SafeResult()
 for name in modules:
  module=importlib.import_module('hasaki_social_inbox.tests.test_'+name)
  for cls in module.__dict__.values():
   if isinstance(cls,type) and issubclass(cls,unittest.TestCase) and cls.__module__==module.__name__:unittest.defaultTestLoader.loadTestsFromTestCase(cls).run(result)
 from hasaki_integration.tests.test_schema import SchemaTests
 unittest.defaultTestLoader.loadTestsFromTestCase(SchemaTests).run(result)
 frappe.db.rollback();frappe.set_user('Administrator');frappe.realtime.clear_realtime_log()
 for user in ('manager@hasaki.example','cskh2@hasaki.example'):frappe.clear_cache(user=user)
 report={'tests':result.testsRun,'failed':len(result.errors)+len(result.failures),'cases':result.cases,'real_provider_send':False,'synthetic_fixtures_rolled_back':True};_write('backend',report)
 if report['failed']:frappe.throw('Backend regression failed; inspect private handoff evidence')
 return {k:v for k,v in report.items() if k!='cases'}

def _backend_fixtures():
 """Missing clean-site prerequisites inside the test transaction, never production."""
 _guard()
 for email,role in [('manager@hasaki.example','Sales Manager'),('cskh2@hasaki.example','Sales User')]:
  if not frappe.db.exists('User',email):frappe.get_doc({'doctype':'User','email':email,'first_name':'TEST Handoff Staff','enabled':1,'send_welcome_email':0,'roles':[{'role':role}]}).insert(ignore_permissions=True)
 contact=frappe.get_all('Contact',pluck='name',order_by='creation asc',limit=1)[0]
 lead=frappe.get_doc({'doctype':'CRM Lead','first_name':'TEST Handoff Fixture','source':'Facebook','lead_owner':'Administrator'}).insert(ignore_permissions=True)
 from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
 convert_to_deal(lead.name,existing_contact=contact,if_converted='Return Existing')
 frappe.get_doc({'doctype':'CRM Task','title':'TEST Handoff unrelated task','status':'Todo','assigned_to':'Administrator'}).insert(ignore_permissions=True)

def signed_http():
 _guard()
 from frappe.installer import update_site_config
 from hasaki_social_inbox.tests.test_messenger_signed_http import run as messenger
 from hasaki_social_inbox.tests.test_tracking_signed_http import run as tracking
 import secrets
 config_path=Path(frappe.get_site_path('site_config.json'));original=config_path.read_bytes();config=json.loads(original)
 if config.get('hasaki_messenger'):frappe.throw('Synthetic regression refuses to replace any provider config')
 from hasaki_social_inbox.messenger_settings import read_storage
 if read_storage().get('access_token_encrypted') or read_storage().get('app_secret_encrypted'):frappe.throw('Run synthetic HTTP before configuring live provider credentials')
 try:
  config['hasaki_messenger']={'enabled':1,'account_id':'synthetic-handoff-page','app_secret':secrets.token_hex(32),'verify_token':secrets.token_urlsafe(32),'allow_live_send':0,'graph_version':'v27.0'};config_path.write_text(json.dumps(config,indent=2));frappe.conf.update(config)
  result={'messenger':messenger(),'tracking':tracking()}
 finally:
  config_path.write_bytes(original);frappe.conf.pop('hasaki_messenger',None)
 result['site_config_restored_exact_bytes']=config_path.read_bytes()==original;_write('signed-http',result);return result

def seed_demo():
 _guard()
 if not frappe.conf.get('hasaki_social_demo_enabled'):return {'skipped':True}
 from hasaki_social_inbox import services as s
 with s.inbound_transaction('Facebook'):
  row=s.ingest('Facebook','demo-facebook','demo-customer','demo-customer','demo-welcome','Xin chao, toi can tu van san pham.',demo=True)
  doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
  if not doc.assigned_to:doc.assigned_to='Administrator';s.internal(doc).save(ignore_permissions=True)
 return {'demo_seeded':True,'provider_called':False}

def _write(name,value):
 root=Path(frappe.get_site_path('private','handoff-tests'));root.mkdir(exist_ok=True);root.chmod(0o700);p=root/(name+'.json');p.write_text(json.dumps(value,indent=2,default=str));p.chmod(0o600)
