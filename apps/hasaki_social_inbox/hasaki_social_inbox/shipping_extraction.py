"""Bounded, local Vietnamese rules. Suggestions never update CRM or checkout."""
import re
import unicodedata
import frappe
from hasaki_social_inbox import services as s, sales_checkout as checkout, quotations as q

LABELS={'recipient_name':'Người nhận','phone':'Điện thoại','email':'Email','address_line1':'Địa chỉ','ward':'Phường / Xã','district':'Quận / Huyện','city':'Tỉnh / Thành phố','shipping_note':'Ghi chú','payment_method':'Thanh toán'}


def phone(value):
    digits=re.sub(r'[^0-9+]','',value)
    if digits.startswith('+84'):digits='0'+digits[3:]
    elif digits.startswith('84') and len(digits)==11:digits='0'+digits[2:]
    return digits if re.fullmatch(r'0(?:[35789]\d{8}|2\d{9})',digits) else None


def parse(messages):
    candidates={};invalid=[]
    def add(field,value,mid):
        value=re.sub(r'\s+',' ',value).strip(' ,;:.\n')
        if not value:return
        if len(value)>1000:return
        candidates.setdefault(field,[])
        existing=next((x for x in candidates[field] if x['value'].casefold()==value.casefold()),None)
        if existing:existing['messages'].append(mid)
        else:candidates[field].append({'value':value,'messages':[mid]})
    for row in messages:
        text=row['text'];mid=row['name']
        for match in re.finditer(r'(?<![\w])(?:\+84|0|84)[\d .()-]{8,18}\d(?![\w])',text):
            value=phone(match.group())
            if value:add('phone',value,mid)
            else:invalid.append({'field':'phone','message':mid,'reason':'Số điện thoại cần kiểm tra lại'})
        for match in re.finditer(r'(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w.-])',text):add('email',match.group(),mid)
        if '@' in text and not re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',text):invalid.append({'field':'email','message':mid,'reason':'Email chưa đầy đủ'})
        name=re.search(r'(?:người nhận(?: hàng)?|tên người nhận|(?:mình|tôi|em|chị|anh)\s+(?:tên(?: là)?|là)|họ tên)\s*[:\-]?\s*([^,;.\n\d]{2,100})',text,re.I)
        if name:add('recipient_name',re.split(r'\s+(?:sđt|số điện thoại|điện thoại|địa chỉ)\b',name.group(1),flags=re.I)[0],mid)
        # Administrative components must be explicitly present. Never infer from ward names.
        patterns={
          'ward':r'((?:phường|xã|thị trấn|p\.)\s*[^,;\n]+)',
          'district':r'((?:quận|huyện|thị xã|q\.)\s*[^,;\n]+)',
          'city':r'((?:tỉnh|thành phố|tp\.?|t\.p\.?)\s*[^,;\n]+)',
        }
        for field,pattern in patterns.items():
            for match in re.finditer(pattern,text,re.I):
                value=re.split(r'\s+(?:sđt|điện thoại|email|ghi chú|thanh toán)\s*[:\-]',match.group(1),flags=re.I)[0]
                add(field,value,mid)
        address=re.search(r'(?:địa chỉ(?: giao hàng)?|giao (?:hàng )?(?:đến|tới)|gửi (?:hàng )?(?:đến|tới)|nhận (?:hàng )?tại)\s*[:\-]?\s*([^\n;]+)',text,re.I)
        if not address:
            address=re.search(r'^\s*((?:số\s+)?\d{1,5}(?:[/\-]\d{1,5})*\s+[^\d,;\n][^\n;]{4,})$',text,re.I)
        if address:
            line=re.split(r'[,;]\s*(?:phường|xã|thị trấn|quận|huyện|tỉnh|thành phố|tp\.?|p\.|q\.)',address.group(1),maxsplit=1,flags=re.I)[0]
            add('address_line1',line,mid)
        note=re.search(r'(?:ghi chú(?: giao hàng)?|lưu ý)\s*[:\-]\s*([^\n]+)',text,re.I)
        if note:add('shipping_note',note.group(1),mid)
        folded=''.join(ch for ch in unicodedata.normalize('NFD',text.lower()) if not unicodedata.combining(ch)).replace('đ','d')
        if re.search(r'\b(?:cod|thu tien khi (?:giao|nhan)|thanh toan khi nhan)\b',folded):add('payment_method','COD',mid)
        if re.search(r'\b(?:banking|chuyen khoan|tra truoc qua ngan hang)\b',folded):add('payment_method','Bank Transfer',mid)
    suggestions={key:values[-1]['value'] for key,values in candidates.items() if len(values)==1}
    ambiguous={key:values for key,values in candidates.items() if len(values)>1}
    return {'suggestions':suggestions,'evidence':candidates,'ambiguous':ambiguous,'invalid':invalid}


@frappe.whitelist(methods=['POST'])
def extract(conversation):
    doc=q.scope(conversation)
    rows=frappe.get_all(s.MESSAGE,filters={'conversation':doc.name,'direction':'Inbound'},fields=['name','message_content','edited_content','edit_version','sent_at'],order_by='sent_at desc, creation desc',limit=40)
    messages=[{'name':r.name,'text':((r.edited_content if r.edit_version else r.message_content) or '')[:4000]} for r in reversed(rows)]
    value=parse(messages);current=checkout.draft(doc)
    value.update(engine='local_rules',messages_checked=len(rows),labels=LABELS,
        conflicts={key:{'current':current[key],'suggested':suggested} for key,suggested in value['suggestions'].items() if current.get(key) and current[key]!=suggested},
        missing=[key for key in ('phone','address_line1','city') if not current.get(key) and not value['suggestions'].get(key)],
        confirmed_version=current.get('version',''),writes_performed=False)
    return value
