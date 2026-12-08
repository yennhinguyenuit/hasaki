"""No real provider sends or credential changes; synthetic Graph responses only."""
import io,time,unittest,json
from unittest.mock import Mock,patch
import frappe
from contextlib import nullcontext
from pathlib import Path
from hasaki_social_inbox import profiles as p, token_lifecycle as tl, attachments as a,services as s,workspace as ws
from hasaki_social_inbox.tests.test_workspace import WorkspaceTests


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.old_user=frappe.session.user;frappe.set_user('Administrator');frappe.local.response=frappe._dict()
        self.cfg={'account_id':'123','app_id':'456','app_secret':'SYNTHETIC_SECRET','graph_version':'v27.0','updated_at':'original'}
        self.page={'is_valid':True,'type':'PAGE','app_id':'456','expires_at':0,'scopes':['pages_messaging','pages_manage_metadata']}
        self.user={'is_valid':True,'type':'USER','app_id':'456','scopes':['pages_show_list','pages_messaging','pages_manage_metadata']}
        self.write=Mock();self.calls=[]
        def read(cfg,path,bearer,params=None):
            self.calls.append((path,bearer,params))
            if path=='debug_token':return {'data':self.user if params['input_token']=='SYNTHETIC_USER_TOKEN_123' else self.page},{'ok':True}
            if path=='oauth/access_token':return {'access_token':'SYNTHETIC_LONG_USER'},{'ok':True}
            if path=='me/accounts':return {'data':[{'id':'123','access_token':'SYNTHETIC_LONG_PAGE'}]},{'ok':True}
            if path=='me':return {'id':'123'},{'ok':True}
            raise AssertionError('Unexpected Graph path')
        self.patches=[patch.object(tl,'private_config',return_value=self.cfg),patch.object(tl,'read_graph',side_effect=read),patch.object(tl,'read_storage',side_effect=lambda:dict(self.cfg)),patch.object(tl,'write_storage',self.write)]
        for item in self.patches:item.start()
    def tearDown(self):
        for item in reversed(self.patches):item.stop()
        frappe.set_user(self.old_user);frappe.local.response=frappe._dict()
    def connect(self):return tl.connect_long_lived('SYNTHETIC_USER_TOKEN_123')
    def test_success_stores_only_encrypted_page_token(self):
        result=self.connect();self.assertTrue(result['long_lived']);value=self.write.call_args.args[0]
        self.assertIn('access_token_encrypted',value);self.assertNotIn('SYNTHETIC_LONG_PAGE',str(value));self.assertNotIn('SYNTHETIC_USER_TOKEN',str(value));self.assertNotIn('SYNTHETIC',str(result))
        self.assertFalse(result['verify_token_changed']);self.assertFalse(result['message_sent'])
    def test_requires_admin_before_graph(self):
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):self.connect()
        self.assertFalse(self.calls);self.write.assert_not_called()
    def test_existing_page_token_cannot_be_exchanged_as_user(self):
        self.user['type']='PAGE';self.assertFalse(self.connect()['ok']);self.write.assert_not_called();self.assertEqual(len(self.calls),1)
    def test_wrong_app_rejected_without_changing_settings(self):
        self.user['app_id']='789';self.assertFalse(self.connect()['ok']);self.write.assert_not_called()
    def test_missing_user_scope_rejected(self):
        self.user['scopes'].remove('pages_manage_metadata');self.assertFalse(self.connect()['ok']);self.write.assert_not_called()
    def test_short_page_token_never_replaces_working_token(self):
        self.page['expires_at']=int(time.time())+3600;self.assertFalse(self.connect()['ok']);self.write.assert_not_called()
    def test_wrong_page_identity_rejected(self):
        with patch.object(tl,'read_graph',return_value=({'data':self.user},{'ok':True})):
            self.assertFalse(self.connect()['ok']);self.write.assert_not_called()
    def test_missing_page_permission_rejected(self):
        self.page['scopes'].remove('pages_messaging');self.assertFalse(self.connect()['ok']);self.write.assert_not_called()
    def test_invalid_format_never_reaches_meta(self):
        self.assertFalse(tl.connect_long_lived('invalid token')['ok']);self.assertFalse(self.calls)
    def test_exchange_failure_keeps_current_credentials(self):
        original=tl.read_graph.side_effect
        def read(cfg,path,bearer,params=None):return ({},{'ok':False}) if path=='oauth/access_token' else original(cfg,path,bearer,params)
        with patch.object(tl,'read_graph',side_effect=read):self.assertFalse(self.connect()['ok'])
        self.write.assert_not_called()


