#!/usr/bin/env python3
"""Explicit install acceptance on TWO brand new isolated test sites.

Refuses existing probe sites; never resets, restores, drops a site, changes
the default site or calls Meta. Failed probe sites and evidence are retained.
"""
import argparse,json,os,re,subprocess
from pathlib import Path

def main():
 p=argparse.ArgumentParser();p.add_argument('--bench',required=True,type=Path);p.add_argument('--prefix',default='hasaki-check');a=p.parse_args();bench=a.bench.resolve()
 marker=bench/'.hasaki-setup.json'
 if not marker.exists() or not json.loads(marker.read_text()).get('isolated') or bench.name!='hasaki-bench':raise RuntimeError('Only an installer-owned isolated Bench is allowed')
 if not re.fullmatch('hasaki-[a-z0-9-]+',a.prefix):raise ValueError('Use a unique hasaki-* probe prefix')
 for key in ('HASAKI_DB_ROOT_PASSWORD','HASAKI_ADMIN_PASSWORD'):
  if not os.environ.get(key):raise RuntimeError('Missing private environment '+key)
 sites=[a.prefix+'-first.localhost',a.prefix+'-late.localhost']
 if any((bench/'sites'/site).exists() for site in sites):raise RuntimeError('Probe site already exists; choose another prefix, never reset it')
 os.chdir(bench);results=[]
 def run(label,args,input_text=None):
  print('[install-path] '+label,flush=True);r=subprocess.run([str(x) for x in args],input=input_text,text=True,capture_output=True)
  log=bench/'sites'/json.loads(marker.read_text())['site']/'private/install-paths.log'
  text=label+'\n'+r.stdout+'\n'+r.stderr+'\n'
  for key,value in os.environ.items():
   if any(word in key for word in ('PASSWORD','TOKEN','SECRET')) and len(value)>5:text=text.replace(value,'[REDACTED]')
  with log.open('a',encoding='utf-8') as f:f.write(text)
  log.chmod(0o600)
  if r.returncode:raise RuntimeError(label+' failed; output suppressed; probe site/data retained')
  return r.stdout
 def command(site,*args):return ['bench','--site',site,*args]
 def measure(site):
  text=run('check counts, patch and hashes',command(site,'execute','hasaki_integration.handoff.install_probe_state'))
  return json.loads(text[text.find('{'):])
 for site in sites:
  first=site==sites[0]
  run('create new isolated probe '+site,['bench','new-site',site,'--db-host','db','--db-root-password',os.environ['HASAKI_DB_ROOT_PASSWORD'],'--admin-password',os.environ['HASAKI_ADMIN_PASSWORD'],'--mariadb-user-host-login-scope','%'])
  config=bench/'sites'/site/'site_config.json';cfg=json.loads(config.read_text());cfg.update(hasaki_handoff_demo_site=1,hasaki_social_demo_enabled=1,allow_tests=1,mute_emails=1);config.write_text(json.dumps(cfg,indent=2));config.chmod(0o600)
  run('install CRM on empty site',command(site,'install-app','crm'))
  # bench execute intentionally blocks methods from an uninstalled App. This
  # installer imports the local source to prepare masters; it never fabricates
  # installed_apps or bypasses an HTTP permission check.
  prepare="import os,frappe\nos.chdir("+repr(str(bench/'sites'))+");frappe.init(site="+repr(site)+");frappe.connect();frappe.set_user('Administrator')\nfrom hasaki_integration.handoff import bootstrap_demo\nbootstrap_demo();frappe.db.commit();frappe.destroy()\n"
  run('prepare synthetic masters from source before App install',[bench/'env/bin/python','-'],prepare)
  if first:run('enable demo before initial App install',command(site,'set-config','hasaki_enable_demo_data','1'))
  run('install Integration for the first time',command(site,'install-app','hasaki_integration'))
  run('install Social for the first time',command(site,'install-app','hasaki_social_inbox'))
  run('first migrate',command(site,'migrate'));before=measure(site)
  if first:
   assert before['orders']==1200 and before['items']==3663 and before['payments']==1200 and before['matches_frozen_dataset']
  else:
   assert before['orders']==before['items']==before['payments']==0 and before['patch_marked']
   run('enable after patch already marked',command(site,'set-config','hasaki_enable_demo_data','1'))
   run('retry through after_migrate hook',command(site,'migrate'))
  seeded=measure(site);assert seeded['orders']==1200 and seeded['items']==3663 and seeded['payments']==1200 and seeded['matches_frozen_dataset']
  run('migrate again',command(site,'migrate'));second=measure(site);assert seeded['hashes']==second['hashes']
  run('independent seeder',command(site,'execute','hasaki_integration.seed_demo_data.seed'));third=measure(site);assert seeded['hashes']==third['hashes']
  results.append({'path':'initial_install_enabled' if first else 'enable_after_marked_patch','passed':True,'counts':[third['orders'],third['items'],third['payments']],'migrate_and_seed_hashes_unchanged':True,'patch_marked':third['patch_marked']})
 output=bench/'sites'/json.loads(marker.read_text())['site']/'private/install-paths.json';output.write_text(json.dumps(results,indent=2));output.chmod(0o600);print(json.dumps({'install_paths':results,'existing_site_restored_or_reset':False,'provider_called':False}))

if __name__=='__main__':
 try:main()
 except Exception as error:print(json.dumps({'passed':False,'error_type':type(error).__name__,'message':str(error),'automatic_reset':False}));raise SystemExit(1)
