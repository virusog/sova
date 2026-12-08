"""Telegram entry point. Requires BOT_TOKEN and approved PRIVACY_URL."""
import os,json,urllib.request,time
TOKEN=os.environ['BOT_TOKEN']
APP=os.getenv('MINI_APP_URL','https://virusog.github.io/sova/')
PRIVACY=os.environ['PRIVACY_URL']
MANAGER=os.getenv('MANAGER_URL','')
def api(method, **params):
    req=urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/{method}',data=json.dumps(params).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=45) as response:
        return json.load(response)['result']
def send(chat,text,buttons):
    api('sendMessage',chat_id=chat,text=text,reply_markup={'inline_keyboard':buttons})
def choices(chat):
    send(chat,'Я помогу подобрать украшения. Что тебе ближе?',[[{'text':'Перейти к подбору украшений','web_app':{'url':APP+'?mode=swipe'}}],[{'text':'Я знаю, чего хочу','web_app':{'url':APP+'?mode=query'}}]])
offset=0
while True:
    try:
        for u in api('getUpdates',offset=offset,timeout=30,allowed_updates=['message','callback_query']):
            offset=u['update_id']+1
            if 'callback_query' in u:
                c=u['callback_query'];api('answerCallbackQuery',callback_query_id=c['id'])
                if c.get('data')=='accept': choices(c['message']['chat']['id'])
            elif 'message' in u:
                chat=u['message']['chat']['id'];text=u['message'].get('text','')
                if text.startswith('/start'):
                    send(chat,'Привет! 143 — это хороший знак! Я помогу подобрать украшения под твои предпочтения.',[[{'text':'Политика конфиденциальности','url':PRIVACY}],[{'text':'Принимаю','callback_data':'accept'}]])
                else: choices(chat)
    except Exception:
        time.sleep(3)
