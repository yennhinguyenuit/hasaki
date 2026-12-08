"""Private, encrypted provider configuration. No secrets in boot/HTML or GET API."""
import json
import os
import re
import secrets
from functools import wraps
from pathlib import Path
import requests
import frappe
from frappe.utils import cint, now
from frappe.utils.password import encrypt, decrypt

SECRET_FIELDS = ("verify_token", "app_secret", "access_token")

def require_admin():
    if frappe.session.user == "Guest" or (frappe.session.user != "Administrator" and "System Manager" not in frappe.get_roles()):
        frappe.throw("System Manager access required", frappe.PermissionError)

def guarded(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        try:
            return fn(*args,**kwargs)
        except frappe.PermissionError:
            raise
        except Exception:
            # No exception snapshot containing credential-bearing form/body.
            frappe.logger("hasaki_social_inbox").error("Messenger Settings operation failed")
            frappe.local.response["http_status_code"]=500
            return {"ok":False,"message":"Không thể xử lý cấu hình bảo mật. Kiểm tra quyền file và encryption key trên server."}
    return wrapped

def settings_path():
    return Path(frappe.get_site_path("private", "hasaki_messenger_settings.json"))

def read_storage():
    p=settings_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def private_config():
    data=read_storage()
    result={k:v for k,v in data.items() if not k.endswith("_encrypted")}
    for field in SECRET_FIELDS:
        value=data.get(field+"_encrypted")
        if value:result[field]=decrypt(value)
    return result

def write_storage(data):
    path=settings_path();path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+"."+secrets.token_hex(8)+".tmp")
    try:
        fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(data,stream,ensure_ascii=False,indent=2)
            stream.write("\n");stream.flush();os.fsync(stream.fileno())
        os.replace(temp,path);os.chmod(path,0o600)
    finally:
        if temp.exists():temp.unlink()

def initialize():
    """Explicit local setup; generate once, never rotate an existing token."""
    with frappe.cache.lock("hasaki-messenger-settings",timeout=15,blocking_timeout=5):
        data=read_storage()
        if not data.get("verify_token_encrypted"):
            data["verify_token_encrypted"]=encrypt(secrets.token_urlsafe(32))
            data.setdefault("enabled",1)
            data.setdefault("allow_live_send",0)
            data.setdefault("graph_version","")
            data["updated_at"]=now();data["updated_by"]=frappe.session.user
            write_storage(data)
    return {"initialized":True,"verify_token_present":bool(data.get("verify_token_encrypted")),"live_send_enabled":bool(data.get("allow_live_send"))}

def no_store():
    frappe.flags.social_settings_no_store=True

def protect_response(response, request):
    path=request.path
    if path in ("/hasaki-messenger-settings","/hasaki-messenger","/hasaki-zalo") or path.startswith("/api/method/hasaki_social_inbox."):
        response.headers["Cache-Control"]="no-store, private"
        response.headers["Pragma"]="no-cache"
        response.headers["Referrer-Policy"]="no-referrer"
        response.headers["X-Content-Type-Options"]="nosniff"

def summary():
    from hasaki_social_inbox.data_scope import snapshot
    data=read_storage()
    return {"data_scope":snapshot(),"page_id":data.get("account_id",""),"app_id":data.get("app_id",""),
        "graph_version":data.get("graph_version",""),"enabled":bool(cint(data.get("enabled"))),
        "allow_live_send":bool(cint(data.get("allow_live_send"))),
        "app_secret_set":bool(data.get("app_secret_encrypted")),"access_token_set":bool(data.get("access_token_encrypted")),
        "verify_token_set":bool(data.get("verify_token_encrypted")),"updated_at":data.get("updated_at"),
        "last_connection_check":data.get("last_connection_check"),
        "last_capability_check":data.get("last_capability_check"),"public_callback_url":data.get("public_callback_url"),
        "local_endpoint":"/api/method/hasaki_social_inbox.webhooks.messenger",
        "public_path":"/webhooks/messenger"}

@frappe.whitelist(methods=["GET"])
def get_settings():
    require_admin();no_store()
    return summary()

def invalid(message):
    frappe.local.response["http_status_code"]=400
    return {"ok":False,"message":message}

