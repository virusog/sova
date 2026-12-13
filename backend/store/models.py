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

# Money is stored in integer kopecks, never floating point.
import uuid
from django.core.validators import MinValueValidator, MaxValueValidator

class ShopSettings(models.Model):
    referral_bonus = models.PositiveIntegerField('Бонус пригласившему, коп.', default=0)
    friend_bonus = models.PositiveIntegerField('Бонус другу, коп.', default=0)
    topup_min = models.PositiveIntegerField('Минимум пополнения, коп.', default=10000)
    topup_max = models.PositiveIntegerField('Максимум пополнения, коп.', default=1000000)
    batch_size = models.PositiveSmallIntegerField('Размер подборки', default=6)
    series_length = models.PositiveSmallIntegerField('Длина серии', default=10)
    reserve_minutes = models.PositiveSmallIntegerField('Резерв, минут', default=15)
    def save(self,*args,**kwargs):
        self.pk=1
        super().save(*args,**kwargs)
    def __str__(self): return 'Настройки магазина'
    class Meta: verbose_name_plural='Настройки магазина'

class Account(models.Model):
    customer = models.OneToOneField(Customer,on_delete=models.PROTECT,related_name='account')
    code = models.UUIDField(default=uuid.uuid4,unique=True,editable=False)
    invited_by = models.ForeignKey('self',null=True,blank=True,on_delete=models.PROTECT,related_name='invited')
    order_notifications = models.BooleanField('Уведомления о заказах',default=True)
    newsletter = models.BooleanField('Рассылка',default=True)
    active = models.BooleanField('Бот доступен',default=True)
    class Meta: verbose_name_plural='Личные кабинеты'
    def __str__(self): return str(self.customer)

class Tag(models.Model):
    group = models.CharField('Группа',max_length=60)
    name = models.CharField('Тег',max_length=80,unique=True)
    def __str__(self): return self.name
    class Meta: verbose_name_plural='Словарь тегов'

class Product(models.Model):
    name = models.CharField('Название',max_length=120)
    kind = models.CharField('Тип',max_length=60)
    metal = models.CharField('Металл',max_length=60)
    size = models.CharField('Размер',max_length=30,blank=True)
    price = models.PositiveIntegerField('Цена, коп.')
    discount = models.PositiveIntegerField('Скидка, коп.',default=0)
    stock = models.PositiveIntegerField('Остаток',default=0)
    active = models.BooleanField('Включено',default=True)
    description = models.TextField('Описание',blank=True)
    concept = models.TextField('Концепция',blank=True)
    photos = models.JSONField('Ссылки на фото',default=list,blank=True)
    tags = models.ManyToManyField(Tag,through='ProductTag')
    class Meta:
        verbose_name_plural='Украшения'
        constraints=[models.CheckConstraint(condition=models.Q(discount__lte=models.F('price')),name='discount_within_price')]
    def __str__(self): return self.name

class ProductTag(models.Model):
    product=models.ForeignKey(Product,on_delete=models.CASCADE)
    tag=models.ForeignKey(Tag,on_delete=models.CASCADE)
    weight=models.FloatField(default=1,validators=[MinValueValidator(0),MaxValueValidator(10)])
    class Meta: constraints=[models.UniqueConstraint(fields=['product','tag'],name='unique_product_tag')]

class MoodImage(models.Model):
    name=models.CharField('Название',max_length=120)
    url=models.URLField('Изображение')
    active=models.BooleanField('Включено',default=True)
    tags=models.ManyToManyField(Tag,through='ImageTag')
    class Meta: verbose_name_plural='Мудборд'
    def __str__(self): return self.name

class ImageTag(models.Model):
    image=models.ForeignKey(MoodImage,on_delete=models.CASCADE)
    tag=models.ForeignKey(Tag,on_delete=models.CASCADE)
    weight=models.FloatField(default=1,validators=[MinValueValidator(0),MaxValueValidator(10)])
    class Meta: constraints=[models.UniqueConstraint(fields=['image','tag'],name='unique_image_tag')]

