async () => {
 if(!['127.0.0.1','localhost'].includes(location.hostname))throw new Error('Run only on local test site');
 const realFetch=window.fetch.bind(window), calls=[];
 const fixture={data:{favorites:[2],cart:{'2':1},votes:{'0':1},feedback:{}},revision:1};
 let consented=false;
 window.Telegram={WebApp:{initData:'synthetic-browser-test-only'}};
 window.SOVA_CONFIG={apiBase:''};
 window.fetch=async(url,options={})=>{
  if(!String(url).startsWith('/api/'))return realFetch(url,options);
  calls.push([url,options.method||'GET']);
  if(url==='/api/config/')return new Response(JSON.stringify({privacy_url:'https://example.org/privacy',consent_url:'https://example.org/consent',document_version:'1',texts:{}}));
  if(url==='/api/me/')return new Response(JSON.stringify({code:'consent_required'}),{status:403});
  if(url==='/api/consent/'){consented=true;return new Response('{"ok":true}')}
  if(url==='/api/selection/'){
   if(options.method==='PUT'){const body=JSON.parse(options.body);fixture.data=body.data;fixture.revision++}
   return new Response(JSON.stringify(fixture));
  }
  throw new Error('Unexpected endpoint');
 };
 eval(await (await realFetch('./onboarding.js')).text());
 await new Promise(r=>setTimeout(r,100));
 const accept=[...document.querySelectorAll('button')].find(b=>b.textContent==='Принимаю');
 if(!accept)throw new Error('Consent button missing');
 accept.click();await new Promise(r=>setTimeout(r,100));
 if(!consented||!favorites.has(2))throw new Error('Consent/hydration failed');
 favorites.add(5);persist();await new Promise(r=>setTimeout(r,800));
 if(!fixture.data.favorites.includes(5))throw new Error('Save did not reach API');
 return {passed:true,calls,selection:fixture.data};
}
