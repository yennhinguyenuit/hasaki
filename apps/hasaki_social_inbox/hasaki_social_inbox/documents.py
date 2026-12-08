"""Private, immutable Hasaki commerce artifacts. No remote renderer requests."""
import base64
import hashlib
import io
import subprocess
from decimal import Decimal
from html import escape
from pathlib import Path

import frappe
from frappe.utils import format_datetime, now_datetime
from hasaki_social_inbox import commerce as c, crm02 as b, services as s


def money(value):
    return format(Decimal(str(value or 0)), ',.0f').replace(',', '.') + 'đ'


def image_data(url):
    """Only existing local File content; never fetch customer-supplied URLs."""
    if not isinstance(url, str) or not url.startswith(('/files/', '/private/files/')):
        return ''
    name = frappe.db.get_value('File', {'file_url': url}, 'name')
    try:
        if name:data = frappe.get_doc('File', name).get_content()
        elif url.startswith('/files/'):
            # Product master import also supports existing public assets without
            # a File row. Resolve strictly within this site's public/files.
            base=Path(frappe.get_site_path('public','files')).resolve()
            path=(base/url[len('/files/'):]).resolve()
            if not path.is_relative_to(base) or not path.is_file() or path.stat().st_size>10*1024*1024:return ''
            data=path.read_bytes()
        else:return ''
    except OSError:return ''
    if isinstance(data, str) or len(data) > 10 * 1024 * 1024:
        return ''
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > 24_000_000:
                return ''
            thumb = ImageOps.exif_transpose(source).convert('RGB')
            thumb.thumbnail((320, 320))
            output = io.BytesIO(); thumb.save(output, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()
    except (ValueError, OSError, Image.DecompressionBombError):
        return ''


def snapshot_items(rows):
    result = []
    for row in rows:
        value = dict(row)
        url = frappe.db.get_value('CRM Product', value['product'], 'image')
        value['image_data'] = image_data(url)
        result.append(value)
    return result


def html(value):
    def e(x): return escape(str(x or ''), quote=True)
    logo = Path(frappe.get_app_path('hasaki_social_inbox', 'public', 'branding', 'hasaki-wordmark.png'))
    brand = '<div style="display:inline-block;background:#176d50;padding:18px 22px;border-radius:10px"><img class="logo" src="data:image/png;base64,' + base64.b64encode(logo.read_bytes()).decode() + '"></div>'
    lines = []
    for row in value['items']:
        image = '<img src="' + row['image_data'] + '">' if row.get('image_data') else '<span class="muted">Chưa có ảnh</span>'
        lines.append('<tr><td class="picture">' + image + '</td><td class="product"><b>' + e(row['product_name']) + '</b><small>' + e(row['sku']) + '</small></td><td>' + e(row['qty']) + '</td><td>' + money(row['unit_price']) + '</td><td>' + money(row.get('discount_amount')) + '</td><td><b>' + money(row['line_total']) + '</b></td></tr>')
    pairs = [('Mã chứng từ', value['code']), ('Ngày lập', value['date']), ('Khách hàng', value['customer_name'])]
    pairs += [(key, val) for key, val in value.get('details', []) if val]
    meta = ''.join('<p><span>' + e(key) + '</span><b>' + e(val) + '</b></p>' for key, val in pairs)
    payments = ''.join('<p class="payment">' + e(row) + '</p>' for row in value.get('payments', []))
    quotation = value['title']=='BÁO GIÁ SẢN PHẨM'
    warning = '<p class="warning">GIAO DỊCH THỰC HÀNH — Không giao hàng hoặc thu tiền thật. QR TEST không dùng để chuyển khoản.</p>' if value.get('is_test') and not quotation else ''
    footer = '' if quotation else '<p class="footer">HASAKI · Chứng từ nội bộ, không phải hóa đơn VAT hoặc hóa đơn điện tử.<br>Cảm ơn quý khách đã tin tưởng Hasaki.</p>'
    notes = '<div class="notes">' + e(value['notes']) + '</div>' if value.get('notes') else ''
    return '''<!doctype html><html lang="vi"><head><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;background:#fff;color:#173a30;font-family:'DejaVu Sans',sans-serif;font-size:18px}
    .sheet{width:1080px;padding:46px 42px;border-top:12px solid #176d50}.logo{width:230px;max-height:80px;object-fit:contain}
    .strap{color:#648376;font-size:15px;margin:8px 0 28px}h1{font-size:30px;line-height:1.4;color:#176d50;margin:8px 0 24px}
    .meta{background:#f0f7f2;border:1px solid #d8e7dc;border-radius:12px;padding:14px 20px;margin-bottom:26px}
    .meta p{margin:8px 0;line-height:1.5;overflow-wrap:break-word}.meta span{display:inline-block;width:190px;color:#61786c}.meta b{font-weight:500}
    table{width:100%;border-collapse:collapse;table-layout:fixed}th{background:#176d50;color:white;text-align:left;font-size:15px;padding:14px 8px}
    td{padding:17px 8px;border-bottom:1px solid #dfebe3;vertical-align:middle;font-size:16px;word-wrap:break-word}tr{page-break-inside:avoid}
    .picture{width:96px}.picture img{width:80px;height:100px;object-fit:contain}.product{width:345px}.product b{font-size:17px;line-height:1.6}.product small{display:block;color:#74877d;margin-top:8px}
    .totals{margin-top:22px;margin-left:42%;line-height:1.7}.totals p{margin:6px 0}.totals b{float:right}.total{background:#e7f5e9;color:#125d3e;border-radius:10px;padding:16px;font-size:23px}
    .payment{font-size:15px;line-height:1.6;word-wrap:break-word}.notes{border-top:1px solid #dce8df;margin-top:30px;padding-top:18px;line-height:1.7;font-size:16px;white-space:pre-wrap}
    .warning{padding:14px;border:1px solid #dcbb68;background:#fffaea;color:#765715;font-size:15px;line-height:1.7}.footer{font-size:14px;color:#6c8075;margin-top:24px;line-height:1.7}.muted{font-size:12px;color:#728278}
    @media print{.sheet{width:auto;padding:24px}body{font-size:12px}table{font-size:11px}.product{width:auto}.picture{width:60px}.picture img{width:48px;height:64px}td,.product b{font-size:11px}th{font-size:10px}.totals{margin-left:35%}h1{font-size:23px}}
    </style></head><body><div class="sheet">''' + brand + '<p class="strap">MỸ PHẨM CHÍNH HÃNG · TƯ VẤN TẬN TÂM</p><h1>' + e(value['title']) + '</h1><div class="meta">' + meta + '</div><table><colgroup><col style="width:96px"><col style="width:330px"><col style="width:55px"><col style="width:140px"><col style="width:130px"><col></colgroup><thead><tr><th>Hình ảnh</th><th>Sản phẩm</th><th>SL</th><th>Đơn giá</th><th>Giảm giá</th><th>Thành tiền</th></tr></thead><tbody>' + ''.join(lines) + '</tbody></table><div class="totals"><p>Tiền sản phẩm <b>' + money(value['subtotal']) + '</b></p><p>Giảm giá <b>' + money(value.get('discount_total')) + '</b></p><p>Phí giao hàng <b>' + money(value['shipping_total']) + '</b></p><p class="total">Tổng thanh toán <b>' + money(value['grand_total']) + '</b></p></div>' + payments + notes + warning + footer + '</div></body></html>'


def render(value, extension):
    page = html(value)
    if extension == 'pdf':
        from frappe.utils.pdf import get_pdf
        data = get_pdf(page, options={'disable-local-file-access': '', 'disable-javascript': '', 'encoding': 'UTF-8', 'page-size': 'A4'})
        if not data.startswith(b'%PDF-'): c.fail('Không tạo được PDF.')
    elif extension == 'png':
        command = ['wkhtmltoimage', '--quiet', '--disable-javascript', '--disable-local-file-access', '--encoding', 'UTF-8', '--width', '1080', '--format', 'png', '-', '-']
        result = subprocess.run(command, input=page.encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45, check=False)
        data = result.stdout
        if result.returncode or not data.startswith(b'\x89PNG'): c.fail('Không tạo được ảnh chứng từ.')
        # Lossless optimize; wkhtmltoimage otherwise exceeds Messenger's 10MB limit.
        from PIL import Image
        image = Image.open(io.BytesIO(data)).convert('RGB'); output = io.BytesIO(); image.save(output, 'PNG', optimize=True); data = output.getvalue()
    else: c.fail('Định dạng chứng từ không hợp lệ.')
    if len(data) > 10 * 1024 * 1024: c.fail('Chứng từ vượt quá 10 MB; chia nhỏ báo giá.')
    return data


def artifact(key, reference_dt, reference_name, value, extension):
    """Snapshot once. Reservation and linked File are in the parent transaction."""
    from frappe.utils.file_manager import save_file
    marker = b.identifier('CommerceDocument', key + ':' + extension)
    with frappe.cache.lock('commerce-document-' + s.key(key, extension), timeout=90, blocking_timeout=10):
        existing = b.read_record('CommerceDocument', key + ':' + extension)
        if existing:
            if (existing['reference_doctype'], existing['reference_name']) != (reference_dt, reference_name): c.fail('Sai liên kết chứng từ.')
            file = frappe.get_doc('File', existing['file'])
            data = file.get_content()
            if file.attached_to_doctype != 'Comment' or file.attached_to_name != marker or not file.is_private or hashlib.sha256(data).hexdigest() != existing['sha256']: c.fail('Chứng từ đã thay đổi; cần kiểm tra.')
            return existing, data
        data = render(value, extension)
        filename = value['code'] + '.' + extension
        record = b.write_record('CommerceDocument', key + ':' + extension, reference_dt, reference_name, {'snapshot': value, 'filename': filename})
        file = save_file(filename, data, 'Comment', marker, is_private=1)
        record.update(file=file.name, sha256=hashlib.sha256(data).hexdigest())
        b.write_record('CommerceDocument', key + ':' + extension, reference_dt, reference_name, record, replace=True)
        return record, data


def order_value(row, event):
    from hasaki_social_inbox import payments as pay, social_flow as flow
    from hasaki_social_inbox.fulfilment import snapshot
    record = flow.record(row.name)
    if not record: c.fail('Đơn hàng không thuộc luồng Messenger.')
    # This is trusted document generation after the order action has been
    # authorized. Warehouse's Payment list intentionally filters every row;
    # using that UI list here would incorrectly report zero COD collected.
    payments = frappe.get_all('HSK Payment', filters={'order': row.name, 'status': 'Paid'}, fields=['name','amount','payment_method','paid_at','transaction_id'], order_by='paid_at')
    paid=sum(Decimal(str(p.amount)) for p in payments)
    left=Decimal(str(row.grand_total))-paid
    if event == 'paid' and (left or row.payment_status != 'Paid'): c.fail('Chưa xác nhận đủ thanh toán.')
    if event == 'completed' and (row.status != 'Completed' or not b.complete_conditions(row)): c.fail('Đơn chưa giao thành công và thanh toán đủ.')
    ship = snapshot(row.name)
    items = [{'product': i.product, 'sku': i.sku, 'product_name': frappe.db.get_value('CRM Product', i.product, 'product_name'), 'qty': i.qty, 'unit_price': str(i.unit_price), 'discount_amount': str(i.discount_amount), 'line_total': str(i.line_total)} for i in row.items]
    titles = {'created':'XÁC NHẬN ĐƠN HÀNG', 'paid':'XÁC NHẬN THANH TOÁN', 'completed':'BIÊN NHẬN HOÀN TẤT ĐƠN HÀNG'}
    return {'title': titles[event], 'code': row.name + '-' + event, 'date': format_datetime(now_datetime(), 'dd/MM/yyyy HH:mm'),
        'customer_name': frappe.db.get_value('Contact', row.customer, 'full_name'), 'items': snapshot_items(items),
        'subtotal': str(sum(Decimal(i['unit_price']) * Decimal(str(i['qty'])) for i in items)), 'discount_total': str(sum(Decimal(i['discount_amount']) for i in items)),
        'shipping_total': str(row.shipping_total), 'grand_total': str(row.grand_total), 'is_test': record['is_test'],
        'details': [('Đơn hàng', row.name), ('Người nhận', ship.get('recipient_name')), ('Điện thoại', ship.get('recipient_phone')), ('Địa chỉ', ship.get('shipping_address')), ('Thanh toán', 'COD' if record['payment_method']=='COD' else 'Chuyển khoản'), ('Đã ghi nhận', money(paid))],
        'payments': [p.name + ' · ' + money(p.amount) + ' · ' + p.payment_method + ' · ' + format_datetime(p.paid_at, 'dd/MM/yyyy HH:mm') + (' · ' + p.transaction_id if p.transaction_id else '') for p in payments],
        'notes': 'Phiếu xác nhận đặt hàng; không thay thế xác nhận thanh toán.' if event=='created' else 'Đã ghi nhận thanh toán đủ.' if event=='paid' else 'Đã giao hàng thành công và thanh toán đủ. Cảm ơn quý khách!'}


def order_artifact(row, event, extension):
    key = row.name + ':' + event
    existing = b.read_record('CommerceDocument', key + ':' + extension)
    snapshot = b.read_record('CommerceSnapshot',key)
    value = existing['snapshot'] if existing else snapshot['snapshot'] if snapshot else order_value(row, event)
    return artifact(key, 'HSK Order', row.name, value, extension)


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def download_order(order, event='created', extension='png'):
    from hasaki_social_inbox import business_policy as p
    if p.persona()=='warehouse':frappe.throw('Kho thao tác giao nhận; không truy cập chứng từ thanh toán.',frappe.PermissionError)
    row = frappe.get_doc('HSK Order', order); row.check_permission('read')
    if event not in ('created','paid','completed') or extension not in ('png','pdf'): c.fail('Chứng từ không hợp lệ.')
    record, data = order_artifact(row, event, extension)
    frappe.local.response.update(type='download', filename=record['filename'], filecontent=data, display_content_as='attachment')
    from hasaki_social_inbox.messenger_settings import no_store
    no_store()


@frappe.whitelist(methods=['GET'])
def history(order):
    from hasaki_social_inbox import business_policy as p
    if p.persona()=='warehouse':frappe.throw('Kho thao tác giao nhận.',frappe.PermissionError)
    row=frappe.get_doc('HSK Order',order);row.check_permission('read')
    result=[]
    for event,title in [('created','Xác nhận đơn hàng'),('paid','Xác nhận thanh toán'),('completed','Biên nhận hoàn tất')]:
        if b.read_record('CommerceSnapshot',order+':'+event):
            for extension in ('png','pdf'):
                result.append({'event':event,'extension':extension,'title':title,'filename':order+'-'+event+'.'+extension})
    return result
