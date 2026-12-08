#!/usr/bin/env python3
"""Source-only Bench installer/updater. Credentials never enter stdout/logs.

--new manages only an isolated Bench it owns. Existing benches require an
existing site and matching/past-managed App source; no site or data replacement.
"""
import argparse,hashlib,json,os,re,shutil,subprocess,sys,time,zipfile
from pathlib import Path

APPS=('hasaki_integration','hasaki_social_inbox')
def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',required=True,type=Path);p.add_argument('--bench',required=True,type=Path);p.add_argument('--site',required=True);p.add_argument('--new',action='store_true');p.add_argument('--build-crm',action='store_true');p.add_argument('--if-needed',action='store_true');a=p.parse_args()
 repo=a.repo.resolve();bench=a.bench.resolve();versions=json.loads((repo/'deployment/versions.json').read_text());site=a.site
 if not re.fullmatch(r'[a-zA-Z0-9_.-]+',site):raise ValueError('Invalid site')
 if a.new and (site=='crm.localhost' or bench.name!='hasaki-bench'):raise ValueError('Isolated setup refuses crm.localhost or an unmanaged Bench path')
 secrets=[v for k,v in os.environ.items() if any(x in k for x in ('PASSWORD','TOKEN','SECRET')) and len(v)>5]
 def safe(text):
  for secret in secrets:text=text.replace(secret,'[REDACTED]')
  return text
 def run(label,args,cwd=None):
  print('[setup] '+label,flush=True);r=subprocess.run([str(x) for x in args],cwd=cwd,text=True,capture_output=True)
  log=bench/'logs/hasaki-setup.log';log.parent.mkdir(parents=True,exist_ok=True)
  with log.open('a',encoding='utf-8') as f:f.write(safe(label+'\n'+r.stdout+'\n'+r.stderr)+'\n')
  log.chmod(0o600)
  if r.returncode:
   print(safe(r.stderr[-1800:]),flush=True);raise RuntimeError(label+' failed; inspect private logs/hasaki-setup.log. No database was reset.')
  return r.stdout
 def command(*args):return ['bench','--site',site,*args]
 for executable in ('bench','git','yarn','node','python3.12','wkhtmltopdf','wkhtmltoimage'):
  if not shutil.which(executable):raise RuntimeError('Missing prerequisite: '+executable)
 marker=bench/'.hasaki-setup.json';state=json.loads(marker.read_text()) if marker.exists() else {}
 installer_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 def source_paths(source):return sorted(str(p.relative_to(source)).replace('\\','/') for p in source.rglob('*') if p.is_file() and not any(x in {'.git','node_modules','__pycache__','dist'} or x.endswith('.egg-info') for x in p.relative_to(source).parts) and not p.name.endswith(('.pyc','.log','.handoff-tmp')))
 if a.new and a.if_needed and state.get('completed') and state.get('site')==site and state.get('installer_hash')==installer_hash:
  managed_file=bench/'.hasaki-managed-source.json';previous=json.loads(managed_file.read_text()) if managed_file.exists() else {}
  current={name+'/'+rel:hashlib.sha256((repo/'apps'/name/rel).read_bytes()).hexdigest() for name in APPS for rel in source_paths(repo/'apps'/name)}
  if current==previous and all((bench/'apps'/key).is_file() and hashlib.sha256((bench/'apps'/key).read_bytes()).hexdigest()==digest for key,digest in current.items()):
   print('[setup] completed source unchanged; start existing isolated services',flush=True);return
 if a.new:
  if state and state.get('site')!=site:raise RuntimeError('Bench belongs to another site')
  if not state and bench.exists() and any(bench.iterdir()):raise RuntimeError('Nonempty unmanaged Bench; refusing to overwrite')
  bench.mkdir(parents=True,exist_ok=True)
  state.setdefault('site',site);state['isolated']=True;marker.write_text(json.dumps(state,indent=2))
  if not (bench/'env/bin/python').exists():
   run('initialize pinned Frappe Bench',['bench','init','--ignore-exist','--python',shutil.which('python3.12'),'--frappe-branch',versions['frappe']['tag'],'--frappe-path',versions['frappe']['repository'],'--skip-assets','--skip-redis-config-generation',bench],cwd=bench.parent)
  common=bench/'sites/common_site_config.json';cfg=json.loads(common.read_text()) if common.exists() else {}
  cfg.update(db_host='db',db_port=3306,redis_cache='redis://redis:6379/0',redis_queue='redis://redis:6379/1',redis_socketio='redis://redis:6379/2',socketio_port=int(os.environ.get('HASAKI_SOCKET_PORT','19000')),webserver_port=8000,serve_default_site=True)
  common.write_text(json.dumps(cfg,indent=2));common.chmod(0o600)
 else:
  if not (bench/'sites'/site/'site_config.json').is_file():raise RuntimeError('Existing mode requires a pre-existing site; it never creates/restores one')
 os.chdir(bench)
 frappe_revision=run('verify Frappe source',['git','-C',bench/'apps/frappe','rev-parse','HEAD']).strip()
 if frappe_revision!=versions['frappe']['commit']:raise RuntimeError('Unsupported Frappe source revision; no automatic core upgrade')
 if run('Frappe core source clean',['git','-C',bench/'apps/frappe','status','--porcelain']).strip():raise RuntimeError('Frappe has local changes; review them before setup')
 if a.new:
  # Resume a failed bench-init dependency download without deleting its env or
  # re-cloning/overwriting core. Both repositories are revision-checked first.
  apps_file=bench/'sites/apps.txt'
  registered=apps_file.read_text().splitlines() if apps_file.exists() else []
  if 'frappe' not in registered:apps_file.write_text('\n'.join(['frappe',*registered])+'\n')
  run('install pinned Frappe Python dependencies',['uv','pip','install','--python',bench/'env/bin/python','-e',bench/'apps/frappe'],bench)
  run('install locked Frappe frontend dependencies',['yarn','--cwd',bench/'apps/frappe','install','--frozen-lockfile','--network-concurrency','2','--network-timeout','300000'],bench)
 if not (bench/'apps/crm').exists():
  if not a.new:raise RuntimeError('Install the pinned CRM first; existing mode will not fetch/replace core')
  run('fetch pinned CRM source',['bench','get-app','--skip-assets','--branch',versions['crm']['tag'],versions['crm']['repository']],bench)
 if run('verify CRM source',['git','-C',bench/'apps/crm','rev-parse','HEAD']).strip()!=versions['crm']['commit']:raise RuntimeError('Unsupported CRM source revision')
 if run('core source clean',['git','-C',bench/'apps/crm','status','--porcelain']).strip():raise RuntimeError('CRM has local changes; review them before setup')
 if a.new:
  # get-app can clone successfully then fail while downloading Node packages.
  # Re-running must install dependencies even when the source directory exists.
  apps_file=bench/'sites/apps.txt';registered=apps_file.read_text().splitlines()
  if 'crm' not in registered:apps_file.write_text('\n'.join(registered+['crm'])+'\n')
  run('install pinned CRM Python dependencies',['uv','pip','install','--python',bench/'env/bin/python','-e',bench/'apps/crm'],bench)
  run('install locked CRM frontend dependencies',['yarn','--cwd',bench/'apps/crm/frontend','install','--frozen-lockfile','--network-concurrency','2','--network-timeout','300000'],bench)
 site_path=bench/'sites'/site;new_site=not (site_path/'site_config.json').exists()
 if new_site:
  if not a.new:raise RuntimeError('Cannot create site in existing mode')
  for key in ('HASAKI_DB_ROOT_PASSWORD','HASAKI_ADMIN_PASSWORD'):
   if not os.environ.get(key) or os.environ[key].startswith('CHANGE_ME'):raise RuntimeError('Missing private config: '+key)
  run('create isolated site',['bench','new-site',site,'--db-host','db','--db-root-password',os.environ['HASAKI_DB_ROOT_PASSWORD'],'--admin-password',os.environ['HASAKI_ADMIN_PASSWORD'],'--mariadb-user-host-login-scope','%'],bench)
  cfg=json.loads((site_path/'site_config.json').read_text());cfg.update(host_name='http://'+site+':'+os.environ.get('HASAKI_HTTP_PORT','18000'),mute_emails=1,developer_mode=0,allow_tests=int(os.environ.get('HASAKI_ALLOW_TESTS','0')),hasaki_handoff_demo_site=int(os.environ.get('HASAKI_DEMO_MASTERS','0')))
  (site_path/'site_config.json').write_text(json.dumps(cfg,indent=2));(site_path/'site_config.json').chmod(0o600)
  (bench/'sites/currentsite.txt').write_text(site+'\n')
 else:run('backup existing site before source sync/migrate',command('backup','--with-files'),bench)
 managed_path=bench/'.hasaki-managed-source.json';managed=json.loads(managed_path.read_text()) if managed_path.exists() else {};next_state={};copied=0
 for name in APPS:
  source=repo/'apps'/name;target=bench/'apps'/name
  paths=source_paths(source)
  for rel in paths:
   src=source/rel;dst=target/rel;key=name+'/'+rel;digest=hashlib.sha256(src.read_bytes()).hexdigest();current=hashlib.sha256(dst.read_bytes()).hexdigest() if dst.is_file() else None
   if current is not None and current!=digest and current!=managed.get(key):raise RuntimeError('Unmanaged/local App edit: '+key+'. Backup/review/merge it; setup does not overwrite it.')
   if current!=digest:dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst);copied+=1
   next_state[key]=digest
  registered=(bench/'sites/apps.txt').read_text().splitlines()
  if name not in registered:(bench/'sites/apps.txt').write_text('\n'.join(registered+[name])+'\n')
 managed_path.write_text(json.dumps(next_state,indent=2))
 run('install Custom App Python dependencies',['uv','pip','install','--python',bench/'env/bin/python','-e',bench/'apps/hasaki_integration','-e',bench/'apps/hasaki_social_inbox'],bench)
 run('install locked Social frontend dependencies',['yarn','--cwd',bench/'apps/hasaki_social_inbox','install','--frozen-lockfile'],bench)
 installed=run('read installed apps',command('list-apps','--format','json'),bench)
 installed=json.loads(installed[installed.find('{'):] if '{' in installed else installed);installed=set(installed.get(site,[]) if isinstance(installed,dict) else installed)
 for name in ('crm',*APPS):
  if name not in installed:run('install missing App '+name,command('install-app',name),bench);installed.add(name)
 demo=a.new and os.environ.get('HASAKI_DEMO_MASTERS')=='1'
 if demo:run('seed isolated synthetic masters',command('execute','hasaki_integration.handoff.bootstrap_demo'),bench)
 if a.new:
  cfg=json.loads((site_path/'site_config.json').read_text())
  for key,envkey in [('hasaki_enable_demo_data','HASAKI_ENABLE_DEMO_DATA'),('hasaki_social_demo_enabled','HASAKI_SOCIAL_DEMO')]:cfg[key]=int(os.environ.get(envkey,'0'))
  if demo:cfg['hasaki_crm02_refactor_enabled']=1
  (site_path/'site_config.json').write_text(json.dumps(cfg,indent=2));(site_path/'site_config.json').chmod(0o600)
 run('migrate installed App schema/patches',command('migrate'),bench)
 if demo and not state.get('crm02_scheduler_initialized'):
  # New Frappe sites start with System Settings.enable_scheduler unset.
  # Enable once only on installer-owned isolated DEMO sites. Later operator
  # pauses/disabled settings and every existing production site are preserved.
  run('enable native scheduler for isolated CRM02 demo',command('enable-scheduler'),bench)
  state['crm02_scheduler_initialized']=True
 if demo:
  run('seed idempotent offline Messenger conversation',command('execute','hasaki_social_inbox.handoff_regression.seed_demo'),bench)
  run('prepare five local CRM02 username practice accounts',command('execute','hasaki_social_inbox.crm02_setup.demo_users'),bench)
  run('apply five-department CRM02 policy',command('execute','hasaki_social_inbox.business_setup.migrate'),bench)
  run('prepare private demo login and CRM links',command('execute','hasaki_social_inbox.demo_setup.ensure'),bench)
  run('prepare six isolated CRM02 scenarios',command('execute','hasaki_social_inbox.crm02_demo.seed'),bench)
  cfg=json.loads((site_path/'site_config.json').read_text())
  for key in ('hasaki_social_sales_led','hasaki_messenger_sales_flow','hasaki_social_payment_simulation'):
   if key not in cfg:run('enable owned DEMO '+key,command('set-config',key,'1'),bench)
  run('prepare independent COD/Banking Messenger leads',command('execute','hasaki_social_inbox.social_flow.seed_demo'),bench)
 run('apply managed Hasaki branding',command('execute','hasaki_social_inbox.branding.apply_all'),bench)
 if a.build_crm or (a.new and not state.get('completed')):run('build native CRM assets',['yarn','--cwd',bench/'apps/crm/frontend','build'],bench)
 if a.new and not state.get('completed'):run('build native Frappe login/Desk assets',['bench','build','--app','frappe'],bench)
 run('build App assets',['bench','build','--app','hasaki_social_inbox'],bench)
 run('clear site cache',command('clear-cache'),bench)
 run('verify setup health/contract',command('execute','hasaki_integration.handoff.health'),bench)
 if a.new:
  (bench/'Procfile').write_text('web: bench serve --port 8000 --noreload\nsocketio: node apps/frappe/socketio.js\nschedule: bench schedule\nworker: bench worker --queue short,default,long\n')
 state.update(completed=True,source_files=len(next_state),source_files_copied=copied,versions=versions,installer_hash=installer_hash);marker.write_text(json.dumps(state,indent=2));print(json.dumps({'setup_complete':True,'site':site,'custom_source_files':len(next_state),'files_copied':copied,'new_site_created':new_site,'core_modified':False,'existing_credentials_rotated':False}),flush=True)

if __name__=='__main__':
 try:main()
 except Exception as error:print('[setup] STOPPED: '+str(error),file=sys.stderr,flush=True);raise SystemExit(1)
