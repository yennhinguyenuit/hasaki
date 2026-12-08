"""Explicit image/PDF sends, private CRM copies and durable send idempotency."""
import hashlib,json,re
from functools import wraps
from pathlib import PurePath
import requests
import frappe
from hasaki_social_inbox import services as s,commerce as c,workflow as w
from hasaki_social_inbox.adapters import configured
from hasaki_social_inbox.provider_health import classify_response
from hasaki_social_inbox.messenger_events import echo_metadata,RANK,replay_pending


def guarded(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        try:return fn(*args,**kwargs)
        except (frappe.PermissionError,frappe.ValidationError):raise
        except Exception:
            frappe.db.rollback();frappe.logger('hasaki_social_inbox').error('Attachment operation failed; details suppressed')
            frappe.local.response['http_status_code']=500
            return {'ok':False,'message':'Không thể xử lý tệp. Kiểm tra kết nối và trạng thái tin trước khi gửi lại.'}
    return wrapped


def file_type(data):
    if not isinstance(data,bytes) or not 0<len(data)<=10*1024*1024:c.fail('Chọn ảnh hoặc PDF không quá 10 MB')
    for magic,mime,extension in ((b'%PDF-','application/pdf','.pdf'),(b'\x89PNG\r\n\x1a\n','image/png','.png'),(b'\xff\xd8\xff','image/jpeg','.jpg'),(b'GIF87a','image/gif','.gif'),(b'GIF89a','image/gif','.gif')):
        if data.startswith(magic):return mime,extension
    if data.startswith(b'RIFF') and data[8:12]==b'WEBP':return 'image/webp','.webp'
    c.fail('Chỉ hỗ trợ ảnh JPG, PNG, GIF, WebP và tệp PDF')


def normalize_file(data,filename):
    mime,extension=file_type(data)
    stem=re.sub(r'[^\w .()-]','_',PurePath(str(filename or 'attachment')).stem,flags=re.UNICODE).strip('. ')[:100] or 'attachment'
    return mime,stem+extension


def provider_send(cfg,recipient,data,filename,mime,metadata):
    kind='image' if mime.startswith('image/') else 'file'
    base='https://graph.facebook.com/'+cfg['graph_version']+'/'+str(cfg['account_id'])
    headers={'Authorization':'Bearer '+cfg['access_token']}
    try:
        upload=requests.post(base+'/message_attachments',headers=headers,data={'message':json.dumps({'attachment':{'type':kind,'payload':{'is_reusable':False}}})},
            files={'filedata':(filename,data,mime)},timeout=(5,30),allow_redirects=False)
        if not 200<=upload.status_code<300:return {'status':'Failed','error':classify_response(upload,cfg)}
        aid=upload.json().get('attachment_id')
        if not isinstance(aid,str) or not aid.isdigit():return {'status':'Failed','error':'attachment_upload_unconfirmed'}
        response=requests.post(base+'/messages',headers=headers,json={'recipient':{'id':recipient},'messaging_type':'RESPONSE',
            'message':{'metadata':metadata,'attachment':{'type':kind,'payload':{'attachment_id':aid}}}},timeout=(5,20),allow_redirects=False)
        if not 200<=response.status_code<300:return {'status':'Failed','error':classify_response(response,cfg)}
        mid=response.json().get('message_id')
        return {'status':'Sent','id':str(mid)[:255]} if mid else {'status':'Pending','error':'delivery_unknown'}
    except (requests.RequestException,ValueError,TypeError,AttributeError):return {'status':'Pending','error':'delivery_unknown'}


def send_binary(conversation,data,filename,request_id,quote=None,payment_request=None,order=None):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    doc=c.context(conversation)
    from hasaki_social_inbox.conversation_state import transactional_delivery_allowed
    if doc.status=='Closed' and not transactional_delivery_allowed(doc):c.fail('Hội thoại đã đóng; không gửi thêm tệp tư vấn.')
    if doc.platform=='Demo':
        from hasaki_social_inbox.demo_media import send
        return send(doc,data,filename,request_id,quote,payment_request,order)
    if doc.platform!='Facebook':c.fail('Attachments require Messenger')
    cfg=configured('Facebook',sending=True,account=doc.provider_account_id);c.require_window(doc)
    mime,filename=normalize_file(data,filename)
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9-]{16,64}',request_id):c.fail('Invalid request ID')
    key=s.key('Facebook',doc.provider_account_id,'Outbound',doc.name,request_id);digest=hashlib.sha256(data).hexdigest()
    with frappe.cache.lock('social-send-'+key,timeout=90,blocking_timeout=5):
        if frappe.db.exists(s.MESSAGE,key):
            previous=frappe.get_doc(s.MESSAGE,key);info=json.loads(previous.attachments_json or '[]')
            if not info or info[0].get('sha256')!=digest or info[0].get('filename')!=filename:c.fail('Request ID reused with different attachment')
            return {'name':key,'delivery_status':previous.delivery_status,'error_code':previous.error_code,'duplicate':True}
        msg=frappe.get_doc({'doctype':s.MESSAGE,'name':key,'message_key':key,'conversation':doc.name,
            'external_message_id':request_id,'direction':'Outbound','sender':frappe.session.user,
            'message_content':('Yêu cầu thanh toán TEST – DEMO: '+payment_request['order']+' · '+payment_request['amount']+' VND · '+payment_request['reference']+' · ' if payment_request else 'Báo giá: ' if quote else 'Ảnh: ' if mime.startswith('image/') else 'Tệp: ')+filename,
            'sent_at':frappe.utils.now_datetime(),'delivery_status':'Pending','message_origin':'CRM Attachment'})
        msg.flags.name_set=True;s.internal(msg).insert(ignore_permissions=True)
        from frappe.utils.file_manager import save_file
        saved=save_file(filename,data,s.MESSAGE,key,is_private=1)
        info={'type':'image' if mime.startswith('image/') else 'file','filename':filename,'private_file':saved.name,'mime':mime,'size':len(data),'sha256':digest}
        if order:
            linked=frappe.get_doc('HSK Order',order);linked.check_permission('read')
            if linked.customer!=doc.customer or linked.lead!=doc.lead or linked.deal!=doc.deal:c.fail('Order does not belong to conversation')
            info['order']=order
        if quote:info['quote']=quote
        if payment_request:info['payment_request']={k:payment_request[k] for k in ('order','amount','reference','mode','request_id')}
        msg.attachments_json=json.dumps([info]);s.internal(msg).save(ignore_permissions=True)
        frappe.db.commit() # Reserve before upload/send; never resend unknown Pending.
        result=provider_send(cfg,doc.external_user_id,data,filename,mime,echo_metadata(key))
        msg=frappe.get_doc(s.MESSAGE,key,for_update=True)
        if msg.delivery_status=='Pending' or RANK.get(result['status'],0)>RANK.get(msg.delivery_status,0):msg.delivery_status=result['status']
        msg.provider_message_id=result.get('id') or msg.provider_message_id
        msg.error_code=result.get('error') if msg.delivery_status in ('Pending','Failed') else None
        s.internal(msg).save(ignore_permissions=True)
        frappe.db.sql('UPDATE `tabHSK Social Conversation` SET last_message_at=CASE WHEN last_message_at IS NULL OR last_message_at<%s THEN %s ELSE last_message_at END WHERE name=%s',(msg.sent_at,msg.sent_at,doc.name))
        frappe.db.commit()
        if msg.provider_message_id:
            with s.inbound_transaction('Facebook'):replay_pending(doc.provider_account_id,doc.external_user_id)
        return {'name':key,'delivery_status':msg.delivery_status,'error_code':msg.error_code,'duplicate':False}


