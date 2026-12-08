"""Idempotent isolated practice conversations, never a reset of real records."""
import frappe
import re
from hasaki_social_inbox import business as x, business_policy as p,services as s

def prepare(batch=''):
    if batch and not re.fullmatch(r'[a-z0-9-]{1,32}',batch):frappe.throw('Mã lượt thực hành không hợp lệ.')
    if frappe.session.user!='Administrator' or frappe.local.site=='crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site') or not p.enabled():
        frappe.throw('Chỉ chuẩn bị hồ sơ trên site thực hành độc lập đã được quản trị viên bật.')
    result=[]
    for number in range(1,7):
        code='KH%02d'%number;peer='crm02-business-practice-'+(batch+'-' if batch else '')+code
        with s.inbound_transaction('Facebook'):
            row=s.ingest('Facebook','demo-facebook',peer,peer,'practice-initial-'+(batch+'-' if batch else '')+code,'Chào Hasaki, tôi cần tư vấn sản phẩm.',demo=True)
            x._process_inbound_intake(row['message'])
            result.append({'scenario':code,'conversation':row['conversation'],'created':row['created']})
    value={'scenarios':result,'real_provider_called':False,'reset_existing_records':False}
    from pathlib import Path
    from hasaki_social_inbox.crm02_setup import _write_private_json
    path=Path(frappe.get_site_path('private','crm02_practice_scenarios'+('-'+batch if batch else '')+'.json'))
    frappe.db.after_commit.add(lambda:_write_private_json(path,value))
    return value
