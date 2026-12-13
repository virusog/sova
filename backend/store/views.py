import json, re
from django.http import JsonResponse
from django.db import transaction
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
from django.views.decorators.cache import never_cache
from .auth import validate
from .models import BotSettings, BotText, Customer

def config(): return BotSettings.objects.get_or_create(pk=1)[0]
def documents_ready(s): return bool(s.privacy_url and s.consent_url)
def identity(request):
    value=request.headers.get('Authorization','')
    if not value.startswith('tma '): raise ValueError('missing_auth')
    return validate(value[4:])
def accepted(user,s):
    return Customer.objects.filter(telegram_id=user['id'],accepted_at__isnull=False,document_version=s.document_version).first()
@require_GET
def configuration(request):
    s=config()
    return JsonResponse({'privacy_url':s.privacy_url,'consent_url':s.consent_url,'document_version':s.document_version,'manager_username':s.manager_username,'texts':dict(BotText.objects.values_list('key','text'))})
@never_cache
@require_GET
def me(request):
    try: user,_=identity(request)
    except (ValueError,KeyError,TypeError): return JsonResponse({'code':'invalid_auth'},status=401)
    customer=accepted(user,config())
    if not customer:return JsonResponse({'code':'consent_required'},status=403)
    return JsonResponse({'first_name':customer.first_name,'referral':customer.referral,'document_version':customer.document_version})
# This endpoint authenticates the Telegram HMAC, never cookie/session authentication.
@never_cache
@csrf_exempt
@require_POST
def consent(request):
    try:
        user,ref=identity(request)
        data=json.loads(request.body)
    except (ValueError,KeyError,TypeError): return JsonResponse({'code':'invalid_auth'},status=401)
    s=config()
    if not documents_ready(s) or not isinstance(data,dict) or data.get('document_version')!=s.document_version:
        return JsonResponse({'code':'documents_unavailable_or_changed'},status=409)
    if data.get('accepted') is not True:return JsonResponse({'code':'consent_required'},status=400)
    register(user,ref,s)
    return JsonResponse({'ok':True})
@transaction.atomic
def register(user,ref,s):
    ref=ref if re.fullmatch(r'[A-Za-z0-9_-]{1,64}',ref) else ''
    customer,created=Customer.objects.get_or_create(telegram_id=user['id'],defaults={'referral':ref})
    customer.first_name=str(user.get('first_name',''))[:256]
    customer.username=str(user.get('username',''))[:64]
    customer.accepted_at=timezone.now()
    customer.document_version=s.document_version
    customer.save()
    from .shop import attach
    attach(customer,ref,created)
    return customer

@never_cache
@csrf_exempt
def selection(request):
    if request.method not in ('GET','PUT'):
        response=JsonResponse({'code':'method_not_allowed'},status=405)
        response['Allow']='GET, PUT'
        return response
    try:user,_=identity(request)
    except (ValueError,KeyError,TypeError):return JsonResponse({'code':'invalid_auth'},status=401)
    customer=accepted(user,config())
    if not customer:return JsonResponse({'code':'consent_required'},status=403)
    from .models import Selection
    from django.db import transaction
    with transaction.atomic():
        record,_=Selection.objects.get_or_create(customer=customer)
        record=Selection.objects.select_for_update().get(pk=record.pk)
        if request.method=='PUT':
            if len(request.body)>16384:return JsonResponse({'code':'payload_too_large'},status=413)
            try:
                body=json.loads(request.body)
                data=clean_selection(body['data'])
                revision=body['revision']
                if type(revision) is not int:raise ValueError()
            except (ValueError,TypeError,KeyError):return JsonResponse({'code':'invalid_selection'},status=400)
            if revision!=record.revision:return JsonResponse({'code':'conflict','data':record.data,'revision':record.revision},status=409)
            changed=Selection.objects.filter(pk=record.pk,revision=revision).update(data=data,revision=revision+1,updated_at=timezone.now())
            record.refresh_from_db()
            if not changed:return JsonResponse({'code':'conflict','data':record.data,'revision':record.revision},status=409)
        return JsonResponse({'data':record.data,'revision':record.revision})
def clean_selection(data):
    if not isinstance(data,dict) or set(data)-{'favorites','cart','votes','feedback','session'}:raise ValueError()
    from .models import Product
    valid_products=set(range(100))|set(Product.objects.values_list('pk',flat=True))
    favorites=data.get('favorites',[])
    if not isinstance(favorites,list) or len(favorites)>100 or any(type(x) is not int or x not in valid_products for x in favorites):raise ValueError()
    result={'favorites':list(dict.fromkeys(favorites))}
    if 'session' in data:
        session=data['session']
        if not isinstance(session,dict) or set(session)-{'order','index','done'}:raise ValueError()
        order=session.get('order',[]);index=session.get('index',0);done=session.get('done',False)
        if not isinstance(order,list) or not 1<=len(order)<=32 or any(type(x) is not int or not 0<=x<32 for x in order) or len(set(order))!=len(order):raise ValueError()
        if type(index) is not int or not 0<=index<=len(order) or type(done) is not bool:raise ValueError()
        result['session']={'order':order,'index':index,'done':done}
    for field,limit in [('cart',100),('votes',32),('feedback',100)]:
        values=data.get(field,{})
        if not isinstance(values,dict) or len(values)>limit:raise ValueError()
        for key,value in values.items():
            if not re.fullmatch(r'0|[1-9][0-9]{0,9}',key) or type(value) is not int:raise ValueError()
            if field=='votes' and int(key)>=32:raise ValueError()
            if field!='votes' and int(key) not in valid_products:raise ValueError()
            if field=='cart' and not 1<=value<=99:raise ValueError()
            if field!='cart' and value not in (-1,0,1):raise ValueError()
        result[field]=values
    return result
