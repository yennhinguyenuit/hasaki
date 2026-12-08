"""Order-specific shipping snapshots in signed Comments; no shared schema edits."""
import uuid
import frappe
from hasaki_social_inbox import commerce as c,services as s,payments as p


def snapshot(order):
    values=p.records('Shipping',order)
    return values[0] if values else {}


@frappe.whitelist(methods=['POST'])
def save(conversation,order,address,method,note='',version=''):
    values={'shipping_address':str(address or '').strip(),'shipping_method':str(method or '').strip(),'shipping_note':str(note or '').strip()}
    if not values['shipping_address'] or not values['shipping_method']:c.fail('Nhập địa chỉ và phương thức giao hàng')
    if any(len(v)>limit or any(ord(ch)<32 and ch not in '\n\t' for ch in v) for v,limit in zip(values.values(),(1000,100,1000))):c.fail('Thông tin giao hàng quá dài hoặc không hợp lệ')
    with s.inbound_transaction('Facebook'):
        doc,row=p.scope(conversation,order,True);row.check_permission('write')
        if row.status not in ('Pending','Processing'):c.fail('Đơn đã giao hoặc hoàn tất không được sửa địa chỉ tại đây')
        old=snapshot(row.name)
        if old.get('version','')!=version:c.fail('Thông tin đã thay đổi; tải lại đơn trước khi lưu')
        value={**values,'conversation':doc.name,'updated_by':frappe.session.user,'updated_at':str(frappe.utils.now_datetime()),'version':uuid.uuid4().hex}
        p.save_record('Shipping',value['version'],row.name,value)
        return value
