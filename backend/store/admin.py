from django.contrib import admin
from .models import BotSettings, BotText, Customer
admin.site.site_header = '143 — управление приложением'
@admin.register(BotSettings)
class SettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self,request): return not BotSettings.objects.exists()
    def has_delete_permission(self,request,obj=None): return False
@admin.register(BotText)
class TextAdmin(admin.ModelAdmin):
    list_display = ['key','kind','usage','text']
    search_fields = ['key','text','usage']
@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['telegram_id','first_name','username','referral','accepted_at','document_version']
    search_fields = ['telegram_id','username','referral']
    list_filter = ['document_version','accepted_at']
    readonly_fields = ['telegram_id','first_name','username','referral','accepted_at','document_version','created_at']
    def has_add_permission(self,request): return False

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import (ShopSettings,Account,Tag,Product,ProductTag,MoodImage,ImageTag,Signal,Promo,Order,OrderEvent,Ledger,ReferralReward,Review,Notification,Mood,Meme,MoodAnswer,Dialogue,Story,StoryDelivery)
from .shop import change_status

class NoDelete(admin.ModelAdmin):
    def has_delete_permission(self,request,obj=None):return False
class ReadOnly(NoDelete):
    def has_add_permission(self,request):return False
    def has_change_permission(self,request,obj=None):return False
class ProductTags(admin.TabularInline):
    model=ProductTag
    extra=1
class ImageTags(admin.TabularInline):
    model=ImageTag
    extra=1
@admin.register(Product)
class Products(NoDelete):
    list_display=['name','kind','metal','price','discount','stock','active']
    list_filter=['kind','metal','active']
    search_fields=['name','description']
    inlines=[ProductTags]
@admin.register(MoodImage)
class Images(NoDelete):
    list_display=['name','active']
    inlines=[ImageTags]
@admin.register(Promo)
class Promos(NoDelete):
    list_display=['code','percent','amount','limit','active','expires_at']
    search_fields=['code']
@admin.register(Account)
class Accounts(NoDelete):
    list_display=['customer','invited_by','order_notifications','newsletter','active']
    readonly_fields=['customer','code','invited_by']
    def has_add_permission(self,request):return False
class OrderForm(forms.ModelForm):
    class Meta:
        model=Order
        fields='__all__'
    def clean(self):
        data=super().clean()
        if self.instance.pk:
            old=Order.objects.get(pk=self.instance.pk)
            new=data.get('status',old.status)
            from .shop import TRANSITIONS
            if new!=old.status and new not in TRANSITIONS[old.status]:raise ValidationError('Недопустимый переход статуса.')
            if new=='shipped' and not data.get('track','').strip():raise ValidationError('Для отправки нужен трек-номер.')
        return data
@admin.register(Order)
class Orders(NoDelete):
    form=OrderForm
    list_display=['id','customer','total','status','sandbox','created_at']
    list_filter=['status','sandbox','created_at']
    readonly_fields=['id','customer','key','items','subtotal','discount','total','promo','sandbox','created_at']
    def has_add_permission(self,request):return False
    def save_model(self,request,obj,form,change):
        old=Order.objects.get(pk=obj.pk)
        if old.status!=obj.status:change_status(old,obj.status,obj.track,'Администратор: '+str(request.user.pk))
        else:
            old.track=obj.track;old.save(update_fields=['track'])
@admin.register(Review)
class Reviews(NoDelete):
    list_display=['product','rating','visible','created_at']
    readonly_fields=['order','product','rating','comment','created_at']
    def has_add_permission(self,request):return False
for model in [Ledger,ReferralReward,OrderEvent,Signal,Notification,MoodAnswer,Dialogue,StoryDelivery]:admin.site.register(model,ReadOnly)
for model in [Tag,ShopSettings,Mood,Meme,Story]:admin.site.register(model,NoDelete)

from .models import SwipeSession,RecommendationRun
admin.site.register(SwipeSession,ReadOnly)
admin.site.register(RecommendationRun,ReadOnly)
