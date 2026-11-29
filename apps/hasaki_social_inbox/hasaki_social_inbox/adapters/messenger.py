"""Facebook Messenger adapter: own authentication, payload and normalization."""
import hashlib, hmac, re, json
import requests

def verify(raw, signature, secret):
    if not isinstance(signature,str) or not re.fullmatch(r"sha256=[0-9a-f]{64}",signature):
        return False
    expected="sha256="+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected,signature)

def send_pdf(cfg, recipient, content, filename, metadata):
    """Upload bytes directly to Meta; CRM/private files remain inaccessible publicly."""
    headers={"Authorization":"Bearer "+cfg["access_token"]}
    base="https://graph.facebook.com/"+cfg["graph_version"]+"/"+str(cfg["account_id"])
    try:
        upload=requests.post(base+"/message_attachments",headers=headers,
            data={"message":json.dumps({"attachment":{"type":"file","payload":{"is_reusable":False}}})},
            files={"filedata":(filename,content,"application/pdf")},timeout=(5,30),allow_redirects=False)
        if not 200<=upload.status_code<300:
            return {"status":"Failed","error":"attachment_upload_rejected"}
        attachment=upload.json().get("attachment_id")
        if not isinstance(attachment,str) or not attachment.isdigit():
            return {"status":"Failed","error":"attachment_upload_unconfirmed"}
        response=requests.post(base+"/messages",headers=headers,json={"recipient":{"id":recipient},
            "messaging_type":"RESPONSE","message":{"metadata":metadata,
            "attachment":{"type":"file","payload":{"attachment_id":attachment}}}},
            timeout=(5,20),allow_redirects=False)
        if not 200<=response.status_code<300:
            from hasaki_social_inbox.provider_health import classify_response
            return {"status":"Failed","error":classify_response(response,cfg)}
        mid=response.json().get("message_id")
        return {"status":"Sent","id":str(mid)[:255]} if mid else {"status":"Pending","error":"delivery_unknown"}
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return {"status":"Pending","error":"delivery_unknown"}


def send(cfg, recipient, content, metadata=None):
    url="https://graph.facebook.com/"+cfg["graph_version"]+"/"+str(cfg["account_id"])+"/messages"
    message={"text":content}
    if metadata:message["metadata"]=metadata
    response=requests.post(url,headers={"Authorization":"Bearer "+cfg["access_token"]},
        json={"recipient":{"id":recipient},"messaging_type":"RESPONSE","message":message},
        timeout=(5,20),allow_redirects=False)
    if not 200 <= response.status_code < 300:
        from hasaki_social_inbox.provider_health import classify_response
        return {"status":"Failed","error":classify_response(response,cfg)}
    mid=response.json().get("message_id")
    return {"status":"Sent","id":str(mid)[:255]} if mid else {"status":"Pending","error":"delivery_unknown"}