@frappe.whitelist(methods=["POST"])
@guarded
def save_settings(page_id="",app_id="",app_secret="",access_token="",graph_version="",enabled=1,allow_live_send=0):
    require_admin();no_store()
    # Return validation results instead of logging request bodies via exceptions.
    for value in (page_id,app_id,app_secret,access_token,graph_version):
        if not isinstance(value,str):return invalid("Các trường cấu hình phải là chuỗi.")
    page_id=page_id.strip();app_id=app_id.strip();graph_version=graph_version.strip()
    for value in (page_id,app_id):
        if value and not re.fullmatch(r"[0-9]{1,50}",value):return invalid("Page ID và App ID chỉ gồm chữ số.")
    if graph_version and not re.fullmatch(r"v[0-9]+\.[0-9]+",graph_version):return invalid("API version có dạng v27.0; chọn bản được Meta hỗ trợ.")
    for value in (app_secret,access_token):
        if value and (len(value)>4096 or len(value)<16 or not value.isascii() or any(c.isspace() for c in value)):
            return invalid("Secret/token không đúng định dạng; không nhập khoảng trắng.")
    with frappe.cache.lock("hasaki-messenger-settings",timeout=15,blocking_timeout=5):
        data=read_storage()
        if not data.get("verify_token_encrypted"):return invalid("Chưa khởi tạo Verify Token trên server.")
        # Never overwrite encrypted secrets with UI placeholders or blank inputs.
        for field,value in (("app_secret",app_secret),("access_token",access_token)):
            if value:data[field+"_encrypted"]=encrypt(value)
        live=bool(cint(allow_live_send));active=bool(cint(enabled))
        if live and not (active and page_id and app_id and graph_version and data.get("app_secret_encrypted") and data.get("access_token_encrypted")):
            return invalid("Cần đủ cấu hình trước khi bật gửi thật.")
        data.update(account_id=page_id,app_id=app_id,graph_version=graph_version,enabled=int(active),allow_live_send=int(live),updated_at=now(),updated_by=frappe.session.user)
        data.pop("last_connection_check",None)
        data.pop("last_capability_check",None)
        write_storage(data)
    return {"ok":True,"settings":summary()}

@frappe.whitelist(methods=["POST"])
@guarded
def reveal_verify_token():
    require_admin();no_store()
    data=private_config()
    if not data.get("verify_token"):return invalid("Chưa khởi tạo Verify Token.")
    return {"verify_token":data["verify_token"]}

@frappe.whitelist(methods=["POST"])
@guarded
def check_connection():
    """Read-only Meta identity check; never sends a message or subscribes a Page."""
    require_admin();no_store()
    cfg=private_config()
    if not all(cfg.get(k) for k in ("account_id","app_id","access_token","graph_version")):
        return invalid("Lưu Page ID, App ID, Page Access Token và API version trước.")
    if not re.fullmatch(r"v[0-9]+\.[0-9]+",cfg["graph_version"]):return invalid("API version không hợp lệ.")
    ok=False;code="provider_unavailable"
    try:
        response=requests.get("https://graph.facebook.com/"+cfg["graph_version"]+"/me",
            headers={"Authorization":"Bearer "+cfg["access_token"]},params={"fields":"id"},timeout=(5,15),allow_redirects=False)
        if 200<=response.status_code<300:
            payload=response.json();ok=str(payload.get("id"))==cfg["account_id"]
            code="page_identity_verified" if ok else "page_identity_mismatch"
        else:
            from hasaki_social_inbox.provider_health import classify_response
            code=classify_response(response,cfg)
    except (requests.RequestException,ValueError,TypeError,AttributeError):pass
    check={"ok":ok,"code":code,"checked_at":now(),"messaging_permissions_verified":False,"message_sent":False}
    with frappe.cache.lock("hasaki-messenger-settings",timeout=15,blocking_timeout=5):
        data=read_storage();data["last_connection_check"]=check;write_storage(data)
    return check

@frappe.whitelist(methods=["POST"])
def check_capabilities():
    from hasaki_social_inbox.meta_checks import check_capabilities as check
    return check()

@frappe.whitelist(methods=["POST"])
@guarded
def rotate_verify_token():
    """Explicit admin action. Never changes Page/App credentials or send flags."""
    require_admin();no_store()
    with frappe.cache.lock("hasaki-messenger-settings",timeout=15,blocking_timeout=5):
        data=read_storage()
        data["verify_token_encrypted"]=encrypt(secrets.token_urlsafe(32))
        data["verify_token_rotated_at"]=now()
        data["updated_at"]=now();data["updated_by"]=frappe.session.user
        write_storage(data)
    return {"rotated":True,"token_returned":False,"get_token_from_settings":True}
