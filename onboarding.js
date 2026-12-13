/* Demo onboarding + optional authenticated API. No credentials in frontend. */
(()=>{
  const originalRender=render;
  const apiBase=window.SOVA_CONFIG?.apiBase;
  const live=typeof apiBase==='string';
  let config=null, allowed=!live, loading=live, error='';
  let revision=0, syncing=false, hydrated=false, timer, lastSaved='', syncNote='';
  let introSeen=read('143-bot-intro-v1',false), replayIntro=false;
  const tg=window.Telegram?.WebApp;
  function button(label,action,primary=true){
    const b=document.createElement('button');b.className=primary?'primary':'secondary';
    b.textContent=label;b.onclick=action;return b;
  }
  // Default copy mirrors backend/store/management/commands/seed.py.
  // Live installations use edited bot texts from /api/config/ instead.
  const introDefaults={
    greeting:'Привет! Я помогу подобрать украшения под твои предпочтения.',
    selection_explanation:'Я буду показывать стили, интерьеры, цвета и текстуры. Отмечай, что нравится: по этим ответам подберём украшения.',
    selection_options:'Как будем подбирать украшения?',
    go_to_selection_button:'Перейти к подбору украшений',
    know_what_i_want_button:'Я знаю, чего хочу'
  };
  const introText=key=>config?.texts?.[key]||introDefaults[key];
  function welcome(){
    if(window.SovaApi)window.SovaApi.ready=false;
    app.innerHTML='<section class="question intro landing"><img class="landing-logo" src="./brand-logo.png" alt="143 — это хороший знак!"><h1>Приветствуем вас во вселенной 143!</h1><p class="landing-greeting">Выбирайте с удовольствием</p><div class="landing-links" id="intro-actions"></div><div id="intro-status" role="status"></div></section>';
    const status=document.getElementById('intro-status'),actions=document.getElementById('intro-actions');
    if(!live||allowed){
      if(!live)status.innerHTML='<p class="demo-note">Сейчас это демонстрация: каталог вымышленный, покупки недоступны. Предпочтения сохраняются только в этом браузере. Регистрация и сбор согласий ещё не включены.</p>';
      const start=mode=>{introSeen=true;replayIntro=false;write('143-bot-intro-v1',true);write('143-intro-seen',true);go(mode)};
      const values=button('Познакомимся ближе?',()=>{
        modalBody.innerHTML='<h2>Познакомимся ближе?</h2><p>143 — это вселенная украшений, вдохновения и маленьких открытий о себе.</p><p>Мы верим: выбирать можно с удовольствием, без спешки и давления. Через образы, настроение и то, что вам близко, вы находите украшения, в которых узнаёте себя.</p><p>Здесь можно исследовать свой вкус, сохранять находки и просто вдохновляться. Не обязательно покупать — важно почувствовать: «Это моё».</p>';
        modal.setAttribute('aria-label','Смыслы и ценности вселенной 143');modal.showModal();
      },false);
      values.id='intro-values';
      const hint=document.createElement('small');hint.textContent='Смыслы и ценности вселенной 143';values.append(hint);
      const swipe=button('Подобрать то, что подойдет именно вам',()=>start('test'),false);swipe.id='intro-swipe';
      const query=button('Я знаю, что мне нужно',()=>start('query'),false);query.id='intro-query';
      actions.append(values,swipe,query);
      return;
    }
    if(loading){status.textContent='Проверяем вход…';return}
    if(error){status.textContent=error;actions.append(button('Повторить',load));return}
    if(!tg?.initData){status.textContent='Для регистрации откройте приложение из нашего Telegram-бота. Демонстрация доступна на публичном сайте.';return}
    if(!config?.privacy_url||!config?.consent_url){status.textContent='Документы ещё готовятся. Регистрация пока недоступна.';return}
    status.textContent='Перед началом ознакомьтесь с документами. Нажимая «Принимаю», вы даёте согласие на обработку персональных данных.';
    for(const [label,url] of [['Политика конфиденциальности',config.privacy_url],['Согласие на обработку данных',config.consent_url]]){
      const a=document.createElement('a');a.textContent=label;a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.style.display='block';status.append(a);
    }
    actions.append(button(config.texts?.accept_button||'Принимаю',async()=>{
      try{
        loading=true;welcome();
        await request('/api/consent/',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accepted:true,document_version:config.document_version})});
        await hydrate();allowed=true;loading=false;introSeen=false;render();
      }catch{error='Не удалось сохранить согласие. Повторите попытку; если документы изменились, мы загрузим новую версию.';loading=false;welcome()}
    }));
  }
  async function request(path,options={}){
    const response=await fetch(apiBase+path,{...options,headers:{...options.headers,Authorization:'tma '+(tg?.initData||'')}});
    const data=await response.json();
    if(!response.ok)throw Object.assign(new Error(data.code||'request_failed'),{status:response.status,code:data.code});
    return data;
  }
  window.SovaApi={request, ready:false};
  async function load(){
    loading=true;error='';render();
    try{
      config=await request('/api/config/');
      if(tg?.initData){
        try{await request('/api/me/');await hydrate();allowed=true}
        catch(e){if(e.code!=='consent_required')throw e}
      }
    }catch{error='Не удалось подключиться. Проверьте интернет и попробуйте ещё раз.'}
    loading=false;render();
  }
  function snapshot(){return {favorites:[...favorites],cart:read('143-cart',{}),votes:state.votes,feedback:state.feedback,session:{order:state.order,index:state.index,done:state.done}}}
  function status(message){
    syncNote=message;
    const label=document.getElementById('sync-status');if(label)label.textContent=message;
  }
  async function hydrate(){
    const result=await request('/api/selection/');
    revision=result.revision;
    // Server owns cross-device selections. Never import another Telegram account's local cache.
    const data=result.data;
    favorites=new Set(data.favorites||[]);state=fresh();
    state.votes=data.votes||{};state.feedback=data.feedback||{};
    if(data.session){state.order=data.session.order;state.index=data.session.index;state.done=data.session.done;}else state.done=Object.keys(state.votes).length>=8;extra=[];write('sova-local-cohort',[]);
    window.dispatchEvent(new CustomEvent('sova-hydrate',{detail:{cart:data.cart||{}}}));
    persist();lastSaved=JSON.stringify(snapshot());hydrated=true;
    status('Выбор сохранён в вашем аккаунте');
  }
  async function sync(){
    if(!live||!allowed||!hydrated||syncing)return;
    const data=snapshot(),encoded=JSON.stringify(data);
    if(encoded===lastSaved)return;
    syncing=true;status('Сохраняем выбор…');
    try{
      const result=await request('/api/selection/',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({data,revision})});
      revision=result.revision;lastSaved=encoded;status('Выбор сохранён в вашем аккаунте');
    }catch(e){
      if(e.code==='conflict'){
        // No silent overwrite of another device. Stop saving until explicit reload.
        hydrated=false;status('Выбор изменён на другом устройстве. Переоткройте приложение для загрузки актуальной версии.');
      }else if(e.status===401||e.status===403){
        hydrated=false;allowed=false;status('Переоткройте приложение для входа.');error='Вход истёк или документы обновились. Переоткройте приложение из Telegram.';render();
      }else status('Не удалось сохранить. Выбор остался на этом устройстве; попробуем при восстановлении связи.');
    }finally{
      syncing=false;
      if(lastSaved!==JSON.stringify(snapshot())&&hydrated&&syncNote==='Выбор сохранён в вашем аккаунте')timer=setTimeout(sync,600);
    }
  }
  window.addEventListener('sova-change',()=>{clearTimeout(timer);timer=setTimeout(sync,600)});
  window.addEventListener('online',sync);
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')sync()});
  render=function(){
    if((live&&!allowed)||screen==='home'||!introSeen||replayIntro){welcome();return}
    if(live){window.SovaApi.ready=true;window.dispatchEvent(new CustomEvent('sova-ready',{detail:config}));}
    originalRender();
    if(screen==='profile'){
      const again=button('Знакомство с 143',()=>{replayIntro=true;render();app.querySelector('h2')?.focus()},false);
      again.id='replay-intro';app.querySelector('section')?.append(again);
    }
    if(live){const p=document.createElement('p');p.id='sync-status';p.className='sync-status';p.setAttribute('role','status');p.textContent=syncNote;app.prepend(p)}
    if(screen==='chat'&&config?.manager_username){
      const username=config.manager_username.replace(/^@/,'');
      if(/^[A-Za-z0-9_]{5,32}$/.test(username)){
        const a=document.createElement('a');a.className='primary';a.href='https://t.me/'+username;a.textContent='Написать менеджеру';a.target='_blank';a.rel='noopener';app.querySelector('section').append(a);
      }
    }
  };
  if(live)load();else render();
})();
