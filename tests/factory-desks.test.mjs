import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const contract=JSON.parse(readFileSync('website/data/buddy-factory-desks.json'));
const script=readFileSync('website/factory-desks.js','utf8');
const module={exports:{}};
vm.runInNewContext(script,{module,globalThis:{}});
const {desks,claim,match,SESSION_LIMIT,PAGE}=module.exports;
test('canonical 500 prospective IDs and no worker binding',()=>{
  const rows=desks(contract);
  assert.equal(rows.length,500);
  assert.equal(rows[0].id,'buddy-model-001');
  assert.equal(rows[499].id,'buddy-model-500');
  assert.ok(rows.every(x=>x.plan===null));
  assert.equal(SESSION_LIMIT,10000);
  assert.equal(desks({...contract,slot_count:10000}).length,10000);
  assert.equal(desks({...contract,slot_count:20000}).length,10000);
  assert.equal(desks({...contract,slot_count:20000},10000)[0].id,'buddy-model-10001');
  assert.equal(PAGE,36);
  assert.throws(()=>desks({...contract,live_execution_verified:true}));
});
test('local reservations bounded, release and filter remain distinct from execution',()=>{
  const rows=desks(contract);
  const model={id:1,name:'Example',provider:'Provider'};
  assert.equal(claim(rows,rows[0].id,model,1,'Dreamcobots',contract.repositories),true);
  assert.equal(claim(rows,rows[1].id,model,1,'Dreamcobots',contract.repositories),false);
  assert.equal(claim(rows,rows[1].id,model,99,'Dreamcobots',contract.repositories),false);
  assert.equal(match(rows[0],'provider','all','planned'),true);
  assert.equal(match(rows[1],'','all','planned'),false);
  rows[0].plan=null;
  assert.equal(claim(rows,rows[1].id,model,1,'Dreamcobots',contract.repositories),true);
});
class Element {
  constructor(tag){this.tag=tag;this.children=[];this.handlers={};this.value='';this.textContent='';this.disabled=false;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(){this.children=[];}
  setAttribute(){}
  addEventListener(ev,fn){this.handlers[ev]=fn;}
  querySelectorAll(){return [];}
}
test('actual DOM entrypoint renders bounded pages, local add/reserve/release/remove without provider calls', async ()=>{
  const ids=new Map();
  const get=id=>{if(!ids.has(id))ids.set(id,new Element(id));return ids.get(id);};
  for(const id of ['factory-role','factory-state','factory-category','factory-provider-category'])get(id).value='all';
  get('factory-limit').value='1';
  const document={getElementById:get,createElement:tag=>new Element(tag),createTextNode:x=>x};
  const catalogWindow={};
  vm.runInNewContext(readFileSync('website/data/buddy-model-benchmarks.js','utf8'),{window:catalogWindow});
  const requests=[]; const providerData=JSON.parse(readFileSync('website/data/factory-cloud-providers.json'));
  const context={URL,window:{document,BUDDY_MODEL_BENCHMARKS:catalogWindow.BUDDY_MODEL_BENCHMARKS},document,fetch:async path=>{requests.push(path);return {ok:true,json:async()=>path.includes('cloud-providers')?providerData:contract};}};
  vm.runInNewContext(script,context);
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(get('factory-grid').children.length,36);
  assert.match(get('factory-status').textContent,/500 desks/);
  get('factory-next').handlers.click();
  assert.match(get('factory-page').textContent,/37–72/);
  get('factory-add').handlers.click();
  assert.equal(get('factory-grid').children.length,1);
  assert.match(get('factory-status').textContent,/501 desks/);
  get('factory-repository').value='Dreamcobots';get('factory-target').value='1'; get('factory-target').handlers.change();
  let card=get('factory-grid').children[0];card.children.find(x=>x?.textContent==='Reserve selected model').handlers.click();
  assert.match(get('factory-status').textContent,/1 local planning reservations/);
  card=get('factory-grid').children[0];card.children.find(x=>x?.textContent==='Release planning reservation').handlers.click();
  card=get('factory-grid').children[0];card.children.find(x=>x?.textContent==='Remove local desk').handlers.click();
  assert.match(get('factory-status').textContent,/500 desks/);
  assert.match(get('factory-provider-status').textContent,/39 of 39/);
  get('factory-provider-category').value='storage'; get('factory-provider-category').handlers.input();
  assert.equal(get('factory-provider-list').children.length,5);
  assert.deepEqual(requests,['data/buddy-factory-desks.json','data/factory-cloud-providers.json']);
});
