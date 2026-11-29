"""Hasaki identity via supported CRM settings; no core or schema changes."""
import re
import frappe

ASSET = "/assets/hasaki_social_inbox/branding/"
BRAND = {"brand_name": "Hasaki CRM", "brand_logo": ASSET + "hasaki-icon.png", "favicon": ASSET + "hasaki-favicon.png"}

def apply(force=False):
    if not frappe.db.exists("DocType", "FCRM Settings"):
        return {"applied": False, "reason": "crm_settings_unavailable"}
    doc = frappe.get_single("FCRM Settings")
    # Keep a logo/name deliberately customized through native CRM Settings.
    def managed(key, old):
        if not old or force:
            return True
        if key == "brand_name":
            return old in ("CRM", "Frappe CRM", "Hasaki CRM")
        return str(old).startswith(("/assets/crm/", ASSET))
    changed = [key for key, value in BRAND.items() if doc.get(key) != value and managed(key, doc.get(key))]
    preserved = [key for key, value in BRAND.items() if doc.get(key) != value and key not in changed]
    if changed:
        for key in changed:
            doc.set(key, BRAND[key])
        doc.save(ignore_permissions=True)
    return {"applied": True, "changed_fields": changed, "preserved_custom_fields": preserved}

def html_identity(html):
    """Replace only CRM shell metadata; preserve authentication and core assets."""
    html = re.sub(r"<title>.*?</title>", "<title>Hasaki CRM</title>", html, count=1, flags=re.S)
    html = re.sub(r'(<meta\s+name="apple-mobile-web-app-title"\s+content=")[^"]*("\s*/?>)', r'\g<1>Hasaki CRM\2', html)
    html = re.sub(r'<link\b[^>]*rel="(?:icon|shortcut icon|apple-touch-icon|apple-touch-startup-image|manifest)"[^>]*>', '', html, flags=re.S)
    html = re.sub(r'<meta\b[^>]*name="theme-color"[^>]*>', '', html)
    metadata = ('<meta name="theme-color" content="#006b44">'
                '<link rel="icon" type="image/png" href="' + BRAND['favicon'] + '">'
                '<link rel="apple-touch-icon" href="' + BRAND['brand_logo'] + '">'
                '<link rel="manifest" href="' + ASSET + 'manifest.webmanifest">')
    return html.replace('</head>', metadata + '</head>')


@frappe.whitelist()
def get_apps():
    """Keep native app permissions/routes, brand the CRM entry only."""
    from frappe.apps import get_apps as native_get_apps
    rows = native_get_apps()
    return [dict(row, title="Hasaki CRM", logo=BRAND["brand_logo"])
            if row.get("name") == "crm" else dict(row)
            for row in rows if row.get("name") != "hasaki_social_inbox"]


SITE_BRAND = {"app_name": "Hasaki CRM", "title_prefix": "Hasaki CRM", "app_logo": ASSET + "hasaki-icon.png", "favicon": ASSET + "hasaki-favicon.png"}

def apply_website():
    """Public login/favicon must use public brand assets, never private uploads."""
    if not frappe.db.exists("DocType", "Website Settings"):
        return {"applied": False, "reason": "website_settings_unavailable"}
    doc = frappe.get_single("Website Settings")
    changed = [key for key, value in SITE_BRAND.items() if doc.get(key) != value and
               (not doc.get(key) or doc.get(key) in ("Frappe", "Frappe CRM", "CRM") or
                str(doc.get(key)).startswith(("/assets/frappe/", ASSET)))]
    if changed:
        for key in changed:
            doc.set(key, SITE_BRAND[key])
        doc.save(ignore_permissions=True)
    return {"applied": True, "changed_fields": changed}

def apply_all():
    return {"crm": apply(), "website": apply_website()}