class Signal(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    tag=models.ForeignKey(Tag,on_delete=models.CASCADE)
    value=models.FloatField()
    kind=models.CharField(max_length=30)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='Сигналы предпочтений'

class Promo(models.Model):
    code=models.CharField('Промокод',max_length=40,unique=True)
    percent=models.PositiveSmallIntegerField('Процент',default=0,validators=[MaxValueValidator(100)])
    amount=models.PositiveIntegerField('Скидка, коп.',default=0)
    minimum=models.PositiveIntegerField('Минимальный заказ, коп.',default=0)
    limit=models.PositiveIntegerField('Лимит применений',default=1)
    starts_at=models.DateTimeField('Начало',null=True,blank=True)
    expires_at=models.DateTimeField('Окончание',null=True,blank=True)
    active=models.BooleanField('Включён',default=True)
    stackable=models.BooleanField('Сочетается со скидками',default=True)
    class Meta: verbose_name_plural='Промокоды'
    def __str__(self):return self.code

STATUSES=[('paid','Оплачен'),('shipped','Передан в доставку'),('pickup','Ждёт в пункте выдачи'),('received','Получен'),('returned','Возврат посылки'),('cancelled','Отменён')]
class Order(models.Model):
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    customer=models.ForeignKey(Customer,on_delete=models.PROTECT)
    key=models.UUIDField(unique=True)
    items=models.JSONField()
    subtotal=models.PositiveIntegerField()
    discount=models.PositiveIntegerField(default=0)
    total=models.PositiveIntegerField()
    promo=models.ForeignKey(Promo,null=True,blank=True,on_delete=models.PROTECT)
    status=models.CharField('Статус',max_length=20,choices=STATUSES,default='paid')
    track=models.CharField('Трек-номер',max_length=100,blank=True)
    sandbox=models.BooleanField('Тестовый заказ',default=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='Заказы'

class OrderEvent(models.Model):
    order=models.ForeignKey(Order,on_delete=models.PROTECT,related_name='events')
    old=models.CharField(max_length=20,blank=True)
    new=models.CharField(max_length=20)
    comment=models.TextField(blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='История статусов'

class Ledger(models.Model):
    account=models.ForeignKey(Account,on_delete=models.PROTECT,related_name='ledger')
    amount=models.BigIntegerField('Сумма, коп.')
    key=models.CharField(max_length=180,unique=True)
    comment=models.TextField('Основание')
    sandbox=models.BooleanField(default=True)
    order=models.ForeignKey(Order,null=True,blank=True,on_delete=models.PROTECT)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='Операции баланса (тестовый контур)'

class ReferralReward(models.Model):
    invited=models.OneToOneField(Account,on_delete=models.PROTECT)
    order=models.OneToOneField(Order,on_delete=models.PROTECT)
    amount=models.PositiveIntegerField()
    friend_amount=models.PositiveIntegerField(default=0)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='Реферальные начисления (тестовые)'

class Review(models.Model):
    order=models.ForeignKey(Order,on_delete=models.PROTECT)
    product=models.ForeignKey(Product,on_delete=models.PROTECT)
    rating=models.PositiveSmallIntegerField(validators=[MinValueValidator(1),MaxValueValidator(5)])
    comment=models.TextField(max_length=3000,blank=True)
    visible=models.BooleanField('Опубликован',default=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural='Отзывы'
        constraints=[models.UniqueConstraint(fields=['order','product'],name='one_review_per_order_product')]

class Notification(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.PROTECT)
    text=models.TextField()
    key=models.CharField(max_length=180,unique=True)
    sent_at=models.DateTimeField(null=True,blank=True)
    class Meta: verbose_name_plural='Очередь уведомлений'

class Mood(models.Model):
    name=models.CharField('Настроение',max_length=60)
    active=models.BooleanField(default=True)
    def __str__(self):return self.name
    class Meta: verbose_name_plural='Настроения'
class Meme(models.Model):
    mood=models.ForeignKey(Mood,on_delete=models.CASCADE)
    url=models.URLField('Ссылка на изображение')
    active=models.BooleanField(default=True)
    class Meta: verbose_name_plural='Мемы'
class MoodAnswer(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    mood=models.ForeignKey(Mood,on_delete=models.PROTECT)
    meme=models.ForeignKey(Meme,null=True,on_delete=models.SET_NULL)
    day=models.DateField()
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural='История настроений'
        constraints=[models.UniqueConstraint(fields=['customer','day'],name='one_mood_a_day')]
class Dialogue(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    direction=models.CharField(max_length=3,choices=[('in','Входящее'),('out','Исходящее')])
    text=models.TextField()
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='Журнал диалога'
class Story(models.Model):
    title=models.CharField('Название',max_length=120)
    text=models.TextField('История')
    image=models.URLField('Картинка',blank=True)
    scheduled_at=models.DateTimeField('Когда отправить (Москва)')
    active=models.BooleanField('Разрешить отправку',default=False)
    class Meta: verbose_name_plural='Рассылки'
    def __str__(self):return self.title
class StoryDelivery(models.Model):
    story=models.ForeignKey(Story,on_delete=models.PROTECT)
    account=models.ForeignKey(Account,on_delete=models.PROTECT)
    status=models.CharField(max_length=20,default='pending')
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural='Доставка рассылок'
        constraints=[models.UniqueConstraint(fields=['story','account'],name='unique_story_recipient')]
class SwipeSession(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    shown=models.JSONField(default=list)
    votes=models.JSONField(default=dict)
    finished=models.BooleanField(default=False)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta:
        verbose_name_plural='Сессии свайпов'
        constraints=[models.UniqueConstraint(fields=['customer'],condition=models.Q(finished=False),name='one_active_swipe_session')]
class RecommendationRun(models.Model):
    customer=models.ForeignKey(Customer,on_delete=models.CASCADE)
    results=models.JSONField()
    conditions=models.JSONField(default=dict)
    liked=models.BooleanField(null=True)
    created_at=models.DateTimeField(auto_now_add=True)
    class Meta: verbose_name_plural='История подборок'
