import json, frappe

def upsert(dt, name, data, errs):
    try:
        doc = frappe.get_doc(dt, name) if frappe.db.exists(dt, name) else frappe.new_doc(dt)
        for k, v in data.items(): doc.set(k, v)
        doc.flags.ignore_permissions = True
        doc.save()
        return doc.name
    except Exception as e:
        errs.append(f"{dt} {name}: {e}")
        return None

def run():
    m, errs = "Hasaki Reporting", []
    o_fld = next((f for f in ("grand_total","total_amount","net_total","total","amount") if f in {x.fieldname for x in frappe.get_meta("HSK Order").fields}), None)
    cards = [
        {"label":"Tong Chi Phi Marketing (CAC)","type":"Document Type","document_type":"HSK Cost Entry","function":"Sum","aggregate_function_based_on":"amount","filters_json":'[["HSK Cost Entry","cost_type","=","Marketing",false]]',"is_public":1,"color":"#2563EB","module":m},
        {"label":"Tong Chi Phi Van Hanh (ABC)","type":"Document Type","document_type":"HSK Cost Entry","function":"Sum","aggregate_function_based_on":"amount","filters_json":'[["HSK Cost Entry","cost_type","=","Operations",false]]',"is_public":1,"color":"#EA580C","module":m},
        {"label":"Tong Chi Phi CRM","type":"Document Type","document_type":"HSK Cost Entry","function":"Sum","aggregate_function_based_on":"amount","filters_json":"[]","is_public":1,"color":"#7C3AED","module":m},
    ]
    if o_fld: cards.insert(0, {"label":"Tong Doanh Thu (HSK Order)","type":"Document Type","document_type":"HSK Order","function":"Sum","aggregate_function_based_on":o_fld,"filters_json":"[]","is_public":1,"color":"#16A34A","module":m})
    cnames = [x for x in (upsert("Number Card", c["label"], c, errs) for c in cards) if x]
    charts = [
        {"chart_name":"Co cau Chi phi ABC","chart_type":"Group By","type":"Donut","document_type":"HSK Cost Entry","group_by_type":"Sum","group_by_based_on":"activity","aggregate_function_based_on":"amount","filters_json":'[["HSK Cost Entry","cost_type","=","Operations",false]]',"timeseries":0,"is_public":1,"module":m},
        {"chart_name":"Chi phi Marketing theo Kenh","chart_type":"Group By","type":"Bar","document_type":"HSK Cost Entry","group_by_type":"Sum","group_by_based_on":"channel","aggregate_function_based_on":"amount","filters_json":'[["HSK Cost Entry","cost_type","=","Marketing",false]]',"timeseries":0,"is_public":1,"module":m},
        {"chart_name":"Bien dong Chi phi theo Thang","chart_type":"Sum","type":"Line","document_type":"HSK Cost Entry","based_on":"posting_date","value_based_on":"amount","timespan":"Last Year","time_interval":"Monthly","timeseries":1,"filters_json":"[]","is_public":1,"color":"#7C3AED","module":m},
        {"chart_name":"CAC theo Kenh Tiep Nhan","chart_type":"Report","type":"Bar","report_name":"CAC by Channel","use_report_chart":0,"x_field":"channel","y_axis":[{"y_field":"cac","color":"#2563EB"}],"filters_json":"{}","dynamic_filters_json":"{}","is_public":1,"module":m},
    ]
    chnames = [x for x in (upsert("Dashboard Chart", ch["chart_name"], ch, errs) for ch in charts) if x]
    db_name = "Hasaki Cost Dashboard"
    upsert("Dashboard", db_name, {"dashboard_name":db_name,"module":m,"cards":[{"card":c} for c in cnames],"charts":[{"chart":ch,"width":"Half"} for ch in chnames]}, errs)
    ws = "Hasaki Cost Analytics"
    sc = [
        {"label":"Customer CLV","type":"Report","link_to":"Customer CLV"},
        {"label":"Cost to Serve","type":"Report","link_to":"Cost to Serve"},
        {"label":"CAC by Channel","type":"Report","link_to":"CAC by Channel"},
        {"label":"ABC Activity Cost","type":"Report","link_to":"ABC Activity Cost"},
        {"label":"HSK Cost Entry","type":"DocType","link_to":"HSK Cost Entry","doc_view":"List"},
        {"label":"Hasaki Cost Dashboard","type":"Dashboard","link_to":db_name},
    ]
    blocks = [{"id":"h1","type":"header","data":{"text":"<span class='h4'><b>Tong quan Chi phi, ABC & CLV</b></span>","col":12}}]
    blocks += [{"id":f"nc{i}","type":"number_card","data":{"number_card_name":c,"col":3}} for i,c in enumerate(cnames)]
    blocks += [{"id":"h2","type":"header","data":{"text":"<span class='h4'><b>Bieu do Phan tich</b></span>","col":12}}]
    blocks += [{"id":f"ch{i}","type":"chart","data":{"chart_name":ch,"col":6}} for i,ch in enumerate(chnames)]
    blocks += [{"id":"h3","type":"header","data":{"text":"<span class='h4'><b>Bao cao & Du lieu</b></span>","col":12}}]
    blocks += [{"id":f"sc{i}","type":"shortcut","data":{"shortcut_name":s["label"],"col":4}} for i,s in enumerate(sc)]
    upsert("Workspace", ws, {"label":ws,"title":ws,"module":m,"public":1,"for_user":"","is_hidden":0,"icon":"chart","number_cards":[{"number_card_name":c,"label":c} for c in cnames],"charts":[{"chart_name":ch,"label":ch} for ch in chnames],"shortcuts":sc,"content":json.dumps(blocks)}, errs)
    frappe.db.commit()
    return {"cards": cnames, "charts": chnames, "workspace": ws, "dashboard": db_name, "errors": errs}
