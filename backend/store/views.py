import json, re
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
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
@require_GET
def me(request):
    try: user,_=identity(request)
    except (ValueError,KeyError,TypeError): return JsonResponse({'code':'invalid_auth'},status=401)
    customer=accepted(user,config())
    if not customer:return JsonResponse({'code':'consent_required'},status=403)
    return JsonResponse({'first_name':customer.first_name,'referral':customer.referral,'document_version':customer.document_version})
# This endpoint authenticates the Telegram HMAC, never cookie/session authentication.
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
def register(user,ref,s):
    ref=ref if re.fullmatch(r'[A-Za-z0-9_-]{1,64}',ref) else ''
    customer,created=Customer.objects.get_or_create(telegram_id=user['id'],defaults={'referral':ref})
    customer.first_name=str(user.get('first_name',''))[:256]
    customer.username=str(user.get('username',''))[:64]
    customer.accepted_at=timezone.now()
    customer.document_version=s.document_version
    customer.save()
    return customer
