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
