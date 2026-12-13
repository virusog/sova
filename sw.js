const CACHE='sova-pwa-v8-universe-landing';
const APP_SHELL=['./','./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png','./brand-logo.png','./editorial.css','./app-config.js','./onboarding.js','./shop-ui.js','./telegram-app.js','./assets/hero.webp','./assets/mood0.webp','./assets/mood1.webp','./assets/jewel0.webp','./assets/jewel1.webp','./assets/jewel2.webp','./assets/jewel3.webp'];
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(APP_SHELL)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('sova-pwa-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
});
self.addEventListener('fetch',event=>{
  const request=event.request,url=new URL(request.url);
  if(request.method!=='GET'||url.origin!==self.location.origin)return;
  if(request.mode==='navigate'){
    event.respondWith(fetch(request).then(response=>{
      if(response.ok){const clone=response.clone();event.waitUntil(caches.open(CACHE).then(cache=>cache.put('./index.html',clone)));}
      return response;
    }).catch(()=>caches.match('./index.html').then(response=>response||Response.error())));
    return;
  }
  if(!APP_SHELL.some(path=>new URL(path,self.registration.scope).href===url.href))return;
  event.respondWith(caches.match(request).then(cached=>cached||fetch(request)));
});
