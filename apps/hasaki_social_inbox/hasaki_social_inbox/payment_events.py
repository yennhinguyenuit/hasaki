"""Authenticated payment event boundary; no public bank webhook/provider yet."""
from dataclasses import dataclass
from decimal import Decimal
import hashlib,json,uuid
import frappe
from frappe.utils import get_datetime,now_datetime
from hasaki_social_inbox import services as s,commerce as c,crm02 as b,payments as pay,social_flow as flow


@dataclass(frozen=True)
class VerifiedSource:
    source:str
    test:bool

# Server-owned adapters only. Adding a bank later requires explicit signature
# verification + mapping before calling _process. User payload cannot choose one.
PROVIDERS={}


def accept_provider(provider,raw,headers):
    if provider not in PROVIDERS:frappe.throw('Payment provider chưa được cấu hình.',frappe.PermissionError)
    payload=PROVIDERS[provider].verify_and_map(raw,headers)
    return _process(payload,VerifiedSource(provider,False))


def _process(payload,source):
    if not flow.enabled() or frappe.session.user!='Administrator' or not isinstance(source,VerifiedSource):frappe.throw('Verified server payment context required.',frappe.PermissionError)
    if not ((source.source=='simulator' and source.test and frappe.conf.get('hasaki_social_payment_simulation')) or (source.source in PROVIDERS and not source.test)):
        frappe.throw('Nguồn thanh toán chưa xác thực.',frappe.PermissionError)
    required=('event_id','transaction_id','reference','amount','currency','occurred_at','status')
    if not isinstance(payload,dict) or any(k not in payload for k in required):c.fail('Thiếu thông tin sự kiện thanh toán.')
    for key in ('event_id','transaction_id','reference','currency','status'):
        if not isinstance(payload[key],str) or not 0<len(payload[key])<=140:c.fail('Định danh sự kiện không hợp lệ.')
    event_key=source.source+':'+payload['event_id'];tx=payload['transaction_id'];digest=hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
    with frappe.cache.lock('flow-payment-tx-'+s.key(tx),timeout=60,blocking_timeout=10):
      with s.inbound_transaction('Facebook'):
        existing=b.read_record('PaymentEvent',event_key,True)
        if existing:
            if existing.get('digest')!=digest:return {'status':'Rejected','reason':'event_id_conflict','duplicate':True}
            return dict(existing,duplicate=True)
        order=frappe.db.get_value('HSK Order',{'name':payload['reference']},'name')
        if not order:
            # An explicit reference can also be a stored checkout request ID.
            order=frappe.db.get_value('HSK Order',{'external_order_id':payload['reference'],'source_channel':'Manual'},'name')
        row=frappe.get_doc('HSK Order',order,for_update=True) if order else None;value=flow.record(order) if order else None
        reason=None
        if not row or not value:reason='unmatched_order'
        elif value['payment_method']!='Bank Transfer':reason='not_banking'
        elif source.test and not value['is_test']:reason='test_event_for_live_order'
        elif bool(payload.get('metadata',{}).get('test'))!=source.test:reason='test_metadata_mismatch'
        elif payload['currency']!='VND' or row.currency!='VND':reason='currency_mismatch'
        elif payload['status']!='Success':reason='transaction_not_successful'
        elif source.test and not tx.startswith('TEST-'):reason='invalid_test_transaction'
        if not reason:
            try:
                amount=c.amount(payload['amount']);when=get_datetime(payload['occurred_at'])
                if amount<=0:reason='invalid_amount'
                elif when>now_datetime() or when<get_datetime(row.order_date):reason='invalid_transaction_time'
            except (frappe.ValidationError,ValueError,TypeError):reason='invalid_amount_or_time'
        previous_tx=b.read_record('PaymentTransaction',tx,True)
        if not reason and previous_tx:
            if previous_tx.get('order')==order and previous_tx.get('amount')==str(amount):
                result={'event_id':payload['event_id'],'transaction_id':tx,'order':order,'status':'Duplicate','source':source.source,'digest':digest,'test':source.test}
                b.write_record('PaymentEvent',event_key,'HSK Order',order,result);return dict(result,duplicate=True)
            reason='transaction_id_conflict'
        if not reason:
            rows,paid,left=pay.totals(row)
            if amount>left:reason='overpayment'
            pending=[p for p in rows if p.status=='Pending']
            if len(pending)!=1:reason='pending_payment_mismatch'
        result={'event_id':payload['event_id'],'transaction_id':tx,'order':order,'source':source.source,'test':source.test,'digest':digest,
            'status':'Rejected' if reason else 'Applied','reason':reason,'processed_at':str(now_datetime())}
        if reason:
            b.write_record('PaymentEvent',event_key,'HSK Order' if order else 'DocType',order or 'HSK Payment',result);return result
        # Reserving the unique signed transaction + native parent row lock makes
        # cross-event/provider retries atomic with the actual receipt and task.
        b.write_record('PaymentTransaction',tx,'HSK Order',order,{'order':order,'amount':str(amount),'event':event_key,'source':source.source})
        prior=frappe.flags.get('hsk_verified_payment_event');frappe.flags.hsk_verified_payment_event=order
        try:
            receipt=pay.confirm_payment(value['conversation'],order,pending[0].name,str(amount),'Bank Transfer',tx,str(when),s.key('payment-event',event_key)[:32],
                'Sự kiện thanh toán '+source.source,1)
        finally:frappe.flags.hsk_verified_payment_event=prior
        result.update(receipt=receipt['receipt'],amount=str(amount),remaining=receipt['remaining'])
        b.write_record('PaymentEvent',event_key,'HSK Order',order,result)
        return result


