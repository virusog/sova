import json,uuid
from django.test import TestCase,override_settings
from django.core.management import call_command
from .models import *
from .shop import attach,sandbox_order,change_status,balance
from .tests import signed,TOKEN
@override_settings(BOT_TOKEN=TOKEN,SHOP_SANDBOX=True,BOT_USERNAME='test_shop_bot')
class ShopTests(TestCase):
    def setUp(self):
        call_command('seed',verbosity=0)
        s=BotSettings.objects.get();s.privacy_url='https://example.org/p';s.consent_url='https://example.org/c';s.save()
        self.parent=Customer.objects.create(telegram_id=456,document_version='1')
        self.pa=attach(self.parent)
        self.auth={'HTTP_AUTHORIZATION':'tma '+signed(start_param='r_'+self.pa.code.hex)}
        self.client.post('/api/consent/',json.dumps({'accepted':True,'document_version':'1'}),content_type='application/json',**self.auth)
        self.customer=Customer.objects.get(telegram_id=123);self.account=attach(self.customer)
        self.p=Product.objects.create(name='Тестовое кольцо',kind='Кольцо',metal='Серебро',price=10000,stock=2)
        Ledger.objects.create(account=self.account,amount=100000,key='initial',comment='Вымышленные средства')
        ShopSettings.objects.create(referral_bonus=500,friend_bonus=100)
    def buy(self,**kwargs):return sandbox_order(self.customer,{str(self.p.pk):1},kwargs.pop('key',uuid.uuid4()),expected_total=10000,**kwargs)
    def test_referral_identity_immutable(self):
        self.assertEqual(self.account.invited_by,self.pa)
        self.auth={'HTTP_AUTHORIZATION':'tma '+signed(start_param='r_'+uuid.uuid4().hex)}
        self.client.post('/api/consent/',json.dumps({'accepted':True,'document_version':'1'}),content_type='application/json',**self.auth)
        self.account.refresh_from_db();self.assertEqual(self.account.invited_by,self.pa)
    def test_idempotent_purchase_and_bonus(self):
        key=uuid.uuid4();o=self.buy(key=key);again=self.buy(key=key)
        self.assertEqual(o.pk,again.pk);self.assertEqual(balance(self.pa),500)
        self.assertEqual(balance(self.account),90100)
        self.p.refresh_from_db();self.assertEqual(self.p.stock,1)
        self.buy();self.assertEqual(balance(self.pa),500)
    def test_stock_failure_rolls_back(self):
        self.p.stock=0;self.p.save()
        with self.assertRaisesMessage(ValueError,'stock_changed'):self.buy()
        self.assertFalse(Order.objects.exists());self.assertEqual(balance(self.account),100000)
    def test_price_change_requires_reconfirmation(self):
        self.p.price=11000;self.p.save()
        with self.assertRaisesMessage(ValueError,'price_changed'):self.buy()
        self.assertEqual(balance(self.account),100000)
    def test_insufficient_funds_no_order(self):
        Ledger.objects.all().delete()
        with self.assertRaisesMessage(ValueError,'insufficient_balance'):self.buy()
        self.assertFalse(Order.objects.exists())
    @override_settings(SHOP_SANDBOX=False)
    def test_money_features_disabled_by_default(self):
        with self.assertRaisesMessage(ValueError,'payments_not_connected'):self.buy()
    def test_cancel_restores_stock_balance_and_reverses_bonus(self):
        o=self.buy();change_status(o,'cancelled')
        self.assertEqual(balance(self.account),100000);self.assertEqual(balance(self.pa),0)
        self.p.refresh_from_db();self.assertEqual(self.p.stock,2)
        with self.assertRaisesMessage(ValueError,'invalid_status_transition'):change_status(o,'cancelled')
    def test_ship_requires_track(self):
        o=self.buy()
        with self.assertRaisesMessage(ValueError,'track_required'):change_status(o,'shipped')
        change_status(o,'shipped','TEST-TRACK')
        with self.assertRaisesMessage(ValueError,'invalid_status_transition'):change_status(o,'cancelled')
    def test_promo_limit(self):
        Promo.objects.create(code='TEST',percent=10,limit=1)
        sandbox_order(self.customer,{str(self.p.pk):1},uuid.uuid4(),'TEST',9000)
        with self.assertRaisesMessage(ValueError,'promo_limit'):sandbox_order(self.customer,{str(self.p.pk):1},uuid.uuid4(),'TEST',9000)
    def test_reviews_only_received_once(self):
        o=self.buy()
        body={'order':str(o.pk),'product':self.p.pk,'rating':5,'comment':'Вымышленный отзыв'}
        def post():return self.client.post('/api/shop/reviews/',json.dumps(body),content_type='application/json',**self.auth)
        self.assertEqual(post().status_code,400)
        for status in ['shipped','pickup','received']:o=change_status(o,status,'TEST')
        self.assertEqual(post().status_code,200);self.assertEqual(post().status_code,400)
    def test_profiles_and_orders_are_private(self):
        self.buy()
        other={'HTTP_AUTHORIZATION':'tma '+signed(user=json.dumps({'id':456}))}
        self.parent.accepted_at=self.customer.accepted_at;self.parent.save()
        response=self.client.get('/api/shop/orders/',**other)
        self.assertEqual(response.json()['orders'],[])
        self.assertEqual(self.client.get('/api/shop/profile/').status_code,401)
    def test_topup_idempotent_and_bounds(self):
        payload={'key':str(uuid.uuid4()),'amount':10000}
        def post():return self.client.post('/api/shop/topup/',json.dumps(payload),content_type='application/json',**self.auth)
        self.assertEqual(post().status_code,200);self.assertEqual(post().status_code,200)
        self.assertEqual(balance(self.account),110000)
        payload['key']=str(uuid.uuid4());payload['amount']=1
        self.assertEqual(post().status_code,400)
    def test_hard_constraints_never_relaxed(self):
        t=Tag.objects.create(name='Минимализм',group='Стиль');ProductTag.objects.create(product=self.p,tag=t)
        response=self.client.post('/api/shop/recommendations/',json.dumps({'conditions':{'metal':'Золото'}}),content_type='application/json',**self.auth)
        self.assertEqual(response.json()['products'],[])
    def test_preferences_persist(self):
        response=self.client.patch('/api/shop/profile/',json.dumps({'newsletter':False}),content_type='application/json',**self.auth)
        self.assertFalse(response.json()['newsletter'])
        self.account.refresh_from_db();self.assertFalse(self.account.newsletter)
    def test_swipe_progress_roundtrip(self):
        data={'session':{'order':[1,2,3],'index':2,'done':False}}
        response=self.client.put('/api/selection/',json.dumps({'revision':0,'data':data}),content_type='application/json',**self.auth)
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/api/selection/',**self.auth).json()['data']['session'],data['session'])
    def test_mood_once_per_day(self):
        from unittest.mock import patch
        from .management.commands.runbot import handle
        mood=Mood.objects.create(name='Устала')
        with patch('store.management.commands.runbot.api'):
            for _ in range(2):handle({'callback_query':{'id':'synthetic','from':{'id':123},'message':{'chat':{'id':123,'type':'private'}},'data':'mood:'+str(mood.pk)}})
        self.assertEqual(MoodAnswer.objects.filter(customer=self.customer).count(),1)
    def test_adaptive_swipes_resume_and_do_not_repeat(self):
        tag=Tag.objects.create(name='Минимализм',group='Стиль')
        images=[MoodImage.objects.create(name=str(i),url='https://example.org/image.png') for i in range(3)]
        for image in images:ImageTag.objects.create(image=image,tag=tag)
        first=self.client.get('/api/shop/swipes/',**self.auth).json()
        resumed=self.client.get('/api/shop/swipes/',**self.auth).json()
        self.assertEqual(first['image'],resumed['image'])
        ident=first['image']['id']
        second=self.client.post('/api/shop/swipes/',json.dumps({'image':ident,'vote':1}),content_type='application/json',**self.auth).json()
        self.assertNotEqual(second['image']['id'],ident)
        self.assertEqual(Signal.objects.filter(customer=self.customer,kind='swipe').count(),1)
        stale=self.client.post('/api/shop/swipes/',json.dumps({'image':ident,'vote':1}),content_type='application/json',**self.auth)
        self.assertEqual(stale.status_code,400)
        self.assertEqual(Signal.objects.filter(customer=self.customer,kind='swipe').count(),1)
    def test_recommendation_excludes_stock_and_respects_budget(self):
        tag=Tag.objects.create(name='Минимализм',group='Стиль');ProductTag.objects.create(product=self.p,tag=tag)
        response=self.client.post('/api/shop/recommendations/',json.dumps({'conditions':{'max_price':9000}}),content_type='application/json',**self.auth)
        self.assertEqual(response.json()['products'],[])
        self.p.stock=0;self.p.save()
        response=self.client.post('/api/shop/recommendations/','{}',content_type='application/json',**self.auth)
        self.assertEqual(response.json()['products'],[])
