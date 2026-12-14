'use strict';
const $=id=>document.getElementById(id);
const categories=["Trend","Momentum","Location","Signal","Volume","Room","Market"];
const maxima=[28,15,12,15,10,15,5];
const formatDay=d=>new Date(d+'T12:00:00Z').toLocaleDateString('en-US',{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'});
const num=x=>x.toLocaleString('en-US');
const score=(s,k)=>s[k].reduce((a,b)=>a+b,0);
const trend=n=>['Down','Mixed','Up'][n+1];
const cls=x=>({'Conditional':'up','Watch':'gold','Event risk':'down'}[x]||'muted');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let db, filtered=[], selected='', side='A', sorted=false, prior=new Set(), visibleSymbol='', loading=false;
const chosen=s=>side==='A'?s.pick:side;
const pts=s=>score(s,chosen(s));
function chart(s){
  if(s.t===visibleSymbol)return;
  visibleSymbol=s.t;
  const symbol=s.ex+':'+s.t.replaceAll('-','.');
  const link='https://www.tradingview.com/chart/?symbol='+encodeURIComponent(symbol);
  $('open').href=link;
  const container=document.createElement('div');
  container.className='tradingview-widget-container';
  container.innerHTML='<div class="tradingview-widget-container__widget"></div><div class="tradingview-widget-copyright"><a href="'+link+'" rel="noopener nofollow" target="_blank"><span class="blue-text">'+esc(s.t)+' chart</span></a><span class="trademark"> by TradingView</span></div>';
  const script=document.createElement('script');
  script.src='https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';
  script.async=true;
  script.textContent=JSON.stringify({symbol,theme:'dark',locale:'en',autosize:true,timezone:'America/New_York',
    style:'1',interval:'D',hide_volume:false,allow_symbol_change:false,hide_side_toolbar:true,
    hide_top_toolbar:false,save_image:false,withdateranges:true,backgroundColor:'#0d1420',gridColor:'rgba(126,155,188,0.10)'});
  const fallback=()=>{if(container.isConnected&&!container.querySelector('iframe')){
    container.querySelector('.tradingview-widget-container__widget').innerHTML='<div class="pad">The embedded chart could not load. <a target="_blank" rel="noopener" href="'+link+'">Open it on TradingView ↗</a></div>';}};
  script.onerror=fallback;
  $('chart').replaceChildren(container);
  container.append(script);
  setTimeout(fallback,14000);
}
function detail(s){
  $('detail').hidden=!s;
  $('empty').hidden=!!s;
  if(!s)return;
  selected=s.t;
  $('ticker').textContent=s.t;
  $('ex').textContent=s.ex;
  $('badge').textContent=s.status;
  $('badge').className=cls(s.status);
  $('pattern').textContent=s.pattern+'  ·  Daily '+trend(s.d).toLowerCase()+'  ·  Weekly '+trend(s.w).toLowerCase();
  $('scores').innerHTML='<span class="up">Long '+score(s,'L')+'</span><span></span><span class="down">Short '+score(s,'S')+'</span>';
  function meter(k,i){
    return '<div class="meter '+(k==='S'?'short':'')+'"><b>'+s[k][i]+'</b><div class="track"><span class="fill" style="width:'+Math.round(100*s[k][i]/maxima[i])+'%"></span></div></div>';
  }
  $('bars').innerHTML=categories.map((label,i)=>'<div>'+meter('L',i)+'<span>'+label+'</span>'+meter('S',i)+'</div>').join('');
  $('result').textContent=({
    'Conditional':'The '+(s.pick==='L'?'long':'short')+' setup met the additional risk and trend checks for '+formatDay(db.validFor)+' only.',
    'Watch':'This stock passed the screen. One or more setup conditions remain unconfirmed.',
    'Event risk':'The scanner flagged a large recent move or an earnings window. The setup is on hold.',
    'Pass':'This stock passed all four filters. Neither side met the setup criteria.'
  })[s.status];
  chart(s);
}
function select(t,mobile=false){
  const s=filtered.find(row=>row.t===t);
  if(!s)return;
  $('list').querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
  const button=document.getElementById('row-'+t);
  button?.setAttribute('aria-pressed','true');
  detail(s);
  if(mobile&&matchMedia('(max-width:800px)').matches)$('detail').scrollIntoView({block:'start'});
  else if(button){
    const bounds=button.getBoundingClientRect(), list=$('list').getBoundingClientRect();
    if(bounds.top<list.top||bounds.bottom>list.bottom)$('list').scrollTop=button.offsetTop-$('list').firstElementChild.offsetTop-40;
  }
}
function render(reset=true){
  if(!db)return;
  const query=$('find').value.trim().toUpperCase(), filter=$('filter').value;
  filtered=db.rows.filter(s=>s.t.includes(query)&&(!filter||(filter==='new'?db.prior&&!prior.has(s.t):s.status===filter)));
  if(sorted||side!=='A')filtered.sort((a,b)=>(sorted&&side!=='A'?1:-1)*(pts(a)-pts(b))||a.t.localeCompare(b.t));
  $('sort').textContent=side!=='A'&&sorted?'Score ↑':(sorted||side!=='A')?'Score ↓':'Score ↕';
  $('count').textContent=filtered.length;
  $('export').disabled=!filtered.length;
  $('list').innerHTML=filtered.map((s,i)=>{
    const long=chosen(s)==='L';
    return '<button id="row-'+s.t+'" data-symbol="'+s.t+'" aria-pressed="false" class="cols row"><span class="rank">'+(i+1)+'</span><span>'+s.t+'</span><small class="'+cls(s.status)+'">'+s.status+'</small><span class="points '+(long?'up':'down')+'">'+(long?'↗':'↘')+' '+pts(s)+'</span></button>';
  }).join('');
  if(reset)$('list').scrollTop=0;
  if(!filtered.length)detail(null);
  else select((!reset&&filtered.find(s=>s.t===selected)||filtered[0]).t);
}
function refresh(data){
  if(data.validFor<=data.asOf||data.matches!==data.rows.length||data.screened<500||data.rows.some(s=>!/^([A-Z][A-Z0-9.-]{0,14})$/.test(s.t)))throw Error('Invalid scan');
  db=data;
  $('compareBtn').disabled=false;
  prior=new Set(db.prior?.symbols||[]);
  $('date').textContent=formatDay(db.asOf);
  $('board').hidden=false;
  const count=status=>num(db.rows.filter(r=>r.status===status).length);
  const stats=[['US quotes',num(db.universe)],['Checked',num(db.validated)],['Matches',num(db.matches)],['Conditional',count('Conditional')],['Watch',count('Watch')]];
  $('stats').innerHTML=stats.map(([label,value])=>'<div class="stat"><span>'+label+'</span><b>'+value+'</b></div>').join('');
  $('coverage').textContent=num(db.screened)+' U.S. candidates after size and listing checks. '+num(db.validated)+' complete histories. '+num(db.reconciled)+' reconciled ranges. '+num(db.errors)+' data issues across the universe. Source: EchVent calculations using Yahoo Finance via yfinance.';
  const now=new Intl.DateTimeFormat('sv-SE',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date());
  const overdue=now.slice(0,10)>db.validFor||now.slice(0,10)===db.validFor&&now.slice(-5)>='16:30';
  $('status').hidden=!overdue;
  $('status').textContent=overdue?'Showing the last verified close from '+formatDay(db.asOf)+'. A newer report has not been published yet.':'';
  $('filter').querySelector('[value="new"]').disabled=!db.prior;
  render(false);
}
async function load(){
  if(loading)return;
  loading=true;
  try{
    const r=await fetch('./scan.json?t='+Math.floor(Date.now()/180000),{cache:'no-store'});
    if(!r.ok)throw Error();
    const data=await r.json();
    if(!db||data.asOf>=db.asOf)refresh(data);
  }catch{
    $('status').hidden=false;
    $('status').textContent=db?'Could not refresh. Showing the last verified close.':'Could not load the latest scan. Check the update history below or reload this page.';
  }finally{loading=false}
}
$('list').onclick=e=>{const b=e.target.closest('[data-symbol]');if(b)select(b.dataset.symbol,true)};
$('sides').onclick=e=>{
  const target=e.target.closest('[data-side]');if(!target)return;
  side=target.dataset.side;sorted=false;
  document.querySelectorAll('[data-side]').forEach(b=>b.setAttribute('aria-pressed',b===target));
  render();
};
$('sort').onclick=()=>{sorted=!sorted;render()};
$('filter').onchange=()=>render();
$('find').oninput=()=>render();
$('reset').onclick=()=>{$('find').value='';$('filter').value='';render()};
$('methodBtn').onclick=()=>$('rules').showModal();
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('changes').onclick=()=>{
  if(!db.prior)$('diff').innerHTML='<p>This full scan establishes the baseline. New and removed symbols will appear after the next published session.</p>';
  else{
    const current=new Set(db.rows.map(s=>s.t));
    const entered=[...current].filter(t=>!prior.has(t)),left=[...prior].filter(t=>!current.has(t));
    const chips=(title,rows)=>'<h3>'+title+' · '+rows.length+'</h3><div class="symbols">'+rows.sort().map(t=>'<span>'+esc(t)+'</span>').join('')+'</div>';
    $('diff').innerHTML='<p>Compared with '+formatDay(db.prior.asOf)+'. A missing symbol can reflect a failed rule or incomplete data.</p>'+chips('Entered',entered)+chips('Left',left);
  }
  $('delta').showModal();
};
$('export').onclick=()=>{
  const rows=[['Session','Symbol','Exchange','Status','Long score','Short score','Daily trend','Weekly trend','Pattern'],
    ...filtered.map(s=>[db.asOf,s.t,s.ex,s.status,score(s,'L'),score(s,'S'),trend(s.d),trend(s.w),s.pattern])];
  const csv=rows.map(r=>r.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n');
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='EchVent-'+db.asOf+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
};
document.addEventListener('keydown',e=>{
  if(document.querySelector('dialog[open]')||e.altKey||e.metaKey||e.ctrlKey||e.target.closest('input,select'))return;
  if(e.key==='/'){e.preventDefault();$('find').focus()}
  if(['ArrowDown','ArrowUp'].includes(e.key)&&filtered.length){
    e.preventDefault();const n=filtered.findIndex(s=>s.t===selected)+(e.key==='ArrowDown'?1:-1);
    if(filtered[n])select(filtered[n].t);
  }
});
load();
setInterval(()=>{if(!document.hidden)load()},180000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()});
// Read a Main Stage CSV entirely in the browser.
function parseExport(text) {
  const records = [];
  const sep = text.split('\n', 1)[0].includes(';') ? ';' : ',';
  let field = '', row = [], quoted = false;
  const input = text.replace(/^\uFEFF/, '') + '\n';
  for (let i = 0; i < input.length; i++) {
    const ch = input[i];
    if (ch === '"') {
      if (quoted && input[i+1] === '"') { field += '"'; i++; }
      else quoted = !quoted;
    } else if (!quoted && (ch === sep || ch === '\n')) {
      row.push(field.trim());
      field = '';
      if (ch === '\n') {
        if (row.some(Boolean)) records.push(row);
        row = [];
      }
    } else field += ch;
  }
  if (quoted || records.length < 2) throw Error('Choose a TradingView screener CSV with at least one symbol.');
  const headers = records.shift().map(s => s.toLowerCase());
  const ticker = headers.indexOf('symbol'), price = headers.indexOf('price');
  if (ticker < 0) throw Error('Missing the Symbol column. Choose a Main Stage CSV.');
  return records.map(r => {
    if (r.length !== headers.length || !r[ticker]) throw Error('Check the CSV for missing fields.');
    return {symbol:r[ticker], price:price >= 0 && r[price] ? Number(sep === ';' ? r[price].replace(',', '.') : r[price]) : null};
  });
}

$('compareBtn').onclick=()=>{
  $('csvFile').value='';
  $('comparison').textContent='';
  $('sessionHint').textContent='Compare with the '+formatDay(db.asOf)+' close.';
  $('compare').showModal();
};
$('csvFile').onchange=async e=>{
  const file=e.target.files[0];
  if(!file)return;
  try{
    if(file.size>10000000)throw Error('Please choose a file under 10 MB.');
    const norm=t=>t.trim().toUpperCase().split(':').pop().replaceAll('.','-');
    const imported=new Set(parseExport(await file.text()).map(s=>norm(s.symbol)));
    const live=new Set(db.rows.map(s=>norm(s.t)));
    const a=[...imported].filter(t=>!live.has(t)).sort();
    const b=[...live].filter(t=>!imported.has(t)).sort();
    $('comparison').textContent=(imported.size-a.length)+' of '+imported.size+' exported symbols matched.\n\nTradingView only ('+a.length+')  '+(a.join(', ')||'—')+'\n\nEchVent only ('+b.length+')  '+(b.join(', ')||'—')+'\n\nCheck the session date. Beta, market coverage and provider timing can differ.';
  }catch(err){$('comparison').textContent=err.message}
};
