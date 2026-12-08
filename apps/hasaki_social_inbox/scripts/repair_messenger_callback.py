"""Repair an approved one-path Quick Tunnel callback; credentials stay in Docker.

Run only after externally exposing the already restricted gateway was approved.
Does not start tunnels, rotate tokens, change webhook fields or send messages.
"""

from bench_test_env import bench_command,bench_init
import argparse,json,subprocess,sys,textwrap
from pathlib import Path
from urllib.parse import urlsplit


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);parser.add_argument('--approved',action='store_true');args=parser.parse_args()
    url=urlsplit(args.url)
    if not args.approved:parser.error('Single-path Internet exposure approval is required')
    if url.scheme!='https' or not url.hostname or not url.hostname.endswith('.trycloudflare.com') or url.path!='/webhooks/messenger' or url.username or url.password or url.port not in (None,443) or url.query or url.fragment:parser.error('Use the exact one-path HTTPS callback')
    test=subprocess.run([sys.executable,str(Path(__file__).with_name('test_public_messenger_callback.py')),'--approved','--url',args.url,'--challenge','123456789','--meta-auxiliary-fields'],capture_output=True,text=True)
    if test.returncode:raise SystemExit('Public callback preflight failed; Meta subscription unchanged')
    script='''
import os,json,requests,frappe
__BENCH_INIT__
try:
 from hasaki_social_inbox.messenger_settings import private_config
 from hasaki_social_inbox.meta_checks import read_graph,set_callback_url
 cfg=private_config();bearer=cfg['app_id']+'|'+cfg['app_secret'];path=cfg['app_id']+'/subscriptions';url=CALLBACK
 before,status=read_graph(cfg,path,bearer)
 if not status['ok']:raise RuntimeError('Read failed')
 fields=lambda data:{x['name']:x.get('version') for row in data.get('data',[]) if row.get('object')=='page' for x in row.get('fields',[])}
 if any(row.get('callback_url')==url and row.get('active') for row in before.get('data',[]) if row.get('object')=='page'):
  set_callback_url(url);print(json.dumps({'ok':True,'already_current':True,'callback_url':url,'fields_preserved':len(fields(before))}))
 else:
  response=requests.post('https://graph.facebook.com/'+cfg['graph_version']+'/'+path,headers={'Authorization':'Bearer '+bearer},data={'object':'page','callback_url':url,'verify_token':cfg['verify_token']},timeout=(5,25),allow_redirects=False)
  if response.status_code!=200 or response.json().get('success') is not True:raise RuntimeError('Callback update unconfirmed')
  after,status=read_graph(cfg,path,bearer)
  if not status['ok'] or fields(before)!=fields(after) or not any(row.get('callback_url')==url and row.get('active') for row in after.get('data',[]) if row.get('object')=='page'):raise RuntimeError('Readback failed')
  set_callback_url(url);print(json.dumps({'ok':True,'callback_url':url,'fields_preserved':len(fields(after)),'verify_token_rotated':False}))
except Exception as error:print(json.dumps({'ok':False,'error_type':type(error).__name__,'automatic_retry':False}))
finally:frappe.db.rollback();frappe.destroy()
'''.replace('CALLBACK',repr(args.url)).replace('__BENCH_INIT__',bench_init())
    run=subprocess.run(bench_command(),input=script,text=True,capture_output=True)
    try:result=json.loads(run.stdout.strip().splitlines()[-1])
    except (ValueError,IndexError):raise SystemExit('Callback operation unavailable; details suppressed') from None
    print(json.dumps(result))
    if not result.get('ok'):raise SystemExit(1)


if __name__=='__main__':main()
