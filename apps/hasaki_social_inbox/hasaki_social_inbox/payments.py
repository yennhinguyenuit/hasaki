"""Social payment operations over unchanged A4.8 Payment/Order controllers.

Bank settings are private site data. QR defaults to a non-bank TEST payload.
Signed Comments retain request/proof/confirmation metadata without schema drift.
Only managers can reconcile; no automatic receipt from an image or a QR scan.
"""
import io,json,re,hmac,hashlib,os,tempfile
from functools import wraps
from decimal import Decimal
from html import escape,unescape
from pathlib import Path
import frappe
from frappe.utils import now_datetime,get_datetime
from hasaki_social_inbox import services as s,commerce as c
from hasaki_social_inbox.permissions import manager


def require_manager():
    from hasaki_social_inbox.business_policy import enabled,require
    if enabled():return require('configure')
    if not manager():frappe.throw('Chỉ quản lý được cấu hình hoặc xác nhận thanh toán',frappe.PermissionError)


def bank_path():return Path(frappe.get_site_path('private','hasaki_social_bank.json'))


@frappe.whitelist(methods=['GET'])
def bank_settings():
    require_manager()
    p=bank_path()
    value=json.loads(p.read_text()) if p.exists() else {}
    return {**{k:value.get(k,'') for k in ('bank','account_number','account_holder')},'mode':'Demo','enabled':bool(value.get('enabled',True)),'live_enabled':False}


@frappe.whitelist(methods=['POST'])
def save_bank_settings(bank='',account_number='',account_holder='',enabled=1,mode='Demo'):
    require_manager()
    if mode!='Demo':c.fail('Thanh toán thật cần được phê duyệt riêng; hiện chỉ bật QR TEST – DEMO')
    value={k:str(v or '').strip() for k,v in {'bank':bank,'account_number':account_number,'account_holder':account_holder}.items()}
    if any(len(v)>100 or any(ord(ch)<32 for ch in v) for v in value.values()):c.fail('Thông tin ngân hàng không hợp lệ')
    if value['account_number'] and not re.fullmatch(r'\d{5,30}',value['account_number']):c.fail('Số tài khoản không hợp lệ')
    value.update(mode='Demo',enabled=str(enabled) in ('1','true','True'),updated_by=frappe.session.user,updated_at=str(now_datetime()))
    p=bank_path();p.parent.mkdir(parents=True,exist_ok=True)
    with frappe.cache.lock('hsk-social-bank-settings',timeout=10):
        fd,name=tempfile.mkstemp(dir=p.parent,prefix='.bank-')
        try:
            with os.fdopen(fd,'w') as f:json.dump(value,f)
            os.chmod(name,0o600);os.replace(name,p)
        finally:
            if os.path.exists(name):os.unlink(name)
    return {'saved':True,'mode':'Demo','live_enabled':False}


def scope(conversation,order,lock=False):
    doc=c.context(conversation,lock=lock);row=c.linked_order(doc,order);row.check_permission('read')
    if lock:row=frappe.get_doc('HSK Order',row.name,for_update=True)
    if row.status=='Cancelled':c.fail('Đơn đã hủy không được thu tiền')
    return doc,row


def ledger_name(kind,key):return 'hsk-pay-'+s.key(kind,key)[:48]


def metadata_key(value,kind):
    if kind in ('Request','Confirmation'):return value.get('request_id')
    if kind=='Shipping':return value.get('version')
    if kind=='Proof':return str(value.get('payment'))+':'+str(value.get('message'))
    return None


def bound_record(value,kind,order):
    required={
        'Request':{'request_id','conversation','payment','method','amount','reference','mode','created_by','created_at'},
        'Confirmation':{'request_id','conversation','payment','receipt','amount','method','transaction_id','paid_at','confirmed_by','confirmed_at','remaining','is_test'},
        'Proof':{'conversation','payment','message','linked_by','linked_at','state'},
        'Shipping':{'conversation','shipping_address','shipping_method','version','updated_by','updated_at'},
    }
    # Existing Request/Confirmation records already signed their order. Keep
    # those immutable legacy records readable; other kinds require explicit kind.
    expected=value.get('record_kind')
    key_matches=value.get('record_key')==metadata_key(value,kind) if expected is not None else kind in ('Request','Confirmation')
    return key_matches and value.get('order')==order and (expected==kind or expected is None and kind in ('Request','Confirmation')) and required.get(kind,{'unknown'}).issubset(value)


