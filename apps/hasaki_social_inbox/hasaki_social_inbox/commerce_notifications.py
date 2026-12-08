from decimal import Decimal
"""Signed transactional outbox. Provider/SMTP work runs after parent commit."""
import base64,hashlib,json
from html import escape
import frappe
from frappe.utils import now_datetime
from hasaki_social_inbox import services as s,crm02 as b,commerce as c,payments as pay,social_flow as flow


def enqueue(key,value,dt,name):
    previous=b.read_record('FlowNotice',key)
    if previous:return previous
    value=dict(value,status='Queued',attempt=0,key_id=key,created_at=str(now_datetime()))
    b.write_record('FlowNotice',key,dt,name,value)
    frappe.enqueue('hasaki_social_inbox.commerce_notifications.deliver',key=key,enqueue_after_commit=True,queue='short',job_id='flow-notice-'+s.key(key))
    return value


def queue_intake(conversation,lead):
    if not flow.enabled():return
    return enqueue('intake:'+lead,{'event':'intake','conversation':conversation,'lead':lead,'channel':'messenger_text'},s.CONVERSATION,conversation)


def queue(order,event):
    value=flow.record(order)
    if not value:return
    channels=['messenger_text','email']
    if event in ('created','paid','completed'):
        from hasaki_social_inbox import documents
        b.write_record('CommerceSnapshot',order+':'+event,'HSK Order',order,{'snapshot':documents.order_value(frappe.get_doc('HSK Order',order),event)})
        channels+=['messenger_image','messenger_pdf']
    if event=='created' and value['payment_method']=='Bank Transfer':channels+=['messenger_qr']
    for channel in channels:
        enqueue(order+':'+event+':'+channel,{'order':order,'conversation':value['conversation'],'event':event,'channel':channel},'HSK Order',order)


def body(row,event):
    value=flow.record(row.name);details=b.read_record('CustomerDetails',value['conversation']) or {};_,paid,left=pay.totals(row)
    test='Lưu ý: giao dịch thực hành, không giao hàng hoặc thu tiền thật. ' if value['is_test'] else ''
    texts={'created':('Hasaki xác nhận đơn '+row.name+'. Tổng thanh toán '+format_vnd(row.grand_total)+'. '+
        ('COD: thu '+format_vnd(left)+' khi giao hàng; đơn đã chuyển xử lý giao nhận.' if value['payment_method']=='COD' else 'Banking: chờ thanh toán đủ trước khi chuyển Kho. QR TEST chỉ để thực hành, không dùng chuyển tiền. Nội dung: '+row.name)),
        'paid':'Đơn '+row.name+' đã ghi nhận thanh toán đủ.',
        'shipping':'Đơn '+row.name+' đang giao. '+('Số tiền COD còn phải thu: '+format_vnd(left)+'.' if value['payment_method']=='COD' else 'Đã thanh toán đủ.'),
        'completed':'Đơn '+row.name+' đã giao thành công và thanh toán đủ. Hasaki cảm ơn quý khách!'}
    return test+texts[event],details


def qr(row):return pay.qr_bytes({'order':row.name,'amount':str(row.grand_total)})


def confirmation_pdf(row):
    value=flow.record(row.name);extra='<p>Người mua: '+escape(frappe.db.get_value('Contact',row.customer,'full_name') or '')+'</p>'
    shipping=__import__('hasaki_social_inbox.fulfilment',fromlist=['snapshot']).snapshot(row.name)
    extra+='<p>Người nhận: '+escape(shipping.get('recipient_name') or '')+' · '+escape(shipping.get('recipient_phone') or '')+'</p>'
    if value and value['payment_method']=='Bank Transfer':
        extra+='<h3>Banking — QR TEST, không dùng để chuyển tiền thật</h3><p>Nội dung: '+escape(row.name)+'</p><img width="260" src="data:image/png;base64,'+base64.b64encode(qr(row)).decode()+'">'
    return c.pdf_bytes(row,extra_html=extra)


def save(value):
    dt='HSK Order' if value.get('order') else s.CONVERSATION;name=value.get('order') or value['conversation']
    return b.write_record('FlowNotice',value['key_id'],dt,name,value,replace=True)


