const {test}=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const source=fs.readFileSync('telegram-app.js','utf8');
function run(telegram){
  const calls=[],events={},vars={};
  const context={window:{Telegram:telegram},document:{body:{classList:{add:x=>calls.push(x)}},documentElement:{style:{setProperty:(k,v)=>vars[k]=v}},addEventListener:(k,v)=>events[k]=v},screen:'home',go:next=>{context.screen=next;calls.push(next)}};
  vm.runInNewContext(source,context);
  return {context,calls,events,vars};
}
test('обычный браузер работает без Telegram',()=>{
  const {context,calls}=run(undefined);context.go('cart');assert.deepEqual(calls,['cart']);
});
test('кнопка Назад возвращает из оформления в корзину; безопасные отступы',()=>{
  let back,shown=0,hidden=0;
  const tg={initData:'test-only',ready(){},expand(){},onEvent(){},contentSafeAreaInset:{bottom:34,top:12},safeAreaInset:{bottom:20},BackButton:{onClick:fn=>back=fn,show:()=>shown++,hide:()=>hidden++}};
  const {context,vars}=run({WebApp:tg});context.go('checkout');back();assert.equal(context.screen,'cart');assert.equal(vars['--tg-bottom'],'34px');assert.equal(vars['--tg-top'],'12px');assert.equal(shown,2);assert.equal(hidden,1);
});
test('неподдерживаемые функции Telegram не ломают приложение',()=>{
  const {context}=run({WebApp:{initData:'test-only'}});assert.doesNotThrow(()=>context.go('profile'));
});
