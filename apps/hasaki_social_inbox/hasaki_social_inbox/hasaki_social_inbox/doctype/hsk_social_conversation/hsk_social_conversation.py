from frappe.model.document import Document
from hasaki_social_inbox.validation import validate_document

class HSKSocialConversation(Document):
    def validate(self):
        validate_document(self)

    def on_trash(self):
        from hasaki_social_inbox.validation import require_internal
        require_internal(self)
