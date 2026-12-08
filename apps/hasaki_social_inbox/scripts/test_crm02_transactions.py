"""Real MariaDB rollback, two HTTP staff sessions and exact Tracking deltas.

Owned independent DEMO site only. Faults are injected in a local test process,
never exposed through an application endpoint. No Meta, SMTP or bank traffic.
"""
import argparse,subprocess,json,re,uuid,textwrap
from pathlib import Path
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import requests
from bench_test_env import BASE_URL,CONTAINER,BENCH,SITE,bench_init,bench_command
parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);a=parser.parse_args()
if SITE=='crm.localhost':raise RuntimeError('Independent DEMO only')
OUT=a.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
result={'checks':[],'live':False,'fault_injection':True};sessions={}
def check(value,label):
 if not value:raise AssertionError(label)
 result['checks'].append(label);print(label,flush=True)
def private(name):return json.loads(subprocess.check_output(['docker','exec',CONTAINER,'cat',f'{BENCH}/sites/{SITE}/private/{name}'],text=True,encoding='utf8'))
FIXTURE="import frappe,json,uuid,contextlib,io\nfrom pathlib import Path\nfrom unittest.mock import patch\nfrom hasaki_social_inbox import business as x,services as s,workflow as w,commerce as c\nif frappe.local.site=='crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):raise RuntimeError('Independent DEMO only')\nusers=json.loads(Path(frappe.get_site_path('private','crm02_username_logins.json')).read_text())['users']\npeer='audit-atomic-'+uuid.uuid4().hex\nwith s.inbound_transaction('Facebook'):\n r=s.ingest('Facebook','demo-facebook',peer,peer,'audit-initial-'+uuid.uuid4().hex,'Tôi cần tư vấn sản phẩm.',demo=True);x._process_inbound_intake(r['message'])\nconv=r['conversation'];frappe.set_user(users['marketing']);x.accept_intake(conv,uuid.uuid4().hex)\ncounts=lambda:{dt:frappe.db.count(dt) for dt in ('Contact','CRM Deal','HSK Order','HSK Payment')}\nbefore=counts();frappe.set_user(users['cskh'])\ntry:\n with patch.object(w,'_convert_lead',side_effect=RuntimeError('injected_after_contact')):x.qualify(conv,uuid.uuid4().hex,1,1)\n raise AssertionError('Failure was not injected')\nexcept RuntimeError as e:assert str(e)=='injected_after_contact'\ndoc=frappe.get_doc(s.CONVERSATION,conv);assert not doc.customer and not doc.deal and counts()==before\nfrappe.set_user(users['cskh']);x.qualify(conv,uuid.uuid4().hex,1,1);doc.reload();frappe.set_user(users['sales'])\nproduct=frappe.get_list('CRM Product',filters={'disabled':0,'standard_rate':314000},pluck='name',page_length=1)[0]\nitems=[{'product':product,'qty':1}];preview=w.preview_quote(conv,items,1);quote=w.save_quote(conv,items,preview['preview_token'],uuid.uuid4().hex,1)\nbefore=counts();old_status=frappe.db.get_value('CRM Deal',doc.deal,'status')\ntry:\n with patch.object(c,'_create_pending_payment',side_effect=RuntimeError('injected_after_order')):x.confirm_sale(conv,quote['quote'],uuid.uuid4().hex,1,1)\n raise AssertionError('Failure was not injected')\nexcept RuntimeError as e:assert str(e)=='injected_after_order'\nassert counts()==before and frappe.db.get_value('CRM Deal',doc.deal,'status')==old_status\nassert not frappe.db.exists('HSK Order',{'deal':doc.deal})\nvalue={'conversation':conv,'peer':peer,'quote':quote['quote'],'deal':doc.deal,'amount':314000,'atomic_contact_deal':True,'atomic_order_payment':True,'real_db_transactions':True,'failure_injection':True}\np=Path(frappe.get_site_path('private','final-audit-20261202','atomic-fixture.json'));p.write_text(json.dumps(value));p.chmod(0o600)\nprint(json.dumps({k:value[k] for k in ('atomic_contact_deal','atomic_order_payment','real_db_transactions','failure_injection')}))\n"
program=bench_init()+"import contextlib,io\nbuf=io.StringIO()\ntry:\n with contextlib.redirect_stdout(buf),contextlib.redirect_stderr(buf):\n"+textwrap.indent(FIXTURE,'  ')+"\nfinally:frappe.db.rollback();frappe.destroy()\nprint(next((l for l in reversed(buf.getvalue().splitlines()) if l.startswith('{')), '{}'))\n"
# Test fixture explicitly refuses production internally as well as at this CLI.
r=subprocess.run(bench_command(),input=program,text=True,capture_output=True,encoding='utf8',check=True)
meta=json.loads(r.stdout);check(meta['atomic_contact_deal'],'Contact/Deal failure rolls back actual DB transaction');check(meta['atomic_order_payment'],'Order/Payment failure rolls back actual DB transaction')
fixture=private('final-audit-20261202/atomic-fixture.json');conv=fixture['conversation'];quote=fixture['quote'];amount=Decimal(str(fixture['amount']))
creds=private('crm02_demo_logins.json');origin=urlsplit(BASE_URL);BASE=origin._replace(netloc='127.0.0.1:'+str(origin.port)).geturl() if origin.hostname.endswith('.localhost') else BASE_URL
for role in ('sales','warehouse','manager'):
 s=requests.Session();s.trust_env=False;s.headers['Host']=SITE
 response=s.post(BASE+'/api/method/login',data={'usr':creds[role]['username'],'pwd':creds[role]['password']},timeout=30);check(response.status_code==200,'HTTP login '+role)
 html=s.get(BASE+'/crm/',timeout=30).text;match=re.search(r'window\[\x22csrf_token\x22\]\s*=\s*\x22([^\x22]+)',html);assert match
 s.headers['X-Frappe-CSRF-Token']=match.group(1);sessions[role]=s