def read_record(kind,key,order):
    name=ledger_name(kind,key)
    if not frappe.db.exists('Comment',name):return None
    row=frappe.get_doc('Comment',name)
    if (row.reference_doctype,row.reference_name,row.subject)!=('HSK Order',order,'HSK Social Payment '+kind):c.fail('Payment record conflict')
    try:
        match=re.fullmatch(r'<pre>(.*?)</pre>',row.content,re.S);value=json.loads(unescape(match.group(1)));sig=value.pop('signature')
        if not hmac.compare_digest(sig,c.signature(value,0)) or not bound_record(value,kind,order) or metadata_key(value,kind)!=key:raise ValueError()
        return value
    except (ValueError,TypeError,KeyError,AttributeError):c.fail('Payment audit signature invalid')


def save_record(kind,key,order,value):
    value=dict(value)
    if value.get('order',order)!=order:c.fail('Payment metadata order mismatch')
    value.update(order=order,record_kind=kind,record_key=key);value['signature']=c.signature(value,0)
    row=frappe.get_doc({'doctype':'Comment','name':ledger_name(kind,key),'comment_type':'Comment',
        'reference_doctype':'HSK Order','reference_name':order,'subject':'HSK Social Payment '+kind,
        'content':'<pre>'+escape(json.dumps(value,ensure_ascii=False,sort_keys=True))+'</pre>'})
    row.flags.name_set=True;row.insert(ignore_permissions=True)


def payment_rows(order):
    rows=frappe.get_list('HSK Payment',filters={'order':order},fields=['name','status','amount','payment_method','transaction_id','paid_at','payment_proof','modified'],page_length=1001)
    if len(rows)>1000:c.fail('Too many payments for this order')
    return rows


def totals(row):
    rows=payment_rows(row.name)
    if any(x.status in ('Refunded','PartiallyRefunded') for x in rows):c.fail('Có hoàn tiền: cần đối soát thủ công theo quy trình chung')
    paid=sum((c.amount(x.amount) for x in rows if x.status=='Paid'),Decimal(0));remaining=c.amount(row.grand_total)-paid
    if remaining<0:c.fail('Số đã thu vượt giá trị đơn; cần đối soát')
    return rows,paid,remaining


def request_id(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9-]{16,64}',value):c.fail('Invalid request ID')
    return value


def records(kind,order):
    result=[]
    for row in frappe.get_all('Comment',filters={'reference_doctype':'HSK Order','reference_name':order,'subject':'HSK Social Payment '+kind},fields=['name','content'],order_by='creation desc',limit=100):
        try:
            value=json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>',row.content,re.S).group(1)))
            sig=value.pop('signature')
            if hmac.compare_digest(sig,c.signature(value,0)) and bound_record(value,kind,order) and row.name==ledger_name(kind,metadata_key(value,kind)):result.append(value)
        except (ValueError,KeyError,TypeError,AttributeError):continue
    return result


@frappe.whitelist(methods=['GET'])
def summary(conversation,order):
    doc,row=scope(conversation,order);rows,paid,remaining=totals(row)
    requests=[]
    for item in frappe.get_all('Comment',filters={'reference_doctype':'HSK Order','reference_name':row.name,'subject':'HSK Social Payment Request'},fields=['name'],order_by='creation desc',limit=20):
        comment=frappe.get_doc('Comment',item.name)
        try:
            payload=json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>',comment.content,re.S).group(1)))
            value=read_record('Request',payload['request_id'],row.name)
            if value and value['conversation']==doc.name:requests.append(value)
        except (ValueError,TypeError,AttributeError,KeyError):continue
    return {'order':row.name,'total':str(row.grand_total),'paid':str(paid),'remaining':str(remaining),
        'payments':rows,'requests':requests,'proofs':records('Proof',row.name),'confirmations':records('Confirmation',row.name),'can_confirm':__import__('hasaki_social_inbox.crm02',fromlist=['finance']).finance(),'can_configure_bank':(__import__('hasaki_social_inbox.business_policy',fromlist=['can']).can('configure') if __import__('hasaki_social_inbox.business_policy',fromlist=['enabled']).enabled() else manager()),'is_test':c.test_order(row),'mode':'Demo' if c.test_order(row) else 'COD','bank_mode':'Demo','partial_supported':True,'refund_supported':False,'server_time':str(now_datetime())}


def payment_request_operation(fn):
    """Authorize only this server operation; never a client-supplied doc flag."""
    @wraps(fn)
    def wrapped(conversation,order,*args,**kwargs):
        from hasaki_social_inbox import business_policy as policy
        if not policy.enabled():return fn(conversation,order,*args,**kwargs)
        policy.require('payment_request')
        doc,row=scope(conversation,order)
        doc.check_permission('write')
        if row.status not in ('Pending','Processing','Shipping'):c.fail('Đơn hàng không còn chờ thanh toán.')
        previous=frappe.flags.get('hsk_payment_request_order')
        frappe.flags.hsk_payment_request_order=row.name
        try:return fn(conversation,order,*args,**kwargs)
        finally:frappe.flags.hsk_payment_request_order=previous
    return wrapped


