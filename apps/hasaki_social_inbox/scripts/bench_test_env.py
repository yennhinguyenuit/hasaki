"""Portable browser-test transport. Values describe the caller's OWN Bench."""
import os,re
from urllib.parse import urlsplit
SITE=os.environ.get('HSK_TEST_SITE')
CONTAINER=os.environ.get('HSK_TEST_CONTAINER')
BENCH=os.environ.get('HSK_TEST_BENCH')
BASE_URL=os.environ.get('HSK_TEST_BASE_URL','').rstrip('/')
if not all((SITE,CONTAINER,BENCH,BASE_URL)):raise ValueError('Set HSK_TEST_SITE, HSK_TEST_CONTAINER, HSK_TEST_BENCH and HSK_TEST_BASE_URL for your own Bench; no production defaults are used')
if not BENCH.startswith('/') or BENCH=='/':raise ValueError('Use the actual absolute Linux Bench path')
if not re.fullmatch(r'[a-zA-Z0-9_.-]+',SITE) or not re.fullmatch(r'[a-zA-Z0-9_.-]+',CONTAINER):raise ValueError('Invalid test site/container')
url=urlsplit(BASE_URL)
if url.scheme not in ('http','https') or not url.hostname or url.username or url.password or url.query or url.fragment or url.path:raise ValueError('Use a plain own-site test origin without credentials')
def bench_command():return ['docker','exec','-i','-w',BENCH,CONTAINER,'env/bin/python','-']
def bench_init():return "import os,json,frappe\nos.chdir("+repr(BENCH+'/sites')+");frappe.init(site="+repr(SITE)+");frappe.connect();frappe.set_user('Administrator')\n"

def open_crm(page,url,**kwargs):
 """Complete the native optional welcome flow as a new demo-site user would."""
 page.goto(url,**kwargs)
 if '/crm/setup' in page.url:
  # No database flag injection: exercise CRM's supported Skip setup UI.
  page.get_by_role('button',name='Skip setup',exact=True).click()
  page.get_by_role('dialog').get_by_role('button',name='Skip setup',exact=True).click()
  page.wait_for_url(lambda value:'/crm/setup' not in value)
  page.goto(url,**kwargs)
