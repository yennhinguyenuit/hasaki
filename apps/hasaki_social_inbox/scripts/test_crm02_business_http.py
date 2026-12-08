"""Isolated five-department acceptance. No production defaults or live sends.

Credentials and evidence stay outside source; set HSK_TEST_* using bench_test_env.
Existing completed cases are verified, never reset. Fresh UI/timer proof requires
an unused installer-owned practice site. DEMO financial records are synthetic.
"""
import sys,json,subprocess,time,uuid,os,re
from pathlib import Path
from datetime import datetime,date,timedelta
import requests
from bench_test_env import BASE_URL as BASE,CONTAINER,BENCH,SITE
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args()
if SITE=='crm.localhost' or not SITE.endswith('.localhost'):raise SystemExit('Only an isolated local practice site is accepted')
OUT=args.output.resolve();OUT.mkdir(parents=True,exist_ok=True)
def private(name):return json.loads(subprocess.run(['docker','exec',CONTAINER,'cat',f'{BENCH}/sites/{SITE}/private/{name}'],capture_output=True,text=True,check=True).stdout)
creds=private('crm02_demo_logins.json');cases={r['scenario']:r['conversation'] for r in private(os.environ.get('HSK_TEST_PRACTICE_MANIFEST','crm02_practice_scenarios.json'))['scenarios']};sessions={};result={'checks':[],'failures':[],'provider_calls':0,'timer':'real scheduler; no backdating'};step='startup'
def check(ok,label):
 if not ok:raise AssertionError(label)
 result['checks'].append(label);print(label,flush=True)
def rpc(role,module,method,args=None,deny=False):
 full=module+'.'+method if module.startswith(('frappe','crm.')) else 'hasaki_social_inbox.'+module+'.'+method
 read=method in ('detail','order_record','order_detail','catalog','bootstrap','dashboard','get','get_list','roster','get_settings','search')
 s=sessions[role];r=s.get(BASE+'/api/method/'+full,params={k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in (args or {}).items()},timeout=35) if read else s.post(BASE+'/api/method/'+full,json=args or {},timeout=35)
 try:v=r.json()
 except:raise RuntimeError(full+' invalid JSON '+str(r.status_code))
 if deny:check(r.status_code==403,'Denied '+role+' '+full);return v
 if r.status_code!=200:raise RuntimeError(full+' '+str(r.status_code)+' '+str(v.get('exc_type')))
 return v.get('message')
def detail(role,code):
 value=rpc(role,'workspace','detail',{'conversation':cases[code]})
 if value['conversation']['platform']!='Demo':raise RuntimeError('Refuse non-Demo conversation')
 return value
def stage(code,status,kind='lead'):
 role='sales' if kind=='deal' else 'cskh';d=detail(role,code);row=d['workflow'][kind];reasons=rpc('manager','frappe.client','get_list',{'doctype':'CRM Lost Reason','fields':['name'],'limit_page_length':1});args={'conversation':cases[code],'kind':kind,'status':status,'modified':row['modified'],'version':row['version']}
 if status in ('Unqualified','Lost'):args.update(lost_reason=reasons[0]['name'],lost_notes='Nhu cầu chưa phù hợp; ghi nhận thực hành.')
 return rpc(role,'workflow','set_stage',args)
def wait_phase(code,phases,timeout=160):
 until=time.monotonic()+timeout;last=None
 while time.monotonic()<until:
  d=detail('manager',code);phase=d['crm02']['phase']
  if phase!=last:print(code+' phase '+phase,flush=True);last=phase
  if phase in phases:return d
  time.sleep(3)
 raise TimeoutError(code+' scheduler phase '+str(last))