@frappe.whitelist(methods=['POST'])
@payment_request_operation
def create_request(conversation,order,method,request_id):
    request_id=globals()['request_id'](request_id)
    if method not in ('COD','Bank Transfer'):c.fail('Chọn COD hoặc chuyển khoản')
    with s.inbound_transaction('Facebook'):
        previous_scope=frappe.flags.get('hsk_sales_payment_order');frappe.flags.hsk_sales_payment_order=order
        try:doc,row=scope(conversation,order,True);row.check_permission('write')
        except Exception:
            frappe.flags.hsk_sales_payment_order=previous_scope;raise
        old=read_record('Request',request_id,row.name)
        if old:
            if old['conversation']!=doc.name or old['method']!=method:c.fail('Request ID reused')
            return {**old,'duplicate':True}
        rows,paid,remaining=totals(row)
        if remaining<=0:c.fail('Đơn hàng đã thu đủ tiền')
        cfg=bank_settings() if __import__('hasaki_social_inbox.business_policy',fromlist=['technical']).technical() else (json.loads(bank_path().read_text()) if bank_path().exists() else {'enabled':True})
        if method=='Bank Transfer' and not cfg.get('enabled',True):c.fail('Yêu cầu chuyển khoản đang tắt')
        if method=='Bank Transfer' and not c.test_order(row):c.fail('QR TEST chỉ dành cho đơn TEST. QR thật cần phê duyệt và cấu hình riêng')
        pending=[p for p in rows if p.status=='Pending']
        if len(pending)!=1:c.fail('Cần một Payment Pending đã được tạo bởi quy trình đơn hàng')
        payment=frappe.get_doc('HSK Payment',pending[0].name)
        if c.amount(payment.amount)!=remaining:c.fail('Payment Pending không khớp số tiền còn phải thu')
        payment.payment_method=method;payment.check_permission('write');payment.save()
        value={'request_id':request_id,'conversation':doc.name,'order':row.name,'payment':payment.name,'method':method,
            'amount':str(remaining),'reference':('HSKTEST ' if c.test_order(row) else 'HSK ')+row.name.replace('-',''),'mode':'Demo' if c.test_order(row) or method=='Bank Transfer' else 'Live','created_at':str(now_datetime()),'created_by':frappe.session.user}
        save_record('Request',request_id,row.name,value)
        return {**value,'duplicate':False}


def get_request(conversation,order,request):
    doc,row=scope(conversation,order);value=read_record('Request',request,row.name)
    if not value or value['conversation']!=doc.name:c.fail('Không tìm thấy yêu cầu thanh toán')
    return doc,row,value


