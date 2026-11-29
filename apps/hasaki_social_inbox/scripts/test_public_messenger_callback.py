"""Run ONLY after approval to publish the single-path Quick Tunnel."""

from bench_test_env import bench_command,bench_init
import argparse,http.client,json,secrets,ssl,subprocess
from pathlib import Path
from urllib.parse import urlsplit,urlencode

parser=argparse.ArgumentParser(description="Verify approved HTTPS Messenger callback without printing secrets")
parser.add_argument('--url',required=True)
parser.add_argument('--approved',action='store_true',help='Only pass after explicit user approval to open Internet access')
parser.add_argument('--output',type=Path)
parser.add_argument('--challenge',help='Exact challenge for diagnostic verification')
parser.add_argument('--meta-auxiliary-fields',action='store_true',help='Exercise the observed six-field Meta query shape using synthetic auxiliary values')
args=parser.parse_args()
if not args.approved:parser.error('Explicit publication approval is required before this network test')
url=urlsplit(args.url)
if url.scheme!='https' or not url.hostname or not url.hostname.endswith('.trycloudflare.com') or url.username or url.password or url.port not in (None,443) or url.path!='/webhooks/messenger' or url.query or url.fragment:
 parser.error('Use the generated HTTPS trycloudflare.com callback with exactly /webhooks/messenger')

code="""
import os,json,hmac,hashlib,frappe
__BENCH_INIT__
try:
 from hasaki_social_inbox.adapters import config
 cfg=config('Facebook');body=b'{"object":"page","entry":[]}'
 signature='sha256='+hmac.new(cfg['app_secret'].encode(),body,hashlib.sha256).hexdigest() if cfg.get('app_secret') and cfg.get('account_id') and cfg.get('enabled') else None
 print(json.dumps({'verify':cfg.get('verify_token'),'signature':signature}))
finally:frappe.db.rollback();frappe.destroy()
"""
code=code.replace('__BENCH_INIT__',bench_init())
run=subprocess.run(bench_command(),input=code,text=True,capture_output=True)
if run.returncode:raise SystemExit('Cannot read local verification configuration; no credential output')
cfg=json.loads(run.stdout)
if not cfg.get('verify'):raise SystemExit('Verify Token is not configured')

def request(path,method='GET',body=None,headers=None):
 conn=http.client.HTTPSConnection(url.hostname,443,timeout=20,context=ssl.create_default_context())
 try:
  conn.request(method,path,body=body,headers=headers or {})
  r=conn.getresponse();return r.status,r.read(262145),r.getheader('Content-Type','')
 finally:conn.close()

cases=[];not_tested=[]
try:
 challenge=args.challenge if args.challenge is not None else '000'+secrets.token_hex(12)
 if not challenge or len(challenge)>512:raise ValueError('Invalid challenge')
 path=url.path+'?'+urlencode({'hub.mode':'subscribe','hub.verify_token':cfg['verify'],'hub.challenge':challenge})
 if args.meta_auxiliary_fields:path+='&aux_one=synthetic&aux_two=synthetic&aux_three=synthetic'
 status,body,kind=request(path)
 if status!=200 or body!=challenge.encode() or not kind.startswith('text/plain'):raise ValueError('HTTPS exact challenge validation failed')
 cases.append('external HTTPS exact challenge with real Verify Token')
 path=url.path+'?'+urlencode({'hub.mode':'subscribe','hub.verify_token':'invalid-synthetic-token','hub.challenge':'123'})
 if request(path)[0]!=403:raise ValueError('Wrong token not rejected')
 cases.append('external wrong token denied')
 for path in ('/','/crm','/app','/hasaki-messenger-settings','/api/resource/User','/api/method/hasaki_social_inbox.messenger_settings.get_settings','/private/site_config.json','/assets/frappe','/webhooks/zalo'):
  if request(path)[0]!=404:raise ValueError('Public path isolation check failed')
 cases.append('external CRM/settings/API/private/assets/Zalo paths denied')
 raw=b'{"object":"page","entry":[]}'
 if request(url.path,'POST',raw,{'Content-Type':'application/json'})[0]!=403:raise ValueError('Unsigned POST not rejected')
 cases.append('external unsigned POST denied')
 if cfg.get('signature'):
  status,body,_=request(url.path,'POST',raw,{'Content-Type':'application/json','X-Hub-Signature-256':cfg['signature']})
  if status!=200 or body!=b'EVENT_RECEIVED':raise ValueError('Signed empty webhook rejected')
  cases.append('external signed POST accepted without creating any message')
  if request(url.path,'POST',raw+b' ',{'Content-Type':'application/json','X-Hub-Signature-256':cfg['signature']})[0]!=403:raise ValueError('Tampered signed body not rejected')
  cases.append('external modified body rejected')
 else:not_tested.append('external signed POST with real App Secret: enter Page ID/App Secret in Settings first')
except Exception as error:
 # Never emit a request URL/query, header, credential or exception representation.
 print(json.dumps({'passed':False,'completed_cases':len(cases),'error_type':type(error).__name__}))
 raise SystemExit(1) from None
result={'passed':True,'callback_url':args.url,'cases':cases,'not_tested':not_tested,'real_message_sent':False,'challenge_http_status':200,'challenge_response_exact':True,'challenge_value':args.challenge,'redirect_followed':False,'six_field_meta_shape_tested':args.meta_auxiliary_fields}
if args.output:
 args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
