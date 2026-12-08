"""Opt-in existing-site HTTP regression. No test runner master-data seeding.

bench --site crm.localhost execute hasaki_social_inbox.tests.test_a48_http_regression.run
Uses existing integration credentials without rotation. Temporary store config is
restored byte-for-byte. Existing cases are unchanged; exact run-owned records are
removed via ORM. Passing cases do not replace a whole-site audit: native Lead
Assignment Rules can update their modified timestamp during real HTTP calls.
Do not reset that timestamp to manufacture a passing audit. Evidence stays in site/private/social-a48-http, never App source.
"""
import json
import frappe

def run():
    """Run existing A4.8 HTTP test cases unchanged, with exact owned ORM cleanup."""
    import unittest,hashlib,traceback
    from pathlib import Path
    from unittest.mock import patch
    from frappe.utils.password import get_decrypted_password
    from hasaki_integration import demo_regression as reg
    from hasaki_integration.tests import test_integration_http as http
    assert frappe.local.site=='crm.localhost' or frappe.conf.get('hasaki_handoff_demo_site') in (True, 1), 'Existing regression cases target crm.localhost only'
    root=Path(frappe.get_site_path('private','social-a48-http',frappe.generate_hash(length=12)));root.mkdir(parents=True,exist_ok=False);root.chmod(0o700);reports={}
    def write(name,value):
     (root/('a48_'+name+'.json')).write_text(json.dumps(value,indent=2,default=str));reports[name]=value;return value
    class SafeResult(unittest.TestResult):
     def __init__(self):super().__init__();self.records=[]
     def addSuccess(self,test):super().addSuccess(test);self.records.append({'case':test.id(),'status':'Passed'})
     def addFailure(self,test,err):self.failures.append((test,'suppressed'));self.records.append({'case':test.id(),'status':'Failed','error_type':err[0].__name__,'line':traceback.extract_tb(err[2])[-1].lineno})
     def addError(self,test,err):self.errors.append((test,'suppressed'));self.records.append({'case':test.id(),'status':'Failed','error_type':err[0].__name__,'line':traceback.extract_tb(err[2])[-1].lineno})
    def run_cases(cls,report_name):
     user=cls.user;key=frappe.db.get_value('User',user,'api_key');secret=get_decrypted_password('User',user,'api_secret',raise_exception=False);assert key and secret
     before=http.snapshot();cls.headers={'Host':frappe.local.site,'Authorization':'token '+key+':'+secret}
     try:
      result=SafeResult();unittest.defaultTestLoader.loadTestsFromTestCase(cls).run(result)
     finally:cls.headers={};frappe.db.rollback()
     after=http.snapshot();changed={dt:[k for k,v in before[dt]['field_hashes'].items() if v!=after[dt]['field_hashes'].get(k)] for dt in before if before[dt]!=after[dt]}
     preserved=all(before[dt]['count']==after[dt]['count'] for dt in before) and all(dt=='User' and set(v)<={'last_active'} for dt,v in changed.items())
     report={'tests_run':result.testsRun,'passed':result.wasSuccessful() and preserved,'failed':len(result.failures)+len(result.errors),'results':result.records,'changed_master_fields':changed,'master_business_data_unchanged':preserved,'credentials_reused':True,'raw_errors_suppressed':True}
     write(report_name.removesuffix('.json'),report)
     if not report['passed']:raise AssertionError('A4.8 cases failed; inspect safe private evidence')
     return {'tests_run':result.testsRun,'passed':True}
    with patch.object(reg,'_write',write),patch.object(http,'_run',run_cases):result=reg.run()
    result['cases']={k:reports[k] for k in reports if k.startswith('demo_regression_')};write('result',result)
    for path in root.glob('*.json'):path.chmod(0o600)
    return result
