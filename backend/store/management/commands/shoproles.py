from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group,Permission
class Command(BaseCommand):
    help='Создать роли, сохранив уже выданные дополнительные разрешения.'
    def handle(self,*args,**kwargs):
        roles={'Менеджер':{'customer','account','order','orderevent','review'},'Контент-менеджер':{'product','producttag','tag','moodimage','imagetag','mood','meme','story','bottext'},'Администратор магазина':None}
        for name,models in roles.items():
            g,_=Group.objects.get_or_create(name=name)
            permissions=Permission.objects.filter(content_type__app_label='store')
            if models:permissions=permissions.filter(content_type__model__in=models)
            g.permissions.add(*permissions.exclude(codename__startswith='delete_'))
        self.stdout.write('Роли созданы. Учётные записи и пароли автоматически не создаются.')