class ProfileTests(unittest.TestCase):
    setUp=WorkspaceTests.setUp
    tearDown=WorkspaceTests.tearDown
    def test_profile_persists_without_creating_crm_identity(self):
        before=(frappe.db.count('Contact'),frappe.db.count('CRM Lead'));p.save(self.doc.name,{'facebook_name':'Synthetic Facebook','avatar':'https://example.fbcdn.net/pic.jpg'})
        self.assertEqual(p.load(self.doc.name)['facebook_name'],'Synthetic Facebook');self.assertEqual(before,(frappe.db.count('Contact'),frappe.db.count('CRM Lead')))
        card=ws.customer_card(self.doc);self.assertEqual(card['name_source'],'facebook');self.assertEqual(card['display_name'],'Synthetic Facebook');self.assertNotEqual(card['crm_name'],card['facebook_name'])
    def test_tampered_profile_is_ignored(self):
        p.save(self.doc.name,{'facebook_name':'Verified'});row=frappe.get_doc('Comment',p.record_name(self.doc.name));row.content=row.content.replace('Verified','Tampered');row.save(ignore_permissions=True);self.assertEqual(p.load(self.doc.name),{})
    def test_manual_label_has_priority_and_preserves_crm_fields(self):
        before=frappe.get_doc('Contact',self.doc.customer).as_dict();p.save(self.doc.name,{'facebook_name':'Facebook Name'});p.set_label(self.doc.name,'Staff alias')
        self.assertEqual(ws.customer_card(self.doc)['display_name'],'Staff alias');self.assertEqual(before,frappe.get_doc('Contact',self.doc.customer).as_dict())
        p.set_label(self.doc.name,'');self.assertEqual(ws.customer_card(self.doc)['display_name'],'Facebook Name')
    def test_profile_fetch_uses_bearer_and_minimal_fields(self):
        cfg={'account_id':self.doc.provider_account_id,'access_token':'SYNTHETIC_PROFILE','graph_version':'v27.0','enabled':1}
        key=p.status_key(self.doc.name,cfg);frappe.cache.delete_value(key)
        response=Mock(status_code=200,json=Mock(return_value={'name':'Synthetic Facebook','profile_pic':'https://example.fbcdn.net/pic.jpg'}))
        try:
            with patch.object(p,'config',return_value=cfg),patch.object(p.requests,'get',return_value=response) as get:
                self.assertEqual(p.refresh(self.doc.name)['status'],'available');p.refresh(self.doc.name);self.assertEqual(get.call_count,1)
                args=get.call_args.kwargs;self.assertFalse(args['allow_redirects']);self.assertEqual(args['params']['fields'],'name,first_name,last_name,profile_pic')
        finally:frappe.cache.delete_value(key)
    def test_profile_permission_failure_preserves_existing_name(self):
        p.save(self.doc.name,{'facebook_name':'Cached Name'});cfg={'account_id':self.doc.provider_account_id,'access_token':'SYNTHETIC_PROFILE','graph_version':'v27.0','enabled':1};key=p.status_key(self.doc.name,cfg);frappe.cache.delete_value(key)
        try:
            with patch.object(p,'config',return_value=cfg),patch.object(p.requests,'get',return_value=Mock(status_code=403,json=Mock(return_value={'error':{'code':200}}))):self.assertEqual(p.refresh(self.doc.name)['status'],'provider_permission_denied')
            self.assertEqual(p.load(self.doc.name)['facebook_name'],'Cached Name')
        finally:
            frappe.cache.delete_value(key)
            from hasaki_social_inbox.provider_health import cache_key
            frappe.cache.delete_value(cache_key(cfg))
    def test_manual_refresh_has_one_minute_cooldown(self):
        cfg={'account_id':self.doc.provider_account_id,'access_token':'SYNTHETIC_PROFILE','graph_version':'v27.0','enabled':1};key=p.status_key(self.doc.name,cfg);frappe.cache.delete_value(key)
        try:
            with patch.object(p,'config',return_value=cfg),patch.object(p.requests,'get',return_value=Mock(status_code=200,json=Mock(return_value={'name':'Synthetic Facebook'}))) as get:
                p.refresh(self.doc.name);p.refresh(self.doc.name,force=1);self.assertEqual(get.call_count,1)
                frappe.cache.set_value(key,{'status':'available','checked_at':time.time()-61},expires_in_sec=3600)
                p.refresh(self.doc.name,force=1);self.assertEqual(get.call_count,2)
        finally:frappe.cache.delete_value(key)
    def test_schedule_skips_other_page_and_non_numeric_fixture(self):
        with patch.object(p.frappe,'enqueue') as enqueue:self.assertFalse(p.schedule(self.doc));enqueue.assert_not_called()
    def test_alias_requires_conversation_access(self):
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):p.set_label(self.doc.name,'Alias')


