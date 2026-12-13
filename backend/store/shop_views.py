import json, uuid
from functools import wraps
from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Sum
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from .views import identity, accepted, config
from .models import *
from .shop import attach, options, balance, quote, sandbox_order

def endpoint(methods):
    def decorate(fn):
        @never_cache
        @csrf_exempt
        @wraps(fn)
        def call(request,*args,**kwargs):
            if request.method not in methods:return JsonResponse({'code':'method_not_allowed'},status=405)
            try:user,_=identity(request)
            except (ValueError,KeyError,TypeError):return JsonResponse({'code':'invalid_auth'},status=401)
            customer=accepted(user,config())
            if not customer:return JsonResponse({'code':'consent_required'},status=403)
            try:
                if len(request.body)>32768:raise ValueError('payload_too_large')
                body=json.loads(request.body) if request.body else {}
                if not isinstance(body,dict):raise ValueError('invalid_body')
                with transaction.atomic():return JsonResponse(fn(request,customer,body,*args,**kwargs))
            except (ValueError,TypeError,KeyError,Product.DoesNotExist) as e:
                return JsonResponse({'code':str(e) if isinstance(e,ValueError) else 'invalid_body'},status=400)
        return call
    return decorate

def order_data(o):
    return {'id':str(o.pk),'date':o.created_at.isoformat(),'total':o.total,'discount':o.discount,'status':o.status,'status_label':o.get_status_display(),'track':o.track,'items':o.items,'sandbox':o.sandbox}

@endpoint(['GET','PATCH'])
def profile(request,customer,data):
    a=attach(customer)
    if request.method=='PATCH':
        for key in ('order_notifications','newsletter'):
            if key in data:
                if type(data[key]) is not bool:raise ValueError('invalid_preferences')
                setattr(a,key,data[key])
        a.save(update_fields=['order_notifications','newsletter'])
    s=options()
    rewards=Ledger.objects.filter(account=a,key__startswith='ref:').aggregate(n=Sum('amount'))['n'] or 0
    reversed_rewards=Ledger.objects.filter(account=a,key__startswith='reverse:ref:').aggregate(n=Sum('amount'))['n'] or 0
    return {'balance':balance(a),'sandbox':settings.SHOP_SANDBOX,'referral_url':('https://t.me/'+settings.BOT_USERNAME+'?startapp=r_'+a.code.hex) if settings.BOT_USERNAME else '',
            'invited':a.invited.count(),'bonuses':rewards+reversed_rewards,'referral_bonus':s.referral_bonus,'friend_bonus':s.friend_bonus,
            'order_notifications':a.order_notifications,'newsletter':a.newsletter,'topup_min':s.topup_min,'topup_max':s.topup_max,
            'ledger':list(a.ledger.order_by('-created_at').values('amount','comment','created_at')[:50]),'orders':[order_data(o) for o in Order.objects.filter(customer=customer).order_by('-created_at')[:50]]}

@endpoint(['POST'])
def topup(request,customer,data):
    if not settings.SHOP_SANDBOX:raise ValueError('payments_not_connected')
    amount=data['amount'];s=options()
    if type(amount) is not int or not s.topup_min<=amount<=s.topup_max:raise ValueError('topup_out_of_range')
    a=Account.objects.select_for_update().get(pk=attach(customer).pk)
    key='topup:'+str(uuid.UUID(str(data['key'])))
    entry,created=Ledger.objects.get_or_create(key=key,defaults={'account':a,'amount':amount,'comment':'Тестовое пополнение. Не настоящие деньги.'})
    if entry.account_id!=a.pk or entry.amount!=amount:raise ValueError('invalid_key')
    return {'balance':balance(a),'sandbox':True}

@endpoint(['GET'])
def catalog(request,customer,data):
    products=[]
    for p in Product.objects.filter(active=True).prefetch_related('producttag_set__tag'):
        rating=p.review_set.filter(visible=True).aggregate(n=Avg('rating'))['n']
        products.append({'id':p.pk,'name':p.name,'type':p.kind,'metal':p.metal,'size':p.size,'price':p.price,'discount':p.discount,'stock':p.stock,'description':p.description,'concept':p.concept,'photos':p.photos,'rating':rating,'tags':{x.tag.name:x.weight for x in p.producttag_set.all()},'reviews':list(p.review_set.filter(visible=True).values('rating','comment')[:50])})
    return {'products':products,'series_length':options().series_length}

@endpoint(['POST'])
def cart_quote(request,customer,data):
    lines,subtotal,discount,_=quote(data['items'],data.get('promo',''))
    return {'items':lines,'subtotal':subtotal,'discount':discount,'total':subtotal-discount,'delivery_connected':False}

@endpoint(['GET','POST'])
def orders(request,customer,data):
    if request.method=='GET':return {'orders':[order_data(o) for o in Order.objects.filter(customer=customer).order_by('-created_at')]}
    o=sandbox_order(customer,data['items'],data['key'],data.get('promo',''),data.get('expected_total'))
    return {'order':order_data(o)}

@endpoint(['POST'])
def review(request,customer,data):
    o=Order.objects.filter(pk=uuid.UUID(str(data['order'])),customer=customer,status='received').first()
    ident=data['product'];rating=data['rating'];comment=data.get('comment','')
    if not o or type(ident) is not int or not any(x['id']==ident for x in o.items):raise ValueError('received_purchase_required')
    if type(rating) is not int or not 1<=rating<=5 or not isinstance(comment,str) or len(comment)>3000:raise ValueError('invalid_review')
    obj,created=Review.objects.get_or_create(order=o,product_id=ident,defaults={'rating':rating,'comment':comment})
    if not created:raise ValueError('already_reviewed')
    return {'ok':True}

