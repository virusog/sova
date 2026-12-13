from django.core.management.base import BaseCommand,CommandError
from django.utils import timezone
from django.db import transaction
from store.models import Story,StoryDelivery,Account
from store.management.commands.runbot import api
class Command(BaseCommand):
    help='Один проход рассылки. По умолчанию просмотр; отправка только с --send.'
    def add_arguments(self,parser):parser.add_argument('--send',action='store_true')
    def handle(self,*args,**options):
        now=timezone.localtime()
        if not 9<=now.hour<21:
            self.stdout.write('Ночное время: рассылка не отправляется.');return
        for story in Story.objects.filter(active=True,scheduled_at__lte=now):
            for a in Account.objects.filter(newsletter=True,active=True):
                if StoryDelivery.objects.filter(story=story,account=a).exists():continue
                if not options['send']:
                    self.stdout.write(f'Готово к отправке: история {story.pk}, аккаунт {a.pk}');continue
                # Claim before delivery; ambiguous network failures require manual review, not duplicates.
                with transaction.atomic():
                    delivery,created=StoryDelivery.objects.get_or_create(story=story,account=a,defaults={'status':'sending'})
                if not created:continue
                try:
                    params={'chat_id':a.customer.telegram_id,'reply_markup':{'inline_keyboard':[[{'text':'Отписаться','callback_data':'unsubscribe'}]]}}
                    if story.image:api('sendPhoto',photo=story.image,caption=story.text[:1024],**params)
                    else:api('sendMessage',text=story.text[:4096],**params)
                    delivery.status='sent'
                except Exception:delivery.status='unknown'
                delivery.save(update_fields=['status'])
