import json, logging, re, time, urllib.request
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from store.models import BotText, Customer, Dialogue, Mood, Meme, MoodAnswer
from store.shop import attach
from django.utils import timezone
from store.views import config, documents_ready, register
log=logging.getLogger(__name__)
def api(method,**params):
    req=urllib.request.Request(f'https://api.telegram.org/bot{settings.BOT_TOKEN}/{method}',data=json.dumps(params).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=45) as r: result=json.load(r)
    if not result.get('ok'):raise RuntimeError('Telegram API error')
    return result['result']
def text(key):return BotText.objects.get(key=key).text
def send(chat,message,buttons=None):
    result=api('sendMessage',chat_id=chat,text=message,reply_markup={'inline_keyboard':buttons or []})
    customer=Customer.objects.filter(telegram_id=chat,accepted_at__isnull=False).first()
    if customer:Dialogue.objects.create(customer=customer,direction='out',text=message)
    return result
def app(mode):
    u=urlsplit(settings.MINI_APP_URL)
    return urlunsplit((u.scheme,u.netloc,u.path,urlencode(dict(parse_qsl(u.query),mode=mode)),u.fragment))
def choices(chat,key='selection_options'):
    send(chat,text(key),[[{'text':text('know_what_i_want_button'),'web_app':{'url':app('query')}}],[{'text':text('go_to_selection_button'),'web_app':{'url':app('swipe')}}]])
def handle(update):
    s=config()
    if 'callback_query' in update:
        c=update['callback_query'];api('answerCallbackQuery',callback_query_id=c['id'])
        if not c.get('message') or c['message']['chat']['type']!='private':return
        customer=Customer.objects.filter(telegram_id=c['from']['id'],document_version=s.document_version,accepted_at__isnull=False).first()
        action=c.get('data','')
        if customer and action=='unsubscribe':
            account=attach(customer);account.newsletter=False;account.save(update_fields=['newsletter'])
            send(c['message']['chat']['id'],'Рассылка отключена. Её можно снова включить в личном кабинете.');return
        if customer and action.startswith('mood:'):
            mood=Mood.objects.filter(pk=action[5:],active=True).first() if action[5:].isdigit() else None
            if mood:
                answer,created=MoodAnswer.objects.get_or_create(customer=customer,day=timezone.localdate(),defaults={'mood':mood})
                if created:
                    used=MoodAnswer.objects.filter(customer=customer,mood=mood,meme__isnull=False).values_list('meme_id',flat=True)
                    meme=Meme.objects.filter(mood=mood,active=True).exclude(pk__in=used).first()
                    if meme:
                        answer.meme=meme;answer.save(update_fields=['meme'])
                        api('sendPhoto',chat_id=c['message']['chat']['id'],photo=meme.url)
            choices(c['message']['chat']['id']);return
        if c.get('data','').startswith('accept:'):
            # Version in callback prevents accepting documents changed since /start.
            _,version,ref=c['data'].split(':',2)
            if not documents_ready(s) or version!=s.document_version:
                send(c['message']['chat']['id'],'Документы обновились. Отправь /start.');return
            register(c['from'],ref,s)
            choices(c['message']['chat']['id'],'selection_explanation')
        return
    m=update.get('message',{})
    if m.get('chat',{}).get('type')!='private':return
    user=m['from'];chat=m['chat']['id'];message=m.get('text','')
    customer=Customer.objects.filter(telegram_id=user['id'],document_version=s.document_version,accepted_at__isnull=False).first()
    if customer:
        Dialogue.objects.create(customer=customer,direction='in',text=message[:4096])
        if message.startswith('/start') and not MoodAnswer.objects.filter(customer=customer,day=timezone.localdate()).exists():
            moods=list(Mood.objects.filter(active=True)[:12])
            if moods:
                send(chat,'В каком ты сейчас настроении?',[[{'text':m.name,'callback_data':'mood:'+str(m.pk)}] for m in moods]);return
    # The bot is an entry point, not a questionnaire. Consent lives in Mini App.
    ref=message.partition(' ')[2] if message.startswith('/start') else ''
    ref=ref if re.fullmatch(r'[A-Za-z0-9_-]{1,40}',ref) else ''
    if settings.BOT_USERNAME:
        url='https://t.me/'+settings.BOT_USERNAME+'?'+urlencode({'startapp':ref or 'home'})
        launch={'text':text('go_to_selection_button'),'url':url}
    else:
        launch={'text':text('go_to_selection_button'),'web_app':{'url':settings.MINI_APP_URL}}
    send(chat,text('selection_explanation'),[[launch]])

class Command(BaseCommand):
    help='Один long-poll worker. Запускать только на согласованном сервере РФ.'
    def handle(self,*args,**kwargs):
        if not settings.BOT_TOKEN:raise CommandError('BOT_TOKEN is required')
        while True:
            try:
                s=config()
                for update in api('getUpdates',offset=s.update_offset,timeout=30,allowed_updates=['message','callback_query']):
                    try:handle(update)
                    except Exception:
                        # No Telegram payloads or URLs containing token in logs.
                        log.error('Bot update failed (%s)',update['update_id'])
                        m=update.get('message') or update.get('callback_query',{}).get('message',{})
                        try:
                            buttons=[[{'text':text('write_to_manager_button'),'url':'https://t.me/'+s.manager_username.lstrip('@')}]] if s.manager_username else []
                            if m.get('chat',{}).get('type')=='private':send(m['chat']['id'],text('error'),buttons)
                            if s.error_chat_id:send(s.error_chat_id,'143: ошибка обработки сообщения; проверьте журнал сервера.')
                        except Exception:log.error('Error notification failed')
                    s.update_offset=update['update_id']+1
                    s.save(update_fields=['update_offset'])
            except Exception:
                log.error('Bot polling unavailable; retrying')
                time.sleep(3)