try:
 probe=requests.Session();probe.trust_env=False;probe.headers['Host']=SITE
 for _ in range(70):
  try:
   if probe.get(BASE+'/api/method/ping',timeout=3).status_code==200:break
  except requests.RequestException:pass
  time.sleep(2)
 for role in ('marketing','cskh','sales','warehouse','manager'):
  s=requests.Session();s.trust_env=False;s.headers['Host']=SITE;c=creds[role]
  r=s.post(BASE+'/api/method/login',data={'usr':c['username'],'pwd':c['password']},timeout=20);check(r.status_code==200,'Login '+role)
  html=s.get(BASE+'/crm/messenger',timeout=25).text
  match=re.search(r'window\[\x22csrf_token\x22\]\s*=\s*\x22([^\x22]+)',html)
  if not match:raise RuntimeError('CSRF boot missing')
  s.headers['X-Frappe-CSRF-Token']=match.group(1);sessions[role]=s
 # Direct APIs, not just hidden buttons.
 step='negative-matrix'
 for role in ('marketing','cskh','sales','warehouse'):
  rpc(role,'tracking','dashboard',{'start_date':str(date.fromisoformat(rpc('manager','workspace','bootstrap')['server_time'][:10])-timedelta(days=1)),'end_date':rpc('manager','workspace','bootstrap')['server_time'][:10],'scope':'demo'},deny=True)
  rpc(role,'messenger_settings','get_settings',deny=True)
 rpc('manager','messenger_settings','get_settings',deny=True)
 happy=detail('manager','KH01');order=happy['orders'][0]['name'];payment=rpc('manager','workspace','order_record',{'order':order})['payments'][0]['name']
 for role in ('marketing','warehouse'):
  for dt,key in [('CRM Deal',happy['conversation']['deal']),('Contact',happy['conversation']['customer']),('HSK Payment',payment)]:rpc(role,'frappe.client','get',{'doctype':dt,'name':key},deny=True)
 rpc('warehouse','workspace','detail',{'conversation':cases['KH01']},deny=True)
 for role in ('cskh','sales','warehouse','marketing'):rpc(role,'business','fulfill' if role!='warehouse' else 'confirm_sale',{'order':order,'action':'delivery','request_id':uuid.uuid4().hex,'conversation':cases['KH01'],'quote':'forbidden','identity_confirmed':1,'customer_agreed':1},deny=True)
 step='no-reply-start';d=detail('cskh','KH02')
 if d['crm02']['phase']=='Consulting':rpc('cskh','api.messenger','send',{'conversation':cases['KH02'],'message_content':'Hasaki xin tư vấn nhu cầu của bạn.','request_id':uuid.uuid4().hex})
 step='KH03';stage('KH03','Nurture');check(detail('cskh','KH03')['workflow']['lead']['status']=='Nurture','KH03 not ready becomes Nurture')
 step='KH04';stage('KH04','Unqualified');check(detail('cskh','KH04')['workflow']['lead']['status']=='Unqualified','KH04 unsuitable records reason without Deal')
 step='KH05';d=detail('manager','KH05')
 if not d['conversation']['deal']:rpc('cskh','business','qualify',{'conversation':cases['KH05'],'request_id':uuid.uuid4().hex,'identity_confirmed':1,'needs_confirmed':1})
 if detail('sales','KH05')['workflow']['deal']['status']!='Lost':
  catalog=rpc('sales','workspace','catalog',{'conversation':cases['KH05']});
  for qty in (1,2):
   items=[{'product':catalog[0]['name'],'qty':qty}];preview=rpc('sales','workflow','preview_quote',{'conversation':cases['KH05'],'items':items,'identity_confirmed':1});rpc('sales','workflow','save_quote',{'conversation':cases['KH05'],'items':items,'preview_token':preview['preview_token'],'request_id':uuid.uuid4().hex,'identity_confirmed':1})
  check(len(detail('sales','KH05')['workflow']['quotes'])>=2,'Quotation revisions preserved')
  stage('KH05','Lost','deal')
 else:result['reused_terminal_KH05']=True
 check(detail('sales','KH05')['workflow']['deal']['status']=='Lost','KH05 quote refusal remains Lost with reason')
 step='KH06';d=detail('manager','KH06')
 if not d['conversation']['deal']:rpc('cskh','business','qualify',{'conversation':cases['KH06'],'request_id':uuid.uuid4().hex,'identity_confirmed':1,'needs_confirmed':1})
 d=detail('sales','KH06')
 if not d['orders']:
  catalog=rpc('sales','workspace','catalog',{'conversation':cases['KH06']});items=[{'product':catalog[0]['name'],'qty':1}];preview=rpc('sales','workflow','preview_quote',{'conversation':cases['KH06'],'items':items,'identity_confirmed':1});quote=rpc('sales','workflow','save_quote',{'conversation':cases['KH06'],'items':items,'preview_token':preview['preview_token'],'request_id':uuid.uuid4().hex,'identity_confirmed':1});sale=rpc('sales','business','confirm_sale',{'conversation':cases['KH06'],'quote':quote['quote'],'request_id':uuid.uuid4().hex,'identity_confirmed':1,'customer_agreed':1});row=rpc('manager','workspace','order_record',{'order':sale['order']})
 else:row=rpc('manager','workspace','order_record',{'order':d['orders'][0]['name']})
 if row['status']=='Pending':rpc('warehouse','business','fulfill',{'order':row['name'],'action':'confirm','request_id':uuid.uuid4().hex})
 if row['status'] in ('Pending','Processing'):rpc('warehouse','business','fulfill',{'order':row['name'],'action':'ship','request_id':uuid.uuid4().hex})
 row=rpc('manager','workspace','order_record',{'order':row['name']})
 if float(row['paid_total'])==0:rpc('manager','payments','confirm_payment',{'conversation':cases['KH06'],'order':row['name'],'payment':row['payments'][0]['name'],'amount':str(float(row['grand_total'])/2),'method':'COD','transaction_id':'TEST-'+uuid.uuid4().hex,'paid_at':rpc('manager','workspace','bootstrap')['server_time'],'request_id':uuid.uuid4().hex,'verified':1,'note':'Đối soát một phần giả lập'})
 rpc('warehouse','business','fulfill',{'order':row['name'],'action':'delivery','status':'Failed','note':'Giao nhận giả lập không thành công.','confirmed_result':1,'request_id':uuid.uuid4().hex})
 row=rpc('manager','workspace','order_record',{'order':row['name']});check(row['status']=='Shipping' and row['payment_status']!='Paid' and float(row['outstanding_total'])>0,'KH06 partial payment and failed delivery cannot complete')
 result['timer_reused_existing']=detail('manager','KH02')['crm02']['phase']=='Nurture'
 step='real-followup';d=wait_phase('KH02',{'Follow-up Due','Nurture'})
 if d['crm02']['phase']=='Follow-up Due':
  rpc('cskh','api.messenger','send',{'conversation':cases['KH02'],'message_content':'Hasaki xin liên hệ lại về nhu cầu tư vấn của bạn.','request_id':uuid.uuid4().hex});d=wait_phase('KH02',{'Nurture'})
 check(d['workflow']['lead']['status']=='Nurture' and d['crm02']['followups']==1,'KH02 actual scheduler exhausts one followup then Nurture')
 report=rpc('manager','tracking','dashboard',{'start_date':str(date.fromisoformat(rpc('manager','workspace','bootstrap')['server_time'][:10])-timedelta(days=1)),'end_date':rpc('manager','workspace','bootstrap')['server_time'][:10],'scope':'demo'});check(float(report['current']['cash_received'])>=314000,'Tracking shows cash independently from revenue');result['completed']=True
except Exception as e:result['failed_step']=step;result['failure']=type(e).__name__+': '+str(e)[:500]
finally:
 (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True),flush=True)
