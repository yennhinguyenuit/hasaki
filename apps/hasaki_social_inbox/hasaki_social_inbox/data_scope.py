"""Describe observed CRM data, never infer Meta access level from token scopes."""

MESSAGE = (
    "Chỉ thống kê tin nhắn Meta đã chuyển tới webhook và được CRM lưu, trong phạm vi quyền đọc và bộ lọc đang chọn; "
    "bao gồm khách chưa có Contact, Lead, Deal hoặc Order. Đây không phải thống kê toàn bộ khách hàng của Facebook Page. "
    "Development / Standard Access có thể giới hạn tài khoản ngoài vai trò App; quyền tiếp nhận mọi khách chưa được xác minh."
)

def snapshot():
    return {"source": "received_webhooks", "message": MESSAGE,
            "includes_unlinked_customers": True, "all_page_customers_verified": False,
            "app_mode_verified": False, "advanced_access_verified": False,
            "verification_required": "Meta App Dashboard; granted token scopes do not prove Advanced Access"}
