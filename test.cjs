const fs=require('node:fs'), assert=require('node:assert/strict');
const s=JSON.parse(fs.readFileSync('site/scan.json','utf8'));
const html=fs.readFileSync('site/index.html','utf8'),js=fs.readFileSync('site/app.js','utf8');
const keys=(data,keys)=>assert.deepEqual(Object.keys(data).sort(),keys.sort());
keys(s,['asOf','validFor','universe','screened','validated','matches','errors','reconciled','completedAt','rows',...('prior'in s?['prior']:[])]);
assert(s.screened>=500&&s.universe>=s.screened&&s.validated>=s.rows.length&&s.screened>=s.validated);
assert.equal(s.matches,s.rows.length);
assert.equal(new Set(s.rows.map(item=>item.t)).size,s.matches);
assert(s.validFor>s.asOf&&s.asOf===s.completedAt.slice(0,10));
if(s.prior){
  keys(s.prior,['asOf','symbols']);
  assert(s.prior.asOf<s.asOf);
  assert(s.prior.symbols.every(t=>/^[A-Z][A-Z0-9.-]{0,14}$/.test(t)));
}
for(const item of s.rows){
  keys(item,['t','ex','status','pick','L','S','d','w','pattern']);
  assert(/^[A-Z][A-Z0-9.-]{0,14}$/.test(item.t));
  assert(['NYSE','NASDAQ','AMEX','NYSEARCA','CBOE'].includes(item.ex));
  assert(['Watch','Conditional','Event risk','Pass'].includes(item.status));
  assert(['L','S'].includes(item.pick));
  assert([-1,0,1].includes(item.d)&&[-1,0,1].includes(item.w));
  assert(/^[A-Za-z0-9 ]+$/.test(item.pattern));
  for(const key of ['L','S']){
    assert.equal(item[key].length,7);
    assert(item[key].every((n,i)=>Number.isInteger(n)&&n>=0&&n<=[28,15,12,15,10,15,5][i]));
  }
}
for(const [_,id] of js.matchAll(/\$\('([a-zA-Z]+)'\)/g))assert(html.includes('id="'+id+'"'),'missing '+id);
assert.deepEqual(fs.readdirSync('site').filter(x=>!x.startsWith('.')).sort(),['app.js','icon.svg','index.html','scan.json','style.css']);
console.log('Verified',s.asOf,s.matches,'ranked symbols and the public file allowlist.');
