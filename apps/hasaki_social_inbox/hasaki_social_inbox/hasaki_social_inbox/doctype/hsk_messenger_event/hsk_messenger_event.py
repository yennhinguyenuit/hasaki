from frappe.model.document import Document
from hasaki_social_inbox.validation import require_internal

class HSKMessengerEvent(Document):
    def validate(self):
        require_internal(self)

    def on_trash(self):
        require_internal(self)
