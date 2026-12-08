"""Run on an installed site without Frappe fixtures or master-data mutations."""
import hashlib, hmac, io, json, unittest, uuid
from unittest.mock import patch, Mock
import requests
import frappe
from hasaki_social_inbox import services as s, adapters as a
from hasaki_social_inbox.api import messenger, zalo

class InboxTests(unittest.TestCase):
    def setUp(self):
        self.original_user=frappe.session.user
        self.original_demo=frappe.conf.get("hasaki_social_demo_enabled")
        self.provider={k:frappe.conf.get(k) for k in ("hasaki_messenger","hasaki_zalo")}
        frappe.set_user("Administrator")
        frappe.conf.hasaki_social_demo_enabled=1
        self.uid="social-test-"+uuid.uuid4().hex
        frappe.db.savepoint("inbox_test")

    def tearDown(self):
        frappe.db.rollback(save_point="inbox_test")
        frappe.conf.hasaki_social_demo_enabled=self.original_demo
        for k,v in self.provider.items(): frappe.conf[k]=v
        frappe.set_user(self.original_user)

    def receive(self, channel="Facebook", user=None, event="event-1", content="Demo inbound"):
        return s.demo_receive(channel,user or self.uid,content,event)

    def test_schema_and_optional_link(self):
        for dt in (s.CONVERSATION,s.MESSAGE):
            self.assertFalse(frappe.get_meta(dt).istable)
            self.assertEqual(frappe.get_meta(dt).module,"Hasaki Social Inbox")
        self.assertEqual(frappe.get_meta(s.CONVERSATION).has_field("consultation_request"),bool(frappe.db.exists("DocType","HSK Consultation Request")))

    def test_demo_contract_and_no_contact_creation(self):
        before=frappe.db.count("Contact")
        r=self.receive(); d=frappe.get_doc(s.CONVERSATION,r["conversation"])
        self.assertEqual(d.platform,"Demo");self.assertEqual(d.demo_channel,"Facebook")
        self.assertEqual(d.provider_account_id,"demo-facebook")
        self.assertFalse(d.customer); self.assertEqual(before,frappe.db.count("Contact"))

    def test_inbound_replay(self):
        first=self.receive(); second=self.receive()
        self.assertEqual(first["message"],second["message"]);self.assertFalse(second["created"])
        self.assertEqual(frappe.db.count(s.MESSAGE,{"conversation":first["conversation"]}),1)

    def test_replay_conflicting_content_rejected(self):
        self.receive()
        with self.assertRaises(frappe.ValidationError): self.receive(content="different")

    def test_removed_zalo_cannot_ingest_or_create_records(self):
        before=frappe.db.count(s.CONVERSATION)
        with self.assertRaises(frappe.PermissionError):self.receive('Zalo')
        self.assertEqual(frappe.db.count(s.CONVERSATION),before)

    def test_history_cross_channel_denied(self):
        r=self.receive()
        with self.assertRaises(frappe.PermissionError): zalo.history(r["conversation"])

    def test_send_cross_channel_denied(self):
        r=self.receive()
        with self.assertRaises(frappe.PermissionError): zalo.send(r["conversation"],"Hello","id")

    def test_update_cross_channel_denied(self):
        r=self.receive()
        with self.assertRaises(frappe.PermissionError): zalo.update(r["conversation"],status="Closed")

    def test_live_filter_excludes_demo(self):
        r=self.receive()
        self.assertNotIn(r["conversation"],[d.name for d in messenger.conversations(mode="Live",search=self.uid)])

    def test_invalid_mode(self):
        with self.assertRaises(frappe.ValidationError): messenger.conversations(mode="all")

    def test_outbound_demo_no_network_and_replay(self):
        r=self.receive()
        with patch.object(requests,"post",side_effect=AssertionError("network forbidden")):
            first=messenger.send(r["conversation"],"Hello","request-1")
            second=messenger.send(r["conversation"],"Hello","request-1")
        self.assertTrue(first["demo"]);self.assertTrue(second["duplicate"])
        self.assertEqual(first["name"],second["name"]);self.assertEqual(first["delivery_status"],"Sent")

    def test_outbound_conflicting_request_rejected(self):
        r=self.receive(); messenger.send(r["conversation"],"One","request")
        with self.assertRaises(frappe.ValidationError): messenger.send(r["conversation"],"Two","request")

    def test_closed_thread_rejects_send(self):
        r=self.receive();messenger.update(r["conversation"],status="Closed")
        with self.assertRaises(frappe.ValidationError): messenger.send(r["conversation"],"Hi","request")

    def test_disabled_demo(self):
        frappe.conf.hasaki_social_demo_enabled=0
        with self.assertRaises(frappe.PermissionError): self.receive()

    def test_disabled_live(self):
        frappe.conf.hasaki_messenger={"enabled":0}
        with self.assertRaises(frappe.PermissionError): a.configured("Facebook",sending=True)

    def test_direct_document_mutation_rejected(self):
        r=self.receive();doc=frappe.get_doc(s.CONVERSATION,r["conversation"]);doc.status="Closed"
        with self.assertRaises(frappe.PermissionError):doc.save(ignore_permissions=True)

    def test_provider_identity_immutable(self):
        r=self.receive();doc=s.internal(frappe.get_doc(s.CONVERSATION,r["conversation"]));doc.external_user_id="changed"
        with self.assertRaises(frappe.ValidationError):doc.save(ignore_permissions=True)

    def test_message_content_immutable(self):
        r=self.receive();doc=s.internal(frappe.get_doc(s.MESSAGE,r["message"]));doc.message_content="changed"
        with self.assertRaises(frappe.ValidationError):doc.save(ignore_permissions=True)

    def test_assignee_must_be_enabled_staff(self):
        r=self.receive()
        with self.assertRaises(frappe.ValidationError):messenger.update(r["conversation"],assigned_to="Guest")

    def test_staff_only_assigned_rows_and_messages(self):
        r=self.receive();messenger.update(r["conversation"],assigned_to="cskh1@hasaki.example")
        frappe.set_user("cskh2@hasaki.example")
        self.assertFalse(messenger.conversations(search=self.uid))
        self.assertFalse(frappe.get_list(s.MESSAGE,filters={"conversation":r["conversation"]}))
        with self.assertRaises(frappe.PermissionError):messenger.history(r["conversation"])
        frappe.set_user("cskh1@hasaki.example")
        self.assertEqual(len(messenger.history(r["conversation"])["messages"]),1)
        self.assertEqual(len(messenger.conversations(search=self.uid)),1)

    def test_staff_cannot_reassign(self):
        r=self.receive();messenger.update(r["conversation"],assigned_to="cskh1@hasaki.example")
        frappe.set_user("cskh1@hasaki.example")
        with self.assertRaises(frappe.PermissionError):messenger.update(r["conversation"],assigned_to="cskh2@hasaki.example")

    def test_guest_denied(self):
        frappe.set_user("Guest")
        with self.assertRaises(frappe.PermissionError):messenger.conversations()

    def test_manager_can_see_unassigned(self):
        r=self.receive();messenger.update(r["conversation"],assigned_to="")
        frappe.set_user("manager@hasaki.example")
        self.assertEqual(len(messenger.history(r["conversation"])["messages"]),1)

    def test_link_existing_crm_does_not_change_targets(self):
        r=self.receive();targets={d:frappe.get_all(d,pluck="name",limit=1)[0] for d in ("Contact","CRM Lead","CRM Deal")}
        before={d:frappe.get_doc(d,n).as_dict() for d,n in targets.items()}
        messenger.update(r["conversation"],customer=targets["Contact"],lead=targets["CRM Lead"],deal=targets["CRM Deal"])
        for d,n in targets.items():self.assertEqual(before[d],frappe.get_doc(d,n).as_dict())

    def test_link_missing_target_rejected(self):
        r=self.receive()
        with self.assertRaises(frappe.DoesNotExistError): messenger.update(r["conversation"],customer="missing-"+self.uid)

    def test_meta_signature(self):
        raw=b'{"a":1}'
        sig="sha256="+hmac.new(b"synthetic-secret",raw,hashlib.sha256).hexdigest()
        self.assertTrue(a.verify_meta(raw,sig,"synthetic-secret"))
        self.assertFalse(a.verify_meta(raw+b" ",sig,"synthetic-secret"))
        self.assertFalse(a.verify_meta(raw,None,"synthetic-secret"))

    def test_removed_zalo_adapter_is_inaccessible(self):
        self.assertFalse(hasattr(a,'verify_zalo'))
        with self.assertRaises(frappe.PermissionError):a.config('Zalo')

    def test_provider_timestamp_persists_in_site_timezone(self):
        from hasaki_social_inbox.webhooks import timestamp
        value=timestamp("1795798800000")
        self.assertIsNone(value.tzinfo)
        result=s.ingest("Facebook","synthetic-page",self.uid,self.uid,"timestamp-event","Synthetic",sent_at=value)
        self.assertEqual(frappe.get_doc(s.MESSAGE,result["message"]).sent_at,value)

    def configure_transport(self):
        frappe.conf.hasaki_messenger={"enabled":1,"allow_live_send":1,"account_id":"page","app_secret":"synthetic-only","access_token":"synthetic-only","graph_version":"v99.0"}
        frappe.conf.hasaki_zalo={"enabled":1,"allow_live_send":1,"account_id":"oa","app_id":"app","oa_secret":"synthetic-only","access_token":"synthetic-only"}

    def test_transport_success_mocked(self):
        self.configure_transport()
        with patch.object(requests,'post',return_value=Mock(status_code=200,json=Mock(return_value={'message_id':'mid'}))) as post:
            self.assertEqual(a.deliver('Facebook','user','Hello'),{'status':'Sent','id':'mid'})
            self.assertFalse(post.call_args.kwargs['allow_redirects'])

    def test_transport_timeout_unknown_no_retry(self):
        self.configure_transport()
        with patch.object(requests,"post",side_effect=requests.Timeout) as post:
            self.assertEqual(a.deliver("Facebook","user","Hello")["status"],"Pending")
            self.assertEqual(post.call_count,1)

    def test_removed_zalo_transport_never_calls_network(self):
        self.configure_transport()
        with patch.object(requests,'post',side_effect=AssertionError('network forbidden')) as post:
            with self.assertRaises(frappe.PermissionError):a.deliver('Zalo','user','Hello')
            post.assert_not_called()

    def test_account_isolation(self):
        a1=s.ingest("Facebook","account-one",self.uid,self.uid,"same-id","Hello")
        a2=s.ingest("Facebook","account-two",self.uid,self.uid,"same-id","Hello")
        self.assertNotEqual(a1["conversation"],a2["conversation"]);self.assertNotEqual(a1["message"],a2["message"])

def run():
    frappe.db.rollback()
    before={dt:frappe.db.count(dt) for dt in (s.CONVERSATION,s.MESSAGE,"Contact","CRM Lead","CRM Deal")}
    buffer=io.StringIO()
    result=unittest.TextTestRunner(stream=buffer,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(InboxTests))
    frappe.db.rollback()  # release locks retained by MariaDB savepoint rollbacks
    after={dt:frappe.db.count(dt) for dt in before}
    report={"tests":result.testsRun,"passed":result.testsRun-len(result.failures)-len(result.errors),"failed":len(result.failures),"errors":len(result.errors),"counts_preserved":before==after,
        "details":buffer.getvalue()}
    print(json.dumps(report,ensure_ascii=False))
    return report
