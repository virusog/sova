from django.contrib import admin
from django.urls import path
from store import views, shop_views
urlpatterns = [path('api/selection/',views.selection),path('admin/',admin.site.urls),path('api/config/',views.configuration),path('api/me/',views.me),path('api/consent/',views.consent)]

urlpatterns += [path('api/shop/'+name+'/',view) for name,view in [('profile',shop_views.profile),('topup',shop_views.topup),('catalog',shop_views.catalog),('quote',shop_views.cart_quote),('orders',shop_views.orders),('reviews',shop_views.review),('recommendations',shop_views.recommendations),('signals',shop_views.signal),('swipes',shop_views.swipes),('feedback',shop_views.recommendation_feedback)]]