class AttachmentTests(unittest.TestCase):
    def test_file_magic_overrides_misleading_extension(self):
        mime,name=a.normalize_file(b'%PDF-1.4 synthetic','../../unsafe.html');self.assertEqual(mime,'application/pdf');self.assertEqual(name,'unsafe.pdf')
    def test_html_executable_and_oversize_files_rejected(self):
        for value in (b'<html>fake image</html>',b'MZbad',b'X'*(10*1024*1024+1),b''):
            with self.assertRaises(frappe.ValidationError):a.file_type(value)
    def test_supported_image_magic(self):
        for value,mime in ((b'\x89PNG\r\n\x1a\nxxx','image/png'),(b'\xff\xd8\xffxxx','image/jpeg'),(b'RIFFxxxxWEBPxxx','image/webp')):self.assertEqual(a.file_type(value)[0],mime)
    def test_provider_upload_then_send_with_metadata(self):
        cfg={'graph_version':'v27.0','account_id':'123','access_token':'SYNTHETIC_ATTACHMENT'}
        with patch.object(a.requests,'post',side_effect=[Mock(status_code=200,json=Mock(return_value={'attachment_id':'789'})),Mock(status_code=200,json=Mock(return_value={'message_id':'synthetic-mid'}))]) as post:
            self.assertEqual(a.provider_send(cfg,'456',b'%PDF-test','test.pdf','application/pdf','signed-metadata')['status'],'Sent')
            payload=post.call_args.kwargs;self.assertEqual(payload['json']['message']['attachment']['payload'],{'attachment_id':'789'});self.assertEqual(payload['json']['message']['metadata'],'signed-metadata');self.assertFalse(payload['allow_redirects'])
    def test_upload_rejection_does_not_send_message(self):
        with patch.object(a.requests,'post',return_value=Mock(status_code=403,json=Mock(return_value={'error':{'code':200}}))) as post:
            self.assertEqual(a.provider_send({'graph_version':'v27.0','account_id':'123','access_token':'SYNTHETIC_ATTACHMENT'},'456',b'%PDF-test','test.pdf','application/pdf','signed')['status'],'Failed');self.assertEqual(post.call_count,1)
    def test_timeout_is_unknown_pending_not_retried(self):
        with patch.object(a.requests,'post',side_effect=a.requests.Timeout()) as post:
            self.assertEqual(a.provider_send({'graph_version':'v27.0','account_id':'123','access_token':'SYNTHETIC_ATTACHMENT'},'456',b'%PDF-test','test.pdf','application/pdf','signed')['status'],'Pending');self.assertEqual(post.call_count,1)