@frappe.whitelist(methods=['POST'])
@guarded
def upload(conversation,request_id):
    doc=c.context(conversation)
    if doc.platform!='Demo':configured('Facebook',sending=True,account=doc.provider_account_id)
    file=frappe.local.request.files.get('file')
    if not file:c.fail('Chọn ảnh hoặc PDF để gửi')
    data=file.stream.read(10*1024*1024+1)
    return send_binary(conversation,data,file.filename,request_id)


@frappe.whitelist(methods=['POST'])
@guarded
def send_quote_pdf(conversation,quote,request_id,identity_confirmed=0):
    # Compatibility endpoint: quotations are sent as PNG only.
    from hasaki_social_inbox.quotations import send
    return send(conversation,quote,request_id,identity_confirmed)


def _legacy_quote_pdf_disabled(conversation,quote,request_id,identity_confirmed=0):
    doc=c.context(conversation);c.verified_customer(doc,identity_confirmed)
    if doc.platform!='Demo':configured('Facebook',sending=True,account=doc.provider_account_id)
    w.read_quote(doc,quote)
    key=s.key(doc.platform,doc.provider_account_id,'Outbound',doc.name,request_id)
    if frappe.db.exists(s.MESSAGE,key):
        previous=frappe.get_doc(s.MESSAGE,key);info=json.loads(previous.attachments_json or '[]')
        if not info or info[0].get('quote')!=quote:c.fail('Request ID reused with different quotation')
        return {'name':key,'delivery_status':previous.delivery_status,'duplicate':True}
    previous=frappe.local.response
    try:
        frappe.local.response=frappe._dict();w.download_quote(conversation,quote)
        data=frappe.local.response.get('filecontent')
    finally:frappe.local.response=previous
    return send_binary(conversation,data,quote+'.pdf',request_id,quote=quote)


@frappe.whitelist(methods=['POST'])
@guarded
def download_attachment(message):
    msg=frappe.get_doc(s.MESSAGE,message);s.get_conversation('Facebook',msg.conversation);msg.check_permission('read')
    info=json.loads(msg.attachments_json or '[]')
    if not info or not info[0].get('private_file'):c.fail('No CRM attachment is stored for this message')
    file=frappe.get_doc('File',info[0]['private_file'])
    if not file.is_private or file.attached_to_doctype!=s.MESSAGE or file.attached_to_name!=msg.name:frappe.throw('Attachment identity mismatch',frappe.PermissionError)
    content=file.get_content();mime,_=file_type(content)
    frappe.local.response.update({'type':'download','filename':info[0]['filename'],'filecontent':content,'content_type':mime,'display_content_as':'attachment'})
