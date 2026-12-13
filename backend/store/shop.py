"""Atomic sandbox commerce. No live payment confirmation endpoint exists."""
import uuid
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from .models import Account, ShopSettings, Product, Promo, Order, OrderEvent, Ledger, ReferralReward, Notification

def options(): return ShopSettings.objects.get_or_create(pk=1)[0]
def balance(account): return account.ledger.filter(sandbox=True).aggregate(total=Sum('amount'))['total'] or 0

def attach(customer, ref='', created=False):
    account,_=Account.objects.get_or_create(customer=customer)
    if created and ref.startswith('r_'):
        try: parent=Account.objects.filter(code=uuid.UUID(hex=ref[2:])).exclude(pk=account.pk).first()
        except ValueError: parent=None
        if parent:
            account.invited_by=parent
            account.save(update_fields=['invited_by'])
    return account

def quote(items, code=''):
    if not isinstance(items,dict) or not items or len(items)>100: raise ValueError('invalid_cart')
    if not isinstance(code,str) or len(code)>40:raise ValueError('invalid_promo')
    lines=[]
    for ident,qty in sorted(items.items()):
        if not isinstance(ident,str) or len(ident)>10 or not ident.isdigit() or type(qty) is not int or not 1<=qty<=99: raise ValueError('invalid_cart')
        p=Product.objects.select_for_update().filter(pk=int(ident),active=True).first()
        if not p or p.stock<qty: raise ValueError('stock_changed')
        lines.append({'id':p.pk,'name':p.name,'quantity':qty,'price':p.price,'discount':p.discount,'size':p.size})
    subtotal=sum(x['price']*x['quantity'] for x in lines)
    discount=sum(x['discount']*x['quantity'] for x in lines)
    promo=None
    if code:
        promo=Promo.objects.select_for_update().filter(code=code.upper(),active=True).first()
        now=timezone.now()
        if not promo or (promo.starts_at and now<promo.starts_at) or (promo.expires_at and now>=promo.expires_at): raise ValueError('promo_expired_or_missing')
        if promo.order_set.exclude(status='cancelled').count()>=promo.limit: raise ValueError('promo_limit')
        if subtotal-discount<promo.minimum: raise ValueError('promo_minimum')
        if not promo.stackable and discount:raise ValueError('promo_not_stackable')
        discount+=min(subtotal-discount,(subtotal-discount)*promo.percent//100+promo.amount)
    return lines,subtotal,discount,promo

@transaction.atomic
def sandbox_order(customer,items,key,code='',expected_total=None):
    if not settings.SHOP_SANDBOX: raise ValueError('payments_not_connected')
    account=Account.objects.select_for_update().get(pk=attach(customer).pk)
    key=uuid.UUID(str(key))
    existing=Order.objects.filter(key=key).first()
    if existing:
        if existing.customer_id!=customer.pk:raise ValueError('invalid_key')
        return existing
    lines,subtotal,discount,promo=quote(items,code)
    total=subtotal-discount
    if type(expected_total) is not int or expected_total!=total:raise ValueError('price_changed')
    if balance(account)<total:raise ValueError('insufficient_balance')
    order=Order.objects.create(customer=customer,key=key,items=lines,subtotal=subtotal,discount=discount,total=total,promo=promo)
    for item in lines:
        p=Product.objects.select_for_update().get(pk=item['id'])
        p.stock-=item['quantity'];p.save(update_fields=['stock'])
    Ledger.objects.create(account=account,amount=-total,key='order:'+str(order.pk),comment='Тестовая оплата заказа',order=order)
    OrderEvent.objects.create(order=order,new='paid')
    # The lock on the invitee serializes first-purchase decisions.
    if account.invited_by_id and total>0 and not ReferralReward.objects.filter(invited=account).exists() and not Order.objects.filter(customer=customer).exclude(pk=order.pk).exists():
        s=options()
        ReferralReward.objects.create(invited=account,order=order,amount=s.referral_bonus,friend_amount=s.friend_bonus)
        for target,amount,suffix in [(account.invited_by,s.referral_bonus,'parent'),(account,s.friend_bonus,'friend')]:
            if amount:
                Ledger.objects.create(account=target,amount=amount,key='ref:'+str(order.pk)+suffix,comment='Тестовый бонус за первый заказ друга',order=order)
                Notification.objects.get_or_create(customer=target.customer,key='ref:'+str(order.pk)+suffix,defaults={'text':'Тестовый бонус за приглашение начислен.'})
    if account.order_notifications:
        Notification.objects.create(customer=customer,key='paid:'+str(order.pk),text='Тестовый заказ оплачен. Реальные деньги не списывались.')
    return order

TRANSITIONS={'paid':{'shipped','cancelled'},'shipped':{'pickup'},'pickup':{'received','returned'},'returned':{'cancelled'},'received':set(),'cancelled':set()}
@transaction.atomic
def change_status(order,new,track='',comment=''):
    order=Order.objects.select_for_update().get(pk=order.pk)
    if new not in TRANSITIONS[order.status]:raise ValueError('invalid_status_transition')
    if new=='shipped' and not track.strip():raise ValueError('track_required')
    if new=='cancelled':
        if not order.sandbox:raise ValueError('live_refunds_not_connected')
        a=Account.objects.select_for_update().get(customer=order.customer)
        Ledger.objects.get_or_create(key='refund:'+str(order.pk),defaults={'account':a,'amount':order.total,'comment':'Возврат тестовой оплаты','order':order})
        for item in order.items:
            p=Product.objects.select_for_update().get(pk=item['id']);p.stock+=item['quantity'];p.save(update_fields=['stock'])
        # Reverse rewards for cancelled orders, with an explicit ledger trail.
        for entry in list(Ledger.objects.filter(order=order,key__startswith='ref:')):
            Ledger.objects.get_or_create(key='reverse:'+entry.key,defaults={'account':entry.account,'amount':-entry.amount,'comment':'Отмена тестового бонуса','order':order})
    previous=order.status;order.status=new;order.track=track or order.track;order.save(update_fields=['status','track'])
    OrderEvent.objects.create(order=order,old=previous,new=new,comment=comment)
    if attach(order.customer).order_notifications:
        Notification.objects.get_or_create(customer=order.customer,key='status:'+str(order.pk)+new,defaults={'text':'Тестовый заказ: '+order.get_status_display()})
    return order
