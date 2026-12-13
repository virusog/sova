from django.contrib import admin
from django.urls import path
from store import views
urlpatterns = [path('api/selection/',views.selection),path('admin/',admin.site.urls),path('api/config/',views.configuration),path('api/me/',views.me),path('api/consent/',views.consent)]