class AttachmentPersistenceTests(unittest.TestCase):
    def setUp(self):
        WorkspaceTests.setUp(self);self.file_paths=[]
        self.cfg={'account_id':self.doc.provider_account_id,'access_token':'SYNTHETIC','graph_version':'v27.0'}
        from pypdf import PdfWriter
        writer=PdfWriter();writer.add_blank_page(width=200,height=200);writer.add_metadata({'/Title':self.peer});stream=io.BytesIO();writer.write(stream);self.data=stream.getvalue()
        self.patches=[patch.object(a,'configured',return_value=self.cfg),patch.object(frappe.db,'commit'),patch.object(s,'inbound_transaction',return_value=nullcontext()),patch.object(a,'replay_pending')]
        for item in self.patches:item.start()
    def tearDown(self):
        # Only the uniquely hashed file belonging to this synthetic message.
        for row in frappe.get_all('File',filters={'attached_to_doctype':s.MESSAGE,'attached_to_name':['in',frappe.get_all(s.MESSAGE,filters={'conversation':self.doc.name},pluck='name')]},fields=['name']):
            doc=frappe.get_doc('File',row.name);path=Path(doc.get_full_path()).resolve();allowed=Path(frappe.get_site_path('private','files')).resolve()
            if doc.get_content()==self.data and path.parent==allowed:path.unlink(missing_ok=True)
        for item in reversed(self.patches):item.stop()
        WorkspaceTests.tearDown(self)
    def send(self,request='attachment-request-00001'):
        return a.send_binary(self.doc.name,self.data,'synthetic.pdf',request)
    def test_send_and_retry_store_one_private_file_and_message(self):
        with patch.object(a,'provider_send',return_value={'status':'Sent','id':'synthetic-mid'}) as provider:
            one=self.send();two=self.send();self.assertEqual(provider.call_count,1);self.assertEqual(one['name'],two['name']);self.assertTrue(two['duplicate'])
        msg=frappe.get_doc(s.MESSAGE,one['name']);self.assertEqual(msg.delivery_status,'Sent')
        file=frappe.get_doc('File',json.loads(msg.attachments_json)[0]['private_file']);self.assertTrue(file.is_private);self.assertEqual(file.attached_to_name,msg.name)
        a.download_attachment(msg.name);self.assertEqual(frappe.local.response.filecontent,self.data);frappe.local.response=frappe._dict()
    def test_unknown_result_stays_pending_and_retry_does_not_resend(self):
        with patch.object(a,'provider_send',return_value={'status':'Pending','error':'delivery_unknown'}) as provider:
            self.assertEqual(self.send()['delivery_status'],'Pending');self.assertTrue(self.send()['duplicate']);self.assertEqual(provider.call_count,1)
    def test_changed_file_with_same_request_rejected(self):
        with patch.object(a,'provider_send',return_value={'status':'Sent','id':'synthetic-mid'}):self.send()
        with self.assertRaises(frappe.ValidationError):a.send_binary(self.doc.name,b'%PDF-other','synthetic.pdf','attachment-request-00001')
    def test_private_attachment_cannot_be_read_by_guest(self):
        with patch.object(a,'provider_send',return_value={'status':'Sent','id':'synthetic-mid'}):value=self.send()
        frappe.set_user('Guest')
        with self.assertRaises(frappe.PermissionError):a.download_attachment(value['name'])
        frappe.set_user('Administrator')
    def test_expired_token_fails_before_reserving_file_or_message(self):
        count=frappe.db.count(s.MESSAGE)
        with patch.object(a,'configured',side_effect=frappe.PermissionError):
            with self.assertRaises(frappe.PermissionError):self.send()
        self.assertEqual(frappe.db.count(s.MESSAGE),count)


def run():
    stream=io.StringIO();suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in (LifecycleTests,ProfileTests,AttachmentTests,AttachmentPersistenceTests));result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    return {'tests':result.testsRun,'passed':result.testsRun-len(result.errors)-len(result.failures),'failed':len(result.failures),'errors':len(result.errors),'details':stream.getvalue()}