def deliver(key):
    if not flow.enabled():return
    actor=frappe.session.user;previous_notice=frappe.flags.get('hsk_transactional_notice');frappe.flags.hsk_transactional_notice=key
    try:
        frappe.set_user('Administrator')
        with frappe.cache.lock('flow-notice-'+s.key(key),timeout=120,blocking_timeout=5):
            value=b.read_record('FlowNotice',key,True)
            if not value or value['status']!='Queued':return value
            if value['status']=='Sending':return dict(value,review_required=True)  # Never repeat uncertain external I/O.
            value.update(status='Sending',attempt=int(value.get('attempt',0))+1);save(value);frappe.db.commit()
            try:
                conv=frappe.get_doc(s.CONVERSATION,value['conversation'])
                if value['event']=='intake':
                    result=b.acknowledge_conversation(conv)
                    msg=frappe.db.get_value(s.MESSAGE,result.get('ack_ref'),'delivery_status') if result.get('ack_ref') else None
                    value.update(status=msg or 'Failed',message=result.get('ack_ref'))
                    if result.get('ack_at'):
                        state=b.case(value['lead'],True)
                        if state:
                            state.update(result);state['intake_accepted']=True
                            if state.get('phase') not in ('Converted','Aftercare','Closed'):state['phase']='Consulting'
                            b.save_case(state)
                else:
                    row=frappe.get_doc('HSK Order',value['order']);text,details=body(row,value['event'])
                    if row.status=='Cancelled':value.update(status='Skipped',reason='order_cancelled')
                    elif value['channel']=='email':
                        recipient=details.get('email','')
                        if not recipient:value.update(status='Skipped',reason='no_email')
                        else:
                            communication=value.get('communication')
                            if not communication:
                                communication=frappe.get_doc({'doctype':'Communication','communication_type':'Communication','communication_medium':'Email','sent_or_received':'Sent',
                                    'subject':'Hasaki — '+row.name,'content':'<p>'+escape(text)+'</p>','recipients':recipient,'reference_doctype':'HSK Order','reference_name':row.name}).insert(ignore_permissions=True).name
                                value['communication']=communication
                            if frappe.conf.get('mute_emails') or not frappe.db.exists('Email Account',{'enable_outgoing':1}):value.update(status='Not Configured',reason='smtp_unavailable')
                            else:
                                template_name='Hasaki Social '+value['event']+' VN'
                                template=frappe.get_doc('Email Template',template_name) if frappe.db.exists('Email Template',template_name) else None
                                content=frappe.render_template(template.response,{'message':text,'order_name':row.name}) if template else '<p>'+escape(text)+'</p>'
                                attachments=[]
                                if value['event'] in ('created','paid','completed'):
                                    from hasaki_social_inbox.documents import order_artifact
                                    for extension in ('png','pdf'):
                                        document,content=order_artifact(row,value['event'],extension)
                                        attachments.append({'fname':document['filename'],'fcontent':content})
                                queued=frappe.sendmail(recipients=[recipient],subject='Hasaki — '+row.name,message=content,reference_doctype='HSK Order',reference_name=row.name,
                                    communication=communication,attachments=attachments,delayed=True,now=False)
                                value.update(status='Email Queued',email_queue=getattr(queued,'name',None))
                    else:
                        operation=s.key('flow-notice',key,value['attempt'])[:32]
                        if value['channel']=='messenger_text':result=s.send('Facebook',conv.name,text,operation)
                        else:
                            from hasaki_social_inbox.attachments import send_binary
                            if value['channel']=='messenger_qr':data=qr(row);filename=row.name+'-QR-TEST.png'
                            else:
                                from hasaki_social_inbox.documents import order_artifact
                                document,data=order_artifact(row,value['event'],'png' if value['channel']=='messenger_image' else 'pdf');filename=document['filename']
                            result=send_binary(conv.name,data,filename,operation,order=row.name)
                        value.update(status=result['delivery_status'],message=result['name'],error=result.get('error_code'))
            except (frappe.PermissionError,frappe.ValidationError):value.update(status='Failed',error='configuration_or_validation')
            except Exception:value.update(status='Unknown',error='delivery_unconfirmed')  # No payload, secrets or exception locals logged.
            save(value);frappe.db.commit();return value
    finally:
        frappe.flags.hsk_transactional_notice=previous_notice
        frappe.set_user(actor)


@frappe.whitelist(methods=['GET'])
def history(order):
    row=frappe.get_doc('HSK Order',order);row.check_permission('read')
    if not flow.record(order):return []
    result=[]
    for event in ('created','paid','shipping','completed'):
        for channel in ('messenger_text','messenger_image','messenger_pdf','messenger_qr','email'):
            v=b.read_record('FlowNotice',order+':'+event+':'+channel)
            if v:
                status=frappe.db.get_value(s.MESSAGE,v.get('message'),'delivery_status') if v.get('message') else v['status']
                if v.get('email_queue'):status=frappe.db.get_value('Email Queue',v['email_queue'],'status') or status
                result.append({'key':v['key_id'],'event':event,'channel':channel,'status':status,'attempt':v['attempt'],'error':v.get('error') or v.get('reason')})
    return result


@frappe.whitelist(methods=['POST'])
def retry(order,key):
    flow.require_sales();frappe.get_doc('HSK Order',order).check_permission('read');value=b.read_record('FlowNotice',key,True)
    if not value or value.get('order')!=order:c.fail('Thông báo không thuộc đơn hàng.')
    if value['status'] not in ('Failed','Not Configured'):c.fail('Chỉ thử lại lỗi đã xác định; không gửi lại thông báo đang chờ hoặc chưa rõ kết quả.')
    if value['attempt']>=5:c.fail('Đã hết lượt thử; kiểm tra cấu hình trước.')
    value['status']='Queued';save(value);frappe.enqueue('hasaki_social_inbox.commerce_notifications.deliver',key=key,enqueue_after_commit=True,queue='short')
    return {'queued':True}


def format_vnd(value):return format(int(Decimal(str(value))),',').replace(',','.')+'đ'
