"""Explicit opt-in setup; never runs on deployment or import."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from .runbot import api
class Command(BaseCommand):
    help='Настроить кнопку приложения у собственного бота (только по явному запуску).'
    def handle(self,*args,**kwargs):
        if not settings.BOT_TOKEN:raise CommandError('BOT_TOKEN is required')
        if not settings.MINI_APP_URL.startswith('https://'):raise CommandError('HTTPS MINI_APP_URL is required')
        try:
            info=api('getMe')
            webhook=api('getWebhookInfo')
            if webhook.get('url'):raise CommandError('Webhook is active. Nothing changed; inspect the existing bot first.')
            api('setChatMenuButton',menu_button={'type':'web_app','text':'Подобрать украшения','web_app':{'url':settings.MINI_APP_URL}})
            self.stdout.write('Кнопка приложения настроена: @'+info['username'])
            self.stdout.write('BOT_USERNAME='+info['username'])
            self.stdout.write('Main Mini App включается владельцем в BotFather отдельно.')
        except CommandError:raise
        except Exception:raise CommandError('Telegram setup failed. Check token and network; secret is not logged.') from None
