from django.db import models
class BotSettings(models.Model):
    privacy_url = models.URLField('Политика конфиденциальности', blank=True)
    consent_url = models.URLField('Согласие на обработку данных', blank=True)
    document_version = models.SlugField('Версия документов', max_length=16, default='1')
    manager_username = models.CharField('Менеджер в Telegram', max_length=32, blank=True)
    error_chat_id = models.BigIntegerField('Служебная группа ошибок', null=True, blank=True)
    update_offset = models.BigIntegerField(default=0, editable=False)
    class Meta:
        verbose_name = 'настройки бота'
        verbose_name_plural = 'Настройки бота'
    def __str__(self): return 'Настройки бота'
    def save(self,*args,**kwargs):
        self.pk=1
        super().save(*args,**kwargs)
class BotText(models.Model):
    key = models.SlugField('Ключ', unique=True)
    kind = models.CharField('Тип', max_length=20, default='сообщение')
    usage = models.TextField('Где используется', blank=True)
    text = models.TextField('Текст')
    class Meta:
        verbose_name = 'текст бота'
        verbose_name_plural = 'Тексты бота'
    def __str__(self): return self.key
class Customer(models.Model):
    telegram_id = models.BigIntegerField('Telegram ID', unique=True)
    first_name = models.CharField('Имя', max_length=256, blank=True)
    username = models.CharField('Username', max_length=64, blank=True)
    referral = models.CharField('Реферальная метка', max_length=64, blank=True)
    accepted_at = models.DateTimeField('Дата согласия', null=True, blank=True)
    document_version = models.CharField('Версия документов', max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name = 'пользователь Telegram'
        verbose_name_plural = 'Пользователи Telegram'
    def __str__(self): return str(self.telegram_id)
class Selection(models.Model):
    customer = models.OneToOneField(Customer,on_delete=models.CASCADE,related_name='selection')
    data = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
