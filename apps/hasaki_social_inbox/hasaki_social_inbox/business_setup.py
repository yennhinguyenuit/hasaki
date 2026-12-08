"""Opt-in five-department CRM02 rollout; never enroll historical transactions."""
import frappe
from pathlib import Path
import json
from hasaki_social_inbox import business_policy as p, crm02 as b


def migrate():
    if not p.permissions_enabled():return {'enabled':False}
    if frappe.session.user!='Administrator':frappe.throw('Chỉ quản trị viên được áp dụng phân quyền.',frappe.PermissionError)
    # Explicit rollout changes only an unset default; never rewrite old Deals.
    if not frappe.db.get_single_value('FCRM Settings','currency'):
        before=frappe.get_doc('FCRM Settings').as_dict()
        frappe.db.set_single_value('FCRM Settings','currency','VND')
        b.write_record('Configuration','default-currency-v1','FCRM Settings','FCRM Settings',{'field':'currency','before':before.get('currency'),'after':'VND','historical_deals_rewritten':False})
    manager=frappe.get_all('Has Role',filters={'role':'Sales Manager','parenttype':'User'},pluck='parent')
    manager=sorted(u for u in manager if frappe.db.get_value('User',u,'enabled') and not p.technical(u) and frappe.db.get_value('User',u,'crm_availability')=='Available')
    cashiers=sorted(set(frappe.get_all('Has Role',filters={'role':b.CASHIER,'parenttype':'User'},pluck='parent')))
    enabled_cashiers=[u for u in cashiers if frappe.db.get_value('User',u,'enabled')]
    if enabled_cashiers and not manager:frappe.throw('Cần Quản lý đang hoạt động trước khi bàn giao Thu ngân.')
    from frappe.desk.form.assign_to import _add,remove
    marker=Path(frappe.get_site_path('private','crm02_username_logins.json'))
    identities=json.loads(marker.read_text()).get('users',{}) if marker.exists() else {}
    preferred=identities.get('manager')
    transferred=[]
    for user in enabled_cashiers:
        work=frappe.get_all('ToDo',filters={'allocated_to':user,'status':'Open'},fields=['name','reference_type','reference_name'])
        # No guessing about work belonging to another module. Fail before writes.
        for task in work:
            if task.reference_type=='HSK Order':
                if not b.social_order(frappe.get_doc('HSK Order',task.reference_name)):
                    frappe.throw('Thu ngân còn việc ngoài CRM02; cần bàn giao riêng trước khi vô hiệu hóa.')
            elif task.reference_type=='CRM Task':
                if not b.task_metadata(task.reference_name):frappe.throw('Thu ngân còn công việc chưa xác định phạm vi CRM02.')
            else:frappe.throw('Thu ngân còn hồ sơ ngoài phạm vi tự động bàn giao.')
        fallback=preferred if preferred in manager else min(manager,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u))
        target=fallback
        for task in work:
            order=task.reference_name if task.reference_type=='HSK Order' else frappe.db.get_value('CRM Task',task.reference_name,'reference_docname')
            row=frappe.get_doc('HSK Order',order) if order and frappe.db.exists('HSK Order',order) else None
            owner=frappe.db.get_value('CRM Deal',row.deal,'deal_owner') if row and row.deal else None
            target=owner if owner and p.persona(owner)=='sales' and frappe.db.get_value('User',owner,'enabled') else fallback
            _add({'assign_to':[target],'doctype':task.reference_type,'name':task.reference_name,'description':'Bàn giao đối soát CRM02 sang Quản lý','notify':False})
            if task.reference_type=='CRM Task':
                row=frappe.get_doc('CRM Task',task.reference_name);row.assigned_to=target;row.save()
            remove(task.reference_type,task.reference_name,user)
            transferred.append(task.reference_type+':'+task.reference_name)
        for conv in frappe.get_all('HSK Social Conversation',filters={'assigned_to':user},pluck='name'):
            doc=frappe.get_doc('HSK Social Conversation',conv)
            if not doc.lead or not b.case(doc.lead):frappe.throw('Thu ngân còn hội thoại cũ cần Quản lý duyệt bàn giao.')
            from hasaki_social_inbox.services import internal
            doc.assigned_to=target;internal(doc).save()
            state=b.case(doc.lead,lock=True);state['assigned_to']=target;b.save_case(state)
        if frappe.db.exists('ToDo',{'allocated_to':user,'status':'Open'}) or frappe.db.exists('CRM Task',{'assigned_to':user,'status':['not in',['Done','Canceled']]}):
            frappe.throw('Chưa bàn giao hết việc đang mở của Thu ngân; không vô hiệu hóa.')
        b.write_record('RoleMigration',user,'User',user,{'to_user':target,'transferred':transferred,'at':str(frappe.utils.now_datetime())})
        # Native User API disables sessions, without a new identity or email.
        doc=frappe.get_doc('User',user);doc.enabled=0;doc.send_welcome_email=0;doc.save()
    # Remove only permission shares for CRM02 staff on CRM02-linked records.
    # Native scoped controllers remain the authority after assignment changes.
    cleaned=0
    for share in frappe.get_all('DocShare',filters={'share_doctype':['in',['CRM Lead','CRM Deal','Contact','HSK Order','HSK Payment','CRM Task','HSK Social Conversation','HSK Message Log','HSK Skin Profile']]},fields=['name','share_doctype','share_name','user']):
        if p.persona(share.user) in ('admin','manager',None):continue
        if not frappe.db.exists(share.share_doctype,share.share_name):continue
        row=frappe.get_doc(share.share_doctype,share.share_name)
        linked=(row.doctype in ('HSK Social Conversation','HSK Message Log','HSK Skin Profile')) or (row.doctype=='HSK Order' and b.social_order(row)) or (row.doctype=='HSK Payment' and b.social_order(frappe.get_doc('HSK Order',row.order))) or (row.doctype=='CRM Lead' and b.case(row.name)) or (row.doctype=='CRM Deal' and row.lead and b.case(row.lead)) or (row.doctype=='CRM Task' and b.task_metadata(row.name)) or (row.doctype=='Contact' and p._related_conversations('Contact',row.name))
        if not linked:continue
        valid=(p.message_allowed(row,share.user) if row.doctype=='HSK Message Log' else p.conversation_allowed(row,share.user) if row.doctype=='HSK Social Conversation' else p.document_permission(row,share.user,'read') is not False)
        values={'write':0,'share':0,'submit':0}
        if not valid:values['read']=0
        frappe.db.set_value('DocShare',share.name,values,update_modified=False);cleaned+=1
    # New consultation rules apply exclusively to signed CRM02 cases.
    rule='Hasaki CRM02 Intake Assignment'
    care=sorted(u for u in frappe.get_all('User',filters={'enabled':1,'user_type':'System User'},pluck='name') if p.persona(u)=='care')
    if p.enabled() and not __import__('hasaki_social_inbox.social_roles',fromlist=['enabled']).enabled() and care and not frappe.db.exists('Assignment Rule',rule):
        frappe.get_doc({'doctype':'Assignment Rule','name':rule,'document_type':'CRM Lead','description':'CRM02 consultation only; native Available assignment','assign_condition':'source in ("Facebook", "Web Form")','rule':'Round Robin','priority':110,'users':[{'user':u} for u in care],'assignment_days':[{'day':d} for d in ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')]}).insert()
    marker=Path(frappe.get_site_path('private','crm02_username_logins.json'))
    names={'marketing':'Nhân viên Marketing','cskh':'Chuyên viên chăm sóc khách hàng','sales':'Chuyên viên kinh doanh','warehouse':'Nhân viên giao nhận','manager':'Quản lý kinh doanh'}
    identities=json.loads(marker.read_text()).get('users',{}) if marker.exists() else {}
    for department,name in names.items():
        user=identities.get(department)
        if user and frappe.db.exists('User',user):
            doc=frappe.get_doc('User',user)
            if doc.first_name!=name or doc.last_name or doc.language!='vi':
                doc.first_name=name;doc.last_name='';doc.language='vi';doc.send_welcome_email=0;doc.save()
    frappe.db.set_single_value('System Settings','language','vi')
    configure_deal_views(identities)
    from hasaki_social_inbox import social_flow
    for order in frappe.get_all('HSK Order',filters={'status':['in',['Processing','Shipping']],'integration_key':['like','social:%']},pluck='name'):
        social_flow.sync_deal_stage(frappe.get_doc('HSK Order',order))
    frappe.clear_cache()
    return {'enabled':True,'cashiers_disabled':len(enabled_cashiers),'work_transferred':len(transferred),'shares_normalized':cleaned}


def configure_deal_views(identities):
    fields=[('Tên khách hàng','lead_name','Data',None,'13rem'),('Giá trị cơ hội','deal_value','Currency',None,'10rem'),('Trạng thái','status','Link','CRM Deal Status','11rem'),('Người phụ trách','deal_owner','Link','User','12rem'),('Email','email','Data',None,'12rem'),('Điện thoại','mobile_no','Data',None,'11rem')]
    columns=[dict(label=label,key=key,type=kind,width=width,**({'options':options} if options else {})) for label,key,kind,options,width in fields]
    rows=list(dict.fromkeys(['name','currency','first_name','last_name','modified','_assign']+[x[1] for x in fields]))
    for department in ('sales','manager'):
        user=identities.get(department)
        if not user or not frappe.db.exists('User',user):continue
        label='Cơ hội khách hàng Hasaki'
        existing=frappe.db.exists('CRM View Settings',{'dt':'CRM Deal','user':user,'label':label})
        other=frappe.db.exists('CRM View Settings',{'dt':'CRM Deal','user':user,'type':'list','is_standard':1,'label':['!=',label]})
        if existing:
            view=frappe.get_doc('CRM View Settings',existing)
            if not view.is_standard and not other:view.is_standard=1;view.save()
            continue
        frappe.get_doc({'doctype':'CRM View Settings','label':label,'user':user,'dt':'CRM Deal','type':'list','route_name':'Deals','is_default':1,'is_standard':0 if other else 1,'public':0,'load_default_columns':0,'filters':'{}','order_by':'modified desc','columns':json.dumps(columns,ensure_ascii=False),'rows':json.dumps(rows)}).insert()
