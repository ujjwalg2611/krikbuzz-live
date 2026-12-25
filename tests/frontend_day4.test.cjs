// Actual client logic in a tiny test harness: no browser package required.
// These tests do not replace real visual/keyboard/PWA browser verification.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const nodes = new Map();
const make = () => ({
  textContent:'', innerHTML:'', hidden:false, disabled:false, value:'',
  dataset:{}, className:'', classList:{toggle(){},contains(){return false}},
  setAttribute(){}, querySelector(){return make()}, addEventListener(){},
});
const document={getElementById:id=>{if(!nodes.has(id))nodes.set(id,make());return nodes.get(id)},
  querySelectorAll:()=>[]};
const sandbox={document,window:{addEventListener(){}},navigator:{onLine:true},
  localStorage:{getItem(){return null},setItem(){},removeItem(){}},
  console,setTimeout,clearTimeout,URL,AbortController};
const ctx=vm.createContext(sandbox);
const source=fs.readFileSync(path.join(__dirname,'../static/app.js'),'utf8')
  .replace(/renderAuth\(\);init\(\);\s*$/,'');
vm.runInContext(source,ctx);
const run=code=>vm.runInContext(code,ctx);
run(`
let renders=0, closes=0;
renderMatch=()=>renders++;
renderPrediction=()=>{};
refreshCommunity=()=>{};
renderChat=()=>{};
renderLeaderboard=()=>{};
renderSummaries=()=>{};
socket={close(){closes++}};
`);
run(`for(let seq=1;seq<=5000;seq++) handleEvent({type:'ball',seq,score:{seq}})`);
assert.equal(run('lastSeq'),5000);
assert.equal(run('feed.length'),100);
assert.equal(run('renders'),0,'replay must not redraw for every ball');
run(`handleEvent({type:'ready',seq:5000,match:{seq:5000}})`);
assert.equal(run('renders'),1);
assert.equal(run('ready'),true);
run(`handleEvent({type:'ball',seq:5000,score:{seq:5000}})`);
assert.equal(run('renders'),1,'duplicate replay is ignored');
run(`handleEvent({type:'ball',seq:5002,score:{seq:5002}})`);
assert.equal(run('closes'),1,'sequence gap forces reconnect');
assert.equal(run('lastSeq'),5000);
run(`handleEvent({type:'ready',seq:5001,match:{seq:5001}})`);
assert.equal(run('closes'),2,'ready barrier must not silently skip a delivery');
run(`handleEvent({type:'ready',seq:1,match:{seq:1}})`);
assert.equal(run('lastSeq'),1);
assert.equal(run('feed.length'),0,'server reset clears old feed');
run(`for(let id=1;id<=200;id++) addMessage({id,name:'Fan',text:'hello'})`);
assert.equal(run('messages.length'),80);
run(`addMessage({id:200,name:'Fan',text:'duplicate'})`);
assert.equal(run('messages.length'),80);
assert.equal(run('messages.at(-1).text'),'hello');
run(`mergeSummaries([{cycle:2,innings:2},{cycle:1,innings:2},{cycle:3,innings:1}])`);
assert.equal(run('summaries[0].cycle'),3);
console.log('PASS: 5000-event replay batch, bounded feed/chat, duplicate and gap detection, ready barrier, stale-cache reset, summary ordering.');