def rpc(role,method,args=None,read=False):
 full='hasaki_social_inbox.'+method;r=sessions[role].get(BASE+'/api/method/'+full,params=args or {},timeout=60) if read else sessions[role].post(BASE+'/api/method/'+full,json=args or {},timeout=60)
 if r.status_code!=200:raise RuntimeError(method+' HTTP '+str(r.status_code)+' '+str(r.json().get('exc_type')))
 return r.json().get('message')
def metrics():
 now=rpc('manager','workspace.bootstrap',read=True)['server_time'][:10]
 return rpc('manager','tracking.dashboard',{'start_date':now,'end_date':now,'scope':'demo'},True)['current']
def delta(before,after,key):return Decimal(str(after[key]))-Decimal(str(before[key]))
try:
 before=metrics();payload={'conversation':conv,'quote':quote,'identity_confirmed':1,'customer_agreed':1}
 with ThreadPoolExecutor(max_workers=2) as executor:
  futures=[executor.submit(rpc,role,'business.confirm_sale',{**payload,'request_id':uuid.uuid4().hex}) for role in ('sales','manager')];responses=[f.result() for f in futures]
 check(len({r['order'] for r in responses})==1 and sum(not r['duplicate'] for r in responses)==1,'Two distinct staff sessions concurrently create exactly one sale')
 sale=responses[0];order=sale['order'];row=rpc('manager','workspace.order_record',{'order':order},True);check(len(row['payments'])==1,'Concurrent sale has one Pending payment')
 after=metrics();check(delta(before,after,'orders')==1 and delta(before,after,'order_value')==amount and delta(before,after,'outstanding')==amount,'Tracking order +1, value/outstanding +314000 exactly');check(delta(before,after,'cash_received')==0 and delta(before,after,'revenue')==0,'New order adds neither cash nor revenue')
 for method,args,name in [('workflow.download_quote',{'conversation':conv,'quote':quote},'quote.pdf'),('commerce.download_confirmation',{'conversation':conv,'order':order},'order.pdf')]:
  response=sessions['sales'].post(BASE+'/api/method/hasaki_social_inbox.'+method,json=args,timeout=60);check(response.status_code==200 and response.content.startswith(b'%PDF-'),'Actual PDF generated '+method);(OUT/name).write_bytes(response.content)
 rpc('sales','business.confirm_sale',{**payload,'request_id':uuid.uuid4().hex});check(metrics()==after,'Sale retry does not increase any Tracking KPI')
 for action in ('confirm','ship'):rpc('warehouse','business.fulfill',{'order':order,'action':action,'request_id':uuid.uuid4().hex})
 payment=next(p for p in row['payments'] if p['status']=='Pending');half=amount/2
 first={'conversation':conv,'order':order,'payment':payment['name'],'amount':str(half),'method':'COD','transaction_id':'TEST-'+uuid.uuid4().hex,'paid_at':rpc('manager','workspace.bootstrap',read=True)['server_time'],'request_id':uuid.uuid4().hex,'note':'Đối soát giả lập','verified':1}
 rpc('manager','payments.confirm_payment',first);partial=metrics();check(delta(before,partial,'cash_received')==half and delta(before,partial,'outstanding')==half and delta(before,partial,'revenue')==0,'Partial receipt changes cash and remaining, no revenue')
 rpc('warehouse','business.fulfill',{'order':order,'action':'delivery','request_id':uuid.uuid4().hex,'status':'Delivered','note':'Kết quả giao nhận giả lập','confirmed_result':1});row=rpc('manager','workspace.order_record',{'order':order},True);check(row['status']=='Shipping' and row['payment_status']!='Paid','Delivered before full payment cannot complete')
 pending=next(p for p in row['payments'] if p['status']=='Pending');second={**first,'payment':pending['name'],'amount':str(half),'transaction_id':'TEST-'+uuid.uuid4().hex,'request_id':uuid.uuid4().hex};rpc('manager','payments.confirm_payment',second)
 row=rpc('manager','workspace.order_record',{'order':order},True);done=metrics();check(row['status']=='Completed' and row['payment_status']=='Paid','Remaining receipt completes delivered order');check(delta(before,done,'revenue')==amount and delta(before,done,'cash_received')==amount and delta(before,done,'outstanding')==0 and delta(before,done,'completed_orders')==1,'Qualified revenue/cash +314000 exactly, one completed order')
 rpc('manager','payments.confirm_payment',second);check(metrics()==done,'Payment replay does not increase any Tracking KPI')
 result.update(passed=True,order=order,tracking={'before':before,'ordered':after,'partial':partial,'completed':done})
except Exception as e:result.update(passed=False,error=type(e).__name__+': '+str(e)[:300])
finally:
 (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'passed':result.get('passed'),'checks':len(result['checks']),'error':result.get('error')}))
