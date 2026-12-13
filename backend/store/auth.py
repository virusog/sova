import hashlib, hmac, json, time
from urllib.parse import parse_qsl
from django.conf import settings

def validate(init_data):
    if not settings.BOT_TOKEN: raise ValueError('bot_not_configured')
    pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    fields = dict(pairs)
    if len(fields)!=len(pairs): raise ValueError('duplicate_fields')
    received = fields.pop('hash','')
    check = '\n'.join(f'{k}={v}' for k,v in sorted(fields.items()))
    key = hmac.new(b'WebAppData',settings.BOT_TOKEN.encode(),hashlib.sha256).digest()
    expected = hmac.new(key,check.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(received,expected): raise ValueError('invalid_signature')
    age = time.time()-int(fields['auth_date'])
    if not -30 <= age <= 3600: raise ValueError('expired')
    user = json.loads(fields['user'])
    if not isinstance(user,dict) or type(user.get('id')) is not int: raise ValueError('invalid_user')
    return user, fields.get('start_param','')