def qr_bytes(value):
    import pyqrcode
    from PIL import Image,ImageDraw,ImageFont
    payload='HASAKI_TEST_DEMO|'+value['order']+'|'+value['amount']+'|NO_REAL_PAYMENT'
    code=pyqrcode.create(payload,error='M');scale=6;quiet=4
    qr=Image.new('RGB',((len(code.code)+quiet*2)*scale,)*2,'white');pixels=ImageDraw.Draw(qr)
    for y,line in enumerate(code.code):
        for x,dark in enumerate(line):
            if dark:pixels.rectangle(((x+quiet)*scale,(y+quiet)*scale,(x+quiet+1)*scale-1,(y+quiet+1)*scale-1),fill='black')
    canvas=Image.new('RGB',(max(520,qr.width+40),qr.height+150),'white');draw=ImageDraw.Draw(canvas)
    try:font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
    except OSError:font=ImageFont.load_default()
    canvas.paste(qr,((canvas.width-qr.width)//2,60));draw.text((25,16),'TEST - DEMO / NO REAL PAYMENT',fill='#b45309',font=font)
    draw.text((25,qr.height+65),value['order']+' / '+value['amount']+' VND',fill='#111827',font=font)
    draw.text((25,qr.height+100),'Not a bank transfer QR',fill='#64748b',font=font)
    output=io.BytesIO();canvas.save(output,format='PNG');return output.getvalue()


@frappe.whitelist(methods=['POST'])
def download_qr(conversation,order,request):
    _,_,value=get_request(conversation,order,request)
    if value['method']!='Bank Transfer':c.fail('COD không có mã QR chuyển khoản')
    frappe.local.response.update(type='download',filename=value['order']+'-QR-TEST.png',filecontent=qr_bytes(value),content_type='image/png',display_content_as='attachment')


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def send_request(conversation,order,request):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled():policy.require('payment_request')
    doc,row,value=get_request(conversation,order,request)
    _,_,remaining=totals(row)
    if c.amount(value['amount'])!=remaining or remaining<=0:c.fail('Yêu cầu không còn khớp số dư; tạo yêu cầu mới')
    rid=s.key('payment-request',request)[:32]
    if value['method']=='COD':
        return s.send('Facebook',conversation,('TEST – DEMO · ' if c.test_order(row) else '')+row.name+' · COD: '+value['amount']+' VND cần thu khi nhận hàng.'+(' Không phát sinh giao hàng hoặc thu tiền thật.' if c.test_order(row) else ''),rid)
    from hasaki_social_inbox.attachments import send_binary
    return send_binary(conversation,qr_bytes(value),row.name+'-QR-TEST.png',rid,payment_request=value)


@frappe.whitelist(methods=['POST'])
def link_proof(conversation,order,payment,message):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled():policy.require('payment_request')
    with s.inbound_transaction('Facebook'):
        doc,row=scope(conversation,order,True);doc.check_permission('write');p=frappe.get_doc('HSK Payment',payment);p.check_permission('read')
        if p.order!=row.name or p.status!='Pending':c.fail('Chọn Payment Pending của đúng đơn')
        msg=frappe.get_doc(s.MESSAGE,message);msg.check_permission('read')
        if msg.conversation!=doc.name or msg.direction!='Inbound':c.fail('Chứng từ phải là tin nhắn đến của đúng khách')
        media=json.loads(msg.attachments_json or '[]')
        if not any(a.get('type')=='image' for a in media):c.fail('Tin nhắn không có ảnh chứng từ')
        key=payment+':'+message
        if read_record('Proof',key,row.name):return {'linked':True,'duplicate':True,'status':p.status}
        save_record('Proof',key,row.name,{'payment':p.name,'message':msg.name,'conversation':doc.name,'linked_by':frappe.session.user,'linked_at':str(now_datetime()),'state':'Needs reconciliation'})
        return {'linked':True,'duplicate':False,'status':p.status}


@frappe.whitelist(methods=['POST'])
def confirm_payment(conversation,order,payment,amount,method,transaction_id,paid_at,request_id,note='',verified=0):
    from hasaki_social_inbox.crm02 import finance
    if not finance():frappe.throw('Chỉ Sale phụ trách hoặc Quản lý được đối soát thanh toán.',frappe.PermissionError)
    request_id=globals()['request_id'](request_id)
    if str(verified) not in ('1','true','True'):c.fail('Phải xác nhận đã đối chiếu số tiền thực nhận')
    if method not in ('COD','Bank Transfer'):c.fail('Phương thức không hợp lệ')
    tx=str(transaction_id or '').strip()
    if not re.fullmatch(r'[A-Za-z0-9._/-]{6,100}',tx):c.fail('Mã đối chiếu cần 6–100 ký tự')
    if len(str(note))>1000:c.fail('Ghi chú quá dài')
    received=c.amount(amount)
    if received<=0:c.fail('Số tiền phải lớn hơn 0')
    try:
        if not paid_at:raise ValueError()
        when=get_datetime(paid_at)
    except (ValueError,TypeError):c.fail('Thời điểm thanh toán không hợp lệ')
    if when>now_datetime():c.fail('Thời điểm thu không được ở tương lai')
    with frappe.cache.lock('hsk-payment-tx-'+s.key(tx),timeout=30,blocking_timeout=5):
      with s.inbound_transaction('Facebook'):
        previous_scope=frappe.flags.get('hsk_sales_payment_order');frappe.flags.hsk_sales_payment_order=order
        try:
            try:doc,row=scope(conversation,order,True);row.check_permission('write')
            except Exception:
                frappe.flags.hsk_sales_payment_order=previous_scope;raise
            is_test=c.test_order(row)
            if not is_test and method=='Bank Transfer':c.fail('Chuyển khoản thật chưa bật; cần cấu hình và phê duyệt riêng')
            if is_test and not tx.startswith('TEST-'):c.fail('Mã giao dịch TEST phải bắt đầu TEST-')
            value={'conversation':doc.name,'order':row.name,'payment':payment,'amount':str(received),'method':method,'transaction_id':tx,'paid_at':str(when),'note':str(note)}
            previous=read_record('Confirmation',request_id,row.name)
            if previous:
                if any(previous.get(k)!=v for k,v in value.items()):c.fail('Request ID reused with different confirmation')
                return {**previous,'duplicate':True}
            if when<get_datetime(row.order_date):c.fail('Thời điểm thu không được trước ngày đặt hàng')
            rows,paid,remaining=totals(row)
            if received>remaining:c.fail('Không được thu vượt số tiền còn phải thu')
            p=frappe.get_doc('HSK Payment',payment,for_update=True);p.check_permission('write')
            if p.order!=row.name or p.status!='Pending' or c.amount(p.amount)!=remaining:c.fail('Payment đã thay đổi; tải lại trước khi xác nhận')
            if frappe.db.exists('HSK Payment',{'transaction_id':tx}):c.fail('Mã giao dịch đã được sử dụng')
            if received==remaining:
                p.amount=received;p.status='Paid';p.payment_method=method;p.transaction_id=tx;p.paid_at=when;p.save();receipt=p
            else:
                p.amount=remaining-received;p.save()
                receipt=frappe.get_doc({'doctype':'HSK Payment','order':row.name,'amount':received,'status':'Paid','payment_method':method,'transaction_id':tx,'paid_at':when,'payment_integration_key':'social:receipt:'+request_id});receipt.insert()
            value.update(request_id=request_id,receipt=receipt.name,confirmed_by=frappe.session.user,confirmed_at=str(now_datetime()),remaining=str(remaining-received),is_test=is_test)
            save_record('Confirmation',request_id,row.name,value)
            return {**value,'duplicate':False}
        finally:frappe.flags.hsk_sales_payment_order=previous_scope


def receipt(conversation,order,request):
    doc,row=scope(conversation,order);value=read_record('Confirmation',request,row.name)
    if not value or value['conversation']!=doc.name:c.fail('Chưa có xác nhận thanh toán')
    p=frappe.get_doc('HSK Payment',value['receipt']);p.check_permission('read')
    if p.status!='Paid' or p.order!=row.name or p.transaction_id!=value['transaction_id'] or c.amount(p.amount)!=c.amount(value['amount']):c.fail('Phiếu không còn khớp Payment')
    from frappe.utils.pdf import get_pdf
    customer=frappe.db.get_value('Contact',row.customer,'full_name') or row.customer
    lines=[('Mã phiếu',request),('Đơn hàng',row.name),('Payment',p.name),('Khách hàng',customer),('Số tiền đã nhận',str(p.amount)+' VND'),('Phương thức',p.payment_method),('Mã giao dịch',p.transaction_id),('Thời điểm',str(p.paid_at)),('Còn phải thu tại lúc xác nhận',value['remaining']+' VND'),('Người xác nhận',value['confirmed_by'])]
    html='<html><meta charset="utf-8"><body style="font-family:DejaVu Sans,sans-serif;color:#111827">'+('<h2>TEST – DEMO</h2>' if value['is_test'] else '')+'<h1>PHIẾU XÁC NHẬN THANH TOÁN</h1>'+''.join('<p><b>'+escape(k)+':</b> '+escape(str(v or ''))+'</p>' for k,v in lines)+('<p>Đã xác nhận · Dữ liệu kiểm thử, không thu tiền thật.</p>' if value['is_test'] else '<p>Đã đối chiếu thu tiền.</p>')+'<p>Phiếu xác nhận thanh toán, không phải hóa đơn VAT.</p></body></html>'
    return get_pdf(html,options={'disable-local-file-access':'','disable-javascript':'','encoding':'UTF-8'})


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def download_receipt(conversation,order,request):
    frappe.local.response.update(type='pdf',filename=order+'-payment'+('-TEST' if c.test_order(frappe.get_doc('HSK Order',order)) else '')+'.pdf',filecontent=receipt(conversation,order,request),display_content_as='attachment')


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def send_receipt(conversation,order,request):
    from hasaki_social_inbox.attachments import send_binary
    get_request_id=s.key('payment-receipt',request)[:32]
    doc,row=scope(conversation,order)
    value=read_record('Confirmation',request,row.name)
    if not value or value['conversation']!=doc.name:c.fail('Không tìm thấy phiếu')
    key=s.key(doc.platform,doc.provider_account_id,'Outbound',doc.name,get_request_id)
    if frappe.db.exists(s.MESSAGE,key):
        msg=frappe.get_doc(s.MESSAGE,key);return {'name':key,'delivery_status':msg.delivery_status,'duplicate':True}
    return send_binary(conversation,receipt(conversation,order,request),order+'-payment'+('-TEST' if value['is_test'] else '')+'.pdf',get_request_id)