@frappe.whitelist(methods=['POST'])
def simulate(order,scenario='full',amount='',event_id='',transaction_id='',currency='VND'):
    if frappe.session.user!='Administrator' or not frappe.conf.get('hasaki_social_payment_simulation') or not flow.enabled():frappe.throw('Chỉ Administrator trên site thực hành được mô phỏng.',frappe.PermissionError)
    value=flow.record(order)
    if not value or not value['is_test'] or value['payment_method']!='Bank Transfer':frappe.throw('Chỉ chọn đơn Banking TEST đã tạo bằng luồng thực hành.',frappe.PermissionError)
    if scenario not in ('full','partial','replay','wrong_order','failed','wrong_currency'):c.fail('Kịch bản không hợp lệ.')
    if scenario=='replay':
        marker=b.read_record('LastSimulatedEvent',order)
        if not marker:c.fail('Chưa có sự kiện để gửi lại.')
        return _process(marker['payload'],VerifiedSource('simulator',True))
    row=frappe.get_doc('HSK Order',order);_,_,left=pay.totals(row)
    received=c.amount(amount) if str(amount).strip() else (left/2 if scenario=='partial' else left)
    payload={'event_id':event_id or uuid.uuid4().hex,'transaction_id':transaction_id or 'TEST-'+uuid.uuid4().hex,
        'reference':'UNMATCHED-'+uuid.uuid4().hex if scenario=='wrong_order' else order,'amount':str(received),
        'currency':'USD' if scenario=='wrong_currency' else currency,'occurred_at':str(now_datetime()),'status':'Failed' if scenario=='failed' else 'Success','metadata':{'test':True}}
    result=_process(payload,VerifiedSource('simulator',True))
    b.write_record('LastSimulatedEvent',order,'HSK Order',order,{'payload':payload},replace=True)
    return result


@frappe.whitelist(methods=['GET'])
def simulation_orders():
    if frappe.session.user!='Administrator' or not frappe.conf.get('hasaki_social_payment_simulation'):frappe.throw('Administrator required',frappe.PermissionError)
    rows=frappe.get_all('HSK Order',filters={'status':['in',['Pending','Processing','Shipping']]},fields=['name','grand_total','payment_status'],limit=1000,order_by='creation desc')
    return [r for r in rows if (v:=flow.record(r.name)) and v['is_test'] and v['payment_method']=='Bank Transfer']
