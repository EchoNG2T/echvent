// Public availability check and scanner logic tests. No browser login or secrets.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const vm = require("node:vm");
const files = ["index.html","style.css","icon.svg","app.js","scan.json"];
const read = name=>readFileSync("site/"+name,"utf8");
const data=JSON.parse(read("scan.json"));

async function checkAvailability() {
  const root="https://echong2t.github.io/echvent/";
  for(let i=0;i<6;i++){
    try {
      await Promise.all(files.map(async name=>{
        const path=name==="index.html"?"":name;
        const res=await fetch(root+path+"?deployment="+process.env.GITHUB_RUN_ID+"-"+i,
          {signal:AbortSignal.timeout(15000),redirect:"error"});
        assert.equal(res.status,200,path);
        const body=await res.text();
        if (body.trim()!==read(name).trim())throw Error(name+" is still propagating");
      }));
      console.log("HTTP 200 for public page, styles, icon, app and data at",root);
      return;
    } catch (e) {
      if (i===5)throw e;
      console.log("Waiting on Pages edge cache",e.message.slice(0,100));
      await new Promise(ok=>setTimeout(ok,15000));
    }
  }
}

async function checkViews(){
  const elements = {};
  function element(){
    return {
      hidden:false, value:"", innerHTML:"", textContent:"", children:[],
      setAttribute(){}, querySelector(){return element()}, append(e){this.children.push(e)},
      replaceChildren(e){this.children=[e]}, getBoundingClientRect(){return {top:0,bottom:1}},
      firstElementChild:{offsetTop:0},addEventListener(){},showModal(){},scrollIntoView(){}
    }
  }
  const document={createElement:element,getElementById(id){return elements[id]??=element()},
    querySelectorAll(){return []},addEventListener(){}};
  const ctx=vm.createContext({document,setTimeout(){},setInterval(){},
    fetch:async()=>({ok:true,json:async()=>data})});
  vm.runInContext(read("app.js"),ctx);
  await new Promise(ok=>setImmediate(ok));
  const state=source=>vm.runInContext(source,ctx);
  assert.equal(elements.count.textContent,data.matches);
  assert.equal(elements.board.hidden,false);
  assert.equal(elements.stats.innerHTML.includes('Matches'),true);
  assert.equal(state("parseExport('Symbol,Price\\nAAA,10')[0].symbol"),'AAA');
  for (const row of data.rows) {
    state("select("+JSON.stringify(row.t)+")");
    assert.equal(elements.ticker.textContent,row.t);
    const script=elements.chart.children[0].children[0];
    assert.equal(script.src,"https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js");
    assert.equal(JSON.parse(script.textContent).symbol,row.ex+":"+row.t.replaceAll("-","."));
    assert.equal(elements.badge.textContent,row.status);
  }
  for(const side of ['A','L','S']){
    state("side='"+side+"';render()");
    assert.equal(elements.count.textContent,data.matches);
    if(side!=="A")assert(state("filtered.every((r,i)=>i===0||pts(filtered[i-1])>=pts(r))"));
  }
  for(const status of ["Conditional","Watch","Pass","Event risk"]){
    elements.filter.value=status;
    elements.filter.onchange();
    assert.equal(elements.count.textContent,data.rows.filter(s=>s.status===status).length);
  }
  elements.reset.onclick();
  elements.find.value='~~~';
  elements.find.oninput();
  assert.equal(elements.empty.hidden,false);
  elements.reset.onclick();
  assert.equal(elements.count.textContent,data.matches);
  if(data.rows.length){
    const sym=data.rows.at(-1).t;
    elements.find.value=sym.toLowerCase();elements.find.oninput();
    assert.equal(elements.count.textContent,data.rows.filter(s=>s.t.includes(sym)).length);
  }
  console.log("Verified search, filters, ranking order, CSV parsing and chart configuration for",data.matches,"symbols on",data.asOf);
}
(async()=>{await checkViews(); if(process.argv.includes('--live'))await checkAvailability()})().catch(e=>{console.error(e);process.exitCode=1});
