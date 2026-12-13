async () => {
  if(location.hostname!=='127.0.0.1')throw new Error('Local synthetic test only');
  const start=document.querySelector('#intro-actions button');if(start)start.click();
  const calls=[];
  const product={id:1,name:'Тестовое кольцо',type:'Кольцо',metal:'Серебро',size:'17',price:10000,discount:0,stock:2,description:'Синтетический каталог',concept:'',photos:[],reviews:[]};
  const profile={sandbox:true,balance:50000,referral_url:'https://t.me/example_test_bot?startapp=r_synthetic',referral_bonus:500,friend_bonus:0,invited:2,bonuses:1000,order_notifications:true,newsletter:true,topup_min:10000,topup_max:100000,ledger:[],orders:[]};
  window.SOVA_CONFIG={apiBase:''};
  window.SovaApi={ready:true,request:async(path,options={})=>{
    calls.push({path,method:options.method||'GET'});
    if(path.endsWith('/profile/')){if(options.body)Object.assign(profile,JSON.parse(options.body));return profile;}
    if(path.endsWith('/catalog/'))return {products:[product]};
    if(path.endsWith('/quote/'))return {subtotal:10000,discount:0,total:10000};
    if(path.endsWith('/orders/'))return {orders:[]};
    return {ok:true};
  }};
  const script=await fetch('./shop-ui.js').then(r=>r.text());(0,eval)(script);
  const settle=()=>new Promise(resolve=>setTimeout(resolve,100));
  go('profile');await settle();
  const referral=document.querySelector('input[readonly]')?.value===profile.referral_url;
  const checkbox=document.querySelector('input[type=checkbox]');checkbox.checked=false;checkbox.dispatchEvent(new Event('change'));await settle();
  const preferences=profile.order_notifications===false;
  go('catalog');await settle();
  const catalog=document.querySelector('[data-open]')?.textContent==='Подробнее';
  document.querySelector('[data-open]').click();
  const details=document.querySelector('#modal-body h2')?.textContent===product.name;modal.close();
  window.dispatchEvent(new CustomEvent('sova-hydrate',{detail:{cart:{'1':1}}}));
  go('checkout');await settle();
  const checkout=app.textContent.includes('Подтвердить тестовую оплату')&&!app.querySelector('input[type=tel]');
  go('orders');await settle();const emptyOrders=app.textContent.includes('Заказов пока нет');
  return {referral,preferences,catalog,details,checkout,emptyOrders,requests:calls.length};
}
