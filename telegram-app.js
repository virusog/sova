/* Telegram is an optional shell: the same website still works in a browser. */
(()=>{
  const tg=window.Telegram?.WebApp;
  const active=Boolean(tg?.initData);
  if(!active)return;
  document.body.classList.add('is-telegram');
  function safe(call){try{call()}catch{}}
  function viewport(){
    const inset=tg.contentSafeAreaInset||{};
    const safeInset=tg.safeAreaInset||{};
    document.documentElement.style.setProperty('--tg-bottom',Math.max(inset.bottom||0,safeInset.bottom||0)+'px');
    document.documentElement.style.setProperty('--tg-top',Math.max(inset.top||0,safeInset.top||0)+'px');
  }
  safe(()=>tg.ready());safe(()=>tg.expand());viewport();
  ['safeAreaChanged','contentSafeAreaChanged','viewportChanged'].forEach(e=>safe(()=>tg.onEvent(e,viewport)));
  const parents={checkout:'cart',cart:'home',profile:'home',chat:'home',saved:'profile',query:'home',test:'home',questions:'test',results:'home',catalog:'home'};
  const previous=go;
  function update(){safe(()=>screen==='home'?tg.BackButton.hide():tg.BackButton.show())}
  go=function(next){previous(next);update()};
  safe(()=>tg.BackButton.onClick(()=>go(parents[screen]||'home')));
  document.addEventListener('click',e=>{
    if(!e.target.closest('button'))return;
    safe(()=>tg.HapticFeedback?.selectionChanged());
  });
  update();
})();
