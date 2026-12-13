import hashlib, hmac, json, time
from urllib.parse import urlencode
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.core.management import call_command
from .auth import validate
from .models import BotSettings, BotText, Customer
from .management.commands.runbot import handle
TOKEN='synthetic-test-token'
def signed(**extra):
    data={'auth_date':str(int(time.time())),'user':json.dumps({'id':123,'first_name':'Тест'}),**extra}
    check='\n'.join(f'{k}={v}' for k,v in sorted(data.items()))
    key=hmac.new(b'WebAppData',TOKEN.encode(),hashlib.sha256).digest()
    data['hash']=hmac.new(key,check.encode(),hashlib.sha256).hexdigest()
    return urlencode(data)
@override_settings(BOT_TOKEN=TOKEN)
class FlowTests(TestCase):
    def setUp(self):
        call_command('seed',verbosity=0)
        self.s=BotSettings.objects.get(pk=1)
        self.s.privacy_url='https://example.org/privacy'
        self.s.consent_url='https://example.org/consent'
        self.s.save()
        self.auth={'HTTP_AUTHORIZATION':'tma '+signed(start_param='ref_test')}
    def accept(self,**body):
        return self.client.post('/api/consent/',json.dumps({'accepted':True,'document_version':'1',**body}),content_type='application/json',**self.auth)
    def test_signature(self):self.assertEqual(validate(signed())[0]['id'],123)
    def test_tampering_rejected(self):
        with self.assertRaises(ValueError):validate(signed().replace('123','124'))
    def test_expiry_rejected(self):
        with self.assertRaises(ValueError):validate(signed(auth_date=str(int(time.time())-4000)))
    def test_missing_auth(self):self.assertEqual(self.client.get('/api/me/').status_code,401)
    def test_consent_required(self):self.assertEqual(self.client.get('/api/me/',**self.auth).status_code,403)
    def test_registration(self):
        self.assertEqual(self.accept().status_code,200)
        self.assertEqual(self.client.get('/api/me/',**self.auth).json()['first_name'],'Тест')
        self.assertEqual(Customer.objects.get().referral,'ref_test')
    def test_document_version_changed(self):
        self.assertEqual(self.accept(document_version='old').status_code,409)
        self.assertFalse(Customer.objects.exists())
    def test_no_implicit_consent(self):
        self.assertEqual(self.accept(accepted=False).status_code,400)
        self.assertFalse(Customer.objects.exists())
    def test_missing_documents_blocks(self):
        self.s.consent_url='';self.s.save()
        self.assertEqual(self.accept().status_code,409)
    def test_admin_requires_login(self):self.assertEqual(self.client.get('/admin/').status_code,302)
    def test_seed_preserves_edits(self):
        BotText.objects.filter(key='greeting').update(text='Изменено')
        call_command('seed',verbosity=0)
        self.assertEqual(BotText.objects.get(key='greeting').text,'Изменено')
    def test_config_excludes_internal_group(self):
        self.s.error_chat_id=-123;self.s.save()
        self.assertNotIn('error_chat_id',self.client.get('/api/config/').json())
    @patch('store.management.commands.runbot.api')
    def test_start_does_not_register_before_consent(self,api):
        handle({'message':{'chat':{'id':123,'type':'private'},'from':{'id':123},'text':'/start ref_test'}})
        self.assertFalse(Customer.objects.exists())
        launch=api.call_args.kwargs['reply_markup']['inline_keyboard'][0][0]
        self.assertIn('web_app',launch)
    @patch('store.management.commands.runbot.api')
    def test_bot_accept_persists(self,api):
        handle({'callback_query':{'id':'test','from':{'id':123,'first_name':'Тест'},'message':{'chat':{'id':123,'type':'private'}},'data':'accept:1:ref_test'}})
        self.assertEqual(Customer.objects.get().referral,'ref_test')
    @patch('store.management.commands.runbot.api')
    def test_bot_stale_consent_rejected(self,api):
        handle({'callback_query':{'id':'test','from':{'id':123},'message':{'chat':{'id':123,'type':'private'}},'data':'accept:old:ref_test'}})
        self.assertFalse(Customer.objects.exists())

    def test_selection_requires_consent(self):
        self.assertEqual(self.client.get('/api/selection/',**self.auth).status_code,403)
    def test_selection_roundtrip_and_conflict(self):
        self.accept()
        payload={'revision':0,'data':{'favorites':[1,2], 'cart':{'1':2},'votes':{'0':1},'feedback':{'2':-1}}}
        first=self.client.put('/api/selection/',json.dumps(payload),content_type='application/json',**self.auth)
        self.assertEqual(first.status_code,200)
        self.assertEqual(first.json()['revision'],1)
        self.assertIn('no-store',first['Cache-Control'])
        self.assertEqual(self.client.get('/api/selection/',**self.auth).json()['data'],payload['data'])
        self.assertEqual(self.client.put('/api/selection/',json.dumps(payload),content_type='application/json',**self.auth).status_code,409)
    def test_selection_rejects_invalid_values(self):
        self.accept()
        for data in [{'favorites':['<script>']},{'cart':{'1':100}},{'cart':{'100':2}},{'votes':{'32':1}},{'feedback':{'1':True}},{'unexpected':'value'}]:
            response=self.client.put('/api/selection/',json.dumps({'revision':0,'data':data}),content_type='application/json',**self.auth)
            self.assertEqual(response.status_code,400)
    def test_selection_isolated_between_accounts(self):
        self.accept()
        other={'HTTP_AUTHORIZATION':'tma '+signed(user=json.dumps({'id':456,'first_name':'Другой'}))}
        self.client.post('/api/consent/',json.dumps({'accepted':True,'document_version':'1'}),content_type='application/json',**other)
        self.client.put('/api/selection/',json.dumps({'revision':0,'data':{'favorites':[3]}}),content_type='application/json',**self.auth)
        self.assertEqual(self.client.get('/api/selection/',**other).json()['data'],{})
    @override_settings(BOT_USERNAME='example_test_bot')
    @patch('store.management.commands.runbot.api')
    def test_referral_opens_main_mini_app(self,api):
        handle({'message':{'chat':{'id':123,'type':'private'},'from':{'id':123},'text':'/start ref_test'}})
        self.assertEqual(api.call_args.kwargs['reply_markup']['inline_keyboard'][0][0]['url'],'https://t.me/example_test_bot?startapp=ref_test')
    @patch('store.management.commands.setupbot.api')
    def test_setup_refuses_existing_webhook(self,api):
        from django.core.management.base import CommandError
        api.side_effect=[{'username':'example_test_bot'},{'url':'https://example.org/webhook'}]
        with self.assertRaises(CommandError):call_command('setupbot')
        self.assertEqual(api.call_count,2)
    @patch('store.management.commands.setupbot.api')
    def test_setup_menu(self,api):
        api.side_effect=[{'username':'example_test_bot'},{'url':''},True,{'type':'web_app','web_app':{'url':'https://virusog.github.io/sova/'}}]
        call_command('setupbot')
        self.assertEqual(api.call_args.args[0],'getChatMenuButton')

    @patch('store.management.commands.setupbot.api')
    def test_setup_does_not_claim_success_without_verification(self,api):
        from django.core.management.base import CommandError
        api.side_effect=[{'username':'example_test_bot'},{'url':''},True,{'type':'commands'}]
        with self.assertRaises(CommandError):call_command('setupbot')
