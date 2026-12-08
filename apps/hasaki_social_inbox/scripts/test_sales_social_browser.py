"""Read-only browser/HTTP acceptance for opted-in Sales/Marketing split.

No provider sends. Private site login manifest and screenshots stay outside Git.
Use HSK_TEST_* for the actual target and --allow-live-site for an authorized site.
"""
import argparse,json,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from bench_test_env import BASE_URL as BASE,CONTAINER,BENCH,SITE
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--conversation',required=True);p.add_argument('--allow-live-site',action='store_true');p.add_argument('--browser');a=p.parse_args()
if SITE=='crm.localhost' and not a.allow_live_site:raise RuntimeError('Explicit live-site opt-in required')
out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
creds=json.loads(subprocess.check_output(['docker','exec',CONTAINER,'cat',f'{BENCH}/sites/{SITE}/private/crm02_demo_logins.json'],text=True,encoding='utf8'))
result={'checks':[],'page_errors':[],'provider_sends':0}
def check(value,label):
 if not value:raise AssertionError(label)
 result['checks'].append(label)
def rpc(page,method,args):
 return page.evaluate("""async ({method,args})=>{const r=await fetch('/api/method/hasaki_social_inbox.'+method+'?'+new URLSearchParams(args));const v=await r.json();return {status:r.status,value:v.message};}""",{'method':method,'args':args})
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,**({'executable_path':a.browser} if a.browser else {}))
 try:
  for role in ('sales','marketing'):
   ctx=browser.new_context(viewport={'width':1440,'height':1000});page=ctx.new_page();page.set_default_timeout(30000)
   page.on('pageerror',lambda e:result['page_errors'].append(type(e).__name__))
   page.goto(BASE+'/login',wait_until='networkidle');page.locator('#login_email').fill(creds[role]['username']);page.locator('#login_password').fill(creds[role]['password']);page.locator('.for-login .btn-login').click();page.wait_for_url('**/crm/**')
   page.goto(BASE+'/crm/messenger?conversation='+a.conversation,wait_until='networkidle');page.wait_for_function('document.documentElement.dataset.hasakiBridge==="ready"')
   check(page.evaluate('window.hasaki_social_responsibilities.enabled'),role+' receives server role projection')
   nav=page.locator('.hsk-sidebar-social')
   if role=='sales':
    page.locator('.hsk-messenger-page').wait_for();page.wait_for_timeout(1200)
    check('/messenger' in page.url,'Sale opens Messenger')
    check(nav.get_by_text('Messenger',exact=True).count()==1,'Sale Messenger navigation')
    check(nav.get_by_text('Tracking',exact=True).count()==0,'Sale has no Marketing navigation')
    detail=rpc(page,'workspace.detail',{'conversation':a.conversation});check(detail['status']==200 and detail['value']['can_write'],'Sale can compose in authorized conversation')
    check(page.locator('textarea').count()>0,'Sale composer rendered')
    page.screenshot(path=str(out/'sale-messenger.png'),full_page=True)
    page.goto(BASE+'/crm/social-tracking',wait_until='networkidle');page.wait_for_function('document.documentElement.dataset.hasakiBridge==="ready"');check('/messenger' in page.url,'Sale direct Tracking URL redirects')
   else:
    page.locator('.hsk-tracking-page .hsk-kpi').first.wait_for()
    check('/social-tracking' in page.url,'Marketing direct Messenger URL redirects to Tracking')
    check(nav.get_by_text('Messenger',exact=True).count()==0,'Marketing has no Messenger navigation')
    check(nav.get_by_text('Tracking',exact=True).count()==1,'Marketing Tracking navigation')
    check(rpc(page,'workspace.detail',{'conversation':a.conversation})['status']==403,'Marketing cannot read conversation API')
    check(page.locator('.hsk-cash-card:visible').count()==0,'Marketing does not receive financial panels')
    check(page.locator('.hsk-recent-conversation:visible').count()==0,'Marketing has no chat preview content')
    check(page.locator('.hsk-inline-error:visible').count()==0,'Tracking loaded without errors')
    if not page.evaluate('window.hasaki_social_responsibilities.demo_enabled'):
     check(page.locator('option[value=demo]').count()==0,'Disabled Demo source absent from Tracking filters')
    page.screenshot(path=str(out/'marketing-tracking.png'),full_page=True)
   ctx.close()
  check(not result['page_errors'],'No browser JavaScript errors')
 finally:
  browser.close();(out/'browser-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'passed':len(result['checks']),'page_errors':len(result['page_errors']),'provider_sends':0}))