@endpoint(['GET','POST'])
def recommendations(request,customer,data):
    # All constraints are exact; only tag similarity can be relaxed.
    conditions=data.get('conditions',{})
    if not isinstance(conditions,dict):raise ValueError('invalid_conditions')
    signals=Signal.objects.filter(customer=customer).select_related('tag')
    weights={}
    now=timezone.now()
    for s in signals:
        decay=1/(1+(now-s.created_at).total_seconds()/86400/30)
        weights[s.tag_id]=weights.get(s.tag_id,0)+s.value*decay
    products=Product.objects.filter(active=True,stock__gt=0,producttag__isnull=False).distinct().prefetch_related('producttag_set__tag')
    for field,param in [('kind','type'),('metal','metal'),('size','size')]:
        if conditions.get(param):products=products.filter(**{field:conditions[param]})
    rows=[]
    for p in products:
        if conditions.get('max_price') is not None and p.price-p.discount>int(conditions['max_price']):continue
        if conditions.get('min_price') is not None and p.price-p.discount<int(conditions['min_price']):continue
        links=list(p.producttag_set.all())
        why=[x.tag.name for x in links if weights.get(x.tag_id,0)>0]
        rows.append({'id':p.pk,'score':sum(weights.get(x.tag_id,0)*x.weight for x in links),'reasons':why,'close':bool(weights) and not why})
    rows.sort(key=lambda x:(-x['score'],x['id']))
    run=RecommendationRun.objects.create(customer=customer,results=rows,conditions=conditions)
    return {'run':run.pk,'products':rows,'source':'weighted_tags','ai_connected':False}

@endpoint(['POST'])
def signal(request,customer,data):
    kind=data['kind'];ident=data['id'];value=data.get('value',1)
    strengths={'swipe':1,'open':0.15,'cart':2,'feedback':2,'question':2}
    if kind not in strengths or type(ident) is not int or type(value) is not int or value not in (-1,0,1):raise ValueError('invalid_signal')
    if kind=='swipe':links=ImageTag.objects.filter(image_id=ident,image__active=True)
    else:links=ProductTag.objects.filter(product_id=ident,product__active=True)
    for x in links:Signal.objects.create(customer=customer,tag=x.tag,value=x.weight*value*strengths[kind],kind=kind)
    return {'ok':True}

@endpoint(['GET','POST'])
def swipes(request,customer,data):
    # Customer row serializes simultaneous actions on this account on PostgreSQL.
    Customer.objects.select_for_update().get(pk=customer.pk)
    session=SwipeSession.objects.filter(customer=customer,finished=False).first()
    if not session:
        used=set()
        for old in SwipeSession.objects.filter(customer=customer):used.update(old.shown)
        if not MoodImage.objects.filter(active=True,imagetag__isnull=False).exclude(pk__in=used).exists():
            return {'session':None,'answered':0,'length':max(1,min(32,options().series_length)),'finished':True,'image':None}
        session=SwipeSession.objects.create(customer=customer)
    if request.method=='POST':
        ident=data.get('image');vote=data.get('vote')
        if type(ident) is not int or not session.shown or session.shown[-1]!=ident or type(vote) is not int or vote not in (-1,0,1):raise ValueError('stale_swipe')
        if str(ident) not in session.votes:
            session.votes[str(ident)]=vote
            for link in ImageTag.objects.filter(image_id=ident):Signal.objects.create(customer=customer,tag=link.tag,value=link.weight*vote,kind='swipe')
    answered=len(session.votes)
    current=None
    if session.shown and str(session.shown[-1]) not in session.votes:
        current=MoodImage.objects.filter(pk=session.shown[-1],active=True).first()
        if not current:session.votes[str(session.shown[-1])]=0
    if not current and answered<max(1,min(32,options().series_length)):
        used=set()
        for old in SwipeSession.objects.filter(customer=customer):used.update(old.shown)
        candidates=list(MoodImage.objects.filter(active=True,imagetag__isnull=False).exclude(pk__in=used).distinct().prefetch_related('imagetag_set'))
        weights={}
        for sig in Signal.objects.filter(customer=customer):weights[sig.tag_id]=weights.get(sig.tag_id,0)+sig.value
        # Start with contrasting styles, then focus on preference strength.
        if answered<2:
            shown_tags=set(ImageTag.objects.filter(image_id__in=session.shown).values_list('tag_id',flat=True))
            candidates.sort(key=lambda image:(sum(1 for link in image.imagetag_set.all() if link.tag_id in shown_tags),image.pk))
        else:candidates.sort(key=lambda image:(-sum(weights.get(link.tag_id,0)*link.weight for link in image.imagetag_set.all()),image.pk))
        if candidates:
            current=candidates[0];session.shown.append(current.pk)
    session.finished=current is None;session.save()
    return {'session':session.pk,'answered':len(session.votes),'length':max(1,min(32,options().series_length)),'finished':session.finished,'image':{'id':current.pk,'name':current.name,'url':current.url} if current else None}

@endpoint(['POST'])
def recommendation_feedback(request,customer,data):
    liked=data.get('liked')
    if type(liked) is not bool:raise ValueError('invalid_feedback')
    run=RecommendationRun.objects.filter(pk=data.get('run'),customer=customer).first()
    if not run:raise ValueError('unknown_recommendation')
    run.liked=liked;run.save(update_fields=['liked'])
    return {'ok':True}
