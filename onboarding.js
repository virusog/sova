/* Demo onboarding + optional authenticated API. No credentials in frontend. */
(()=>{
  const originalRender=render;
  const apiBase=window.SOVA_CONFIG?.apiBase;
  const live=typeof apiBase==='string';
  let config=null, allowed=!live, loading=live, error='';
  let demoStarted=read('143-intro-seen',false);
  const tg=window.Telegram?.WebApp;
  function button(label,action,primary=true){
    const b=document.createElement('button');b.className=primary?'primary':'secondary';
    b.textContent=label;b.onclick=action;return b;
  }
  function welcome(){
    app.innerHTML='<section class="question"><span class="eyebrow">143 — это хороший знак!</span><h2>Украшения, которые откликаются вам</h2><p>Отмечайте понравившиеся стили, цвета, интерьеры и текстуры. По вашим ответам мы предложим украшения. Или опишите, что вы ищете.</p><div id="intro-status" role="status"></div><div class="question-actions" id="intro-actions"></div></section>';
    const status=document.getElementById('intro-status'),actions=document.getElementById('intro-actions');
    if(!live){
      status.innerHTML='<p class="demo-note">Сейчас это демонстрация: каталог вымышленный, покупки недоступны. Предпочтения сохраняются только в этом браузере. Регистрация и сбор согласий ещё не включены.</p>';
      const start=mode=>{demoStarted=true;write('143-intro-seen',true);go(mode)};
      actions.append(button('Перейти к подбору украшений',()=>start('test')),button('Я знаю, чего хочу',()=>start('query'),false));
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
        allowed=true;loading=false;go('home');
      }catch{error='Не удалось сохранить согласие. Повторите попытку; если документы изменились, мы загрузим новую версию.';loading=false;welcome()}
    }));
  }
  async function request(path,options={}){
    const response=await fetch(apiBase+path,{...options,headers:{...options.headers,Authorization:'tma '+(tg?.initData||'')}});
    const data=await response.json();
    if(!response.ok)throw Object.assign(new Error(data.code||'request_failed'),{status:response.status,code:data.code});
    return data;
  }
  async function load(){
    loading=true;error='';render();
    try{
      config=await request('/api/config/');
      if(tg?.initData){
        try{await request('/api/me/');allowed=true}
        catch(e){if(e.code!=='consent_required')throw e}
      }
    }catch{error='Не удалось подключиться. Проверьте интернет и попробуйте ещё раз.'}
    loading=false;render();
  }
  render=function(){
    if((live&&!allowed)||(!live&&!demoStarted)){welcome();return}
    originalRender();
    if(screen==='chat'&&config?.manager_username){
      const username=config.manager_username.replace(/^@/,'');
      if(/^[A-Za-z0-9_]{5,32}$/.test(username)){
        const a=document.createElement('a');a.className='primary';a.href='https://t.me/'+username;a.textContent='Написать менеджеру';a.target='_blank';a.rel='noopener';app.querySelector('section').append(a);
      }
    }
  };
  if(live)load();else render();
})();
