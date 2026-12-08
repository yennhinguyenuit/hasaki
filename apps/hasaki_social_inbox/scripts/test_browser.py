import sys,os,json,subprocess,uuid
from pathlib import Path
import argparse,tempfile
from bench_test_env import BASE_URL,SITE,CONTAINER,bench_init,bench_command
if SITE=='crm.localhost':raise RuntimeError('Legacy fixture UI tests require an independent DEMO site')
parser=argparse.ArgumentParser(description="Local Social Inbox UI suite; creates and removes an ephemeral test session")
parser.add_argument('--base',default=BASE_URL)
parser.add_argument('--site',default=SITE)
parser.add_argument('--container',default=CONTAINER)
parser.add_argument('--user',default='tuvan@hasaki.example')
parser.add_argument('--browser',help='Optional Chromium executable; otherwise Playwright default')
parser.add_argument('--output',default=str(Path(tempfile.gettempdir())/'hasaki-social-ui-tests'))
args=parser.parse_args()
if (args.base,args.site,args.container)!=(BASE_URL,SITE,CONTAINER):parser.error('Set consistent HSK_TEST_* instead of overriding one transport field')
OUTPUT=Path(args.output);OUTPUT.mkdir(parents=True,exist_ok=True)
from playwright.sync_api import sync_playwright

def docker_python(code):
    init=bench_init()
    end="\nfrappe.db.rollback();frappe.destroy()\n"
    p=subprocess.run(bench_command(),input=init+code+end,text=True,capture_output=True,check=True)
    return p.stdout

token=json.loads(docker_python('''
from unittest.mock import patch
from types import SimpleNamespace
from frappe.sessions import Session, get_expiry_period
u=TEST_USER
frappe.local.request=SimpleNamespace(cookies={})
frappe.local.request_ip='127.0.0.1'
def start_test_session(self, session_end=None, audit_user=None):
 self.sid=frappe.generate_hash()
 self.data.user=self.user;self.data.sid=self.sid
 self.data.data.update({'user':self.user,'session_ip':'127.0.0.1','last_updated':frappe.utils.now(),'creation':frappe.utils.now(),'session_expiry':get_expiry_period(),'full_name':'Social Inbox Test','user_type':'System User'})
 self.insert_session_record()
with patch.object(Session,'start',start_test_session):
 session=Session(user=u,resume=False,user_type='System User')
frappe.db.commit()
print(json.dumps({'sid':session.sid}))
'''.replace('TEST_USER',repr(args.user))))
marker='browser-social-'+uuid.uuid4().hex[:12]
cases=[]
errors=[]
base=args.base
try:
    with sync_playwright() as pw:
        exe=Path(args.browser) if args.browser else None
        browser=pw.chromium.launch(headless=True,**({'executable_path':str(exe)} if exe else {}))
        context=browser.new_context(viewport={'width':1360,'height':960})
        # Ephemeral test session only; no password or User login fields changed.
        context.add_cookies([{'name':'sid','value':token['sid'],'url':base,'httpOnly':True},
            {'name':'user_id','value':args.user,'url':base}])
        page=context.new_page();page.set_default_timeout(20000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        for route,title,body in [('hasaki-messenger','Messenger','Facebook synthetic incoming')]:
            page.goto(base+'/'+route,wait_until='networkidle')
            try:
                page.get_by_role('heading',name=title,exact=True).wait_for()
            except Exception:
                page.screenshot(path=str(OUTPUT/'ui_failure.png'),full_page=True)
                print('UI_DIAGNOSTIC',page.url,page.title(),errors)
                raise
            page.get_by_text('DEMO · Tin nhắn mô phỏng',exact=False).wait_for()
            cases.append(title+' page render and Demo banner')
            page.get_by_text('Nhận tin mô phỏng',exact=True).click()
            page.get_by_label('Mã khách demo').fill(marker)
            page.get_by_label('Nội dung',exact=True).fill(body)
            page.get_by_role('button',name='Nhận tin Demo',exact=True).click()
            page.get_by_role('heading',name=marker,exact=False).wait_for()
            page.get_by_text(body,exact=True).wait_for()
            cases.append(title+' receive simulated message')
            reply=title+' synthetic reply'
            page.get_by_label('Tin trả lời').fill(reply)
            page.get_by_role('button',name='Gửi mô phỏng',exact=True).click()
            page.get_by_text(reply,exact=True).wait_for()
            cases.append(title+' send simulated reply')
            page.locator('article select').first.select_option('Pending')
            page.get_by_role('button',name='Lưu',exact=True).click()
            page.get_by_text('Đã cập nhật hội thoại.',exact=True).wait_for()
            cases.append(title+' update status')
            assert page.get_by_label('User được phân công (ID)').count()==0
            cases.append(title+' staff assignment control hidden')
            if title=='Zalo OA':
                assert page.get_by_text('Facebook synthetic incoming',exact=True).count()==0
                assert page.get_by_text('Messenger synthetic reply',exact=True).count()==0
                cases.append('UI platform isolation')
            page.screenshot(path=str(OUTPUT/(route+'.png')),full_page=True)
        page.goto(base+'/crm',wait_until='commit')
        page.locator('#hasaki-social-launcher').get_by_role('link',name='Messenger',exact=True).wait_for()
        assert page.locator('#hasaki-social-launcher').get_by_role('link',name='Zalo OA',exact=True).count()==0
        cases.append('CRM launcher offers Messenger only')
        assert not errors,errors
        browser.close()
finally:
    # Names were generated by this test, not user-provided filters.
    cleanup='''
from hasaki_social_inbox.services import CONVERSATION,MESSAGE
marker=MARKER
cs=frappe.get_all(CONVERSATION,filters={'external_user_id':marker},pluck='name')
for c in cs:
 for m in frappe.get_all(MESSAGE,filters={'conversation':c},pluck='name'):
  frappe.delete_doc(MESSAGE,m,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
 frappe.delete_doc(CONVERSATION,c,ignore_permissions=True,ignore_on_trash=True,delete_permanently=True,for_reload=True)
frappe.db.commit()
print('UI_TEST_CLEANUP',len(cs))
frappe.db.delete('Sessions',{'sid':TEST_SID})
frappe.cache.hdel('session',TEST_SID)
frappe.cache.hdel('last_db_session_update',TEST_SID)
frappe.db.commit()
'''.replace('MARKER',repr(marker)).replace('TEST_SID',repr(token['sid']))
    print(docker_python(cleanup).strip())
    result={'passed':len(cases),'cases':cases,'javascript_errors':errors}
    (OUTPUT/'browser_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
