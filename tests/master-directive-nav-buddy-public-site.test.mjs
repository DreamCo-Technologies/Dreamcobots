import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import test from 'node:test';

const data=JSON.parse(readFileSync(new URL('../website/data/master-directive-status.json',import.meta.url),'utf8'));
const connectionGraph=JSON.parse(readFileSync(new URL('../website/data/buddy-learning-os-connections.json',import.meta.url),'utf8'));
const html=readFileSync(new URL('../website/master-build.html',import.meta.url),'utf8');
const js=readFileSync(new URL('../website/master-build.js',import.meta.url),'utf8');
const nav=readFileSync(new URL('../website/nav.js',import.meta.url),'utf8');
const controlTower=readFileSync(new URL('../website/control-tower.html',import.meta.url),'utf8');
const controlTowerJs=readFileSync(new URL('../website/control-tower.js',import.meta.url),'utf8');
const buddyCommandCenter=readFileSync(new URL('../website/buddy-command-center.html',import.meta.url),'utf8');
const worker=readFileSync(new URL('../website/service-worker.js',import.meta.url),'utf8');
const pagesWorkflow=readFileSync(new URL('../.github/workflows/deploy-buddy-pages.yml',import.meta.url),'utf8');

test('master directive tracks every numbered section with honest evidence states',()=>{
  assert.equal(data.schema,'dreamco.master_directive_status.v1');
  assert.equal(data.summary.directive_sections,311);
  assert.equal(data.items.length,311);
  assert.deepEqual(data.items.map(item=>item.section),Array.from({length:311},(_,index)=>index+1));
  assert.deepEqual(data.evidence_taxonomy,['catalogued','implemented','sandbox_verified','benchmark_verified','regression_verified','production_verified']);
  for(const item of data.items){assert.ok(data.evidence_taxonomy.includes(item.status));if(item.status!=='catalogued')assert.ok(item.evidence_refs.length>0)}
  assert.equal(data.summary.status_counts.production_verified,0);
  assert.ok(data.unified_plan.source_count>100);
  assert.equal(data.unified_plan.sources.length,data.unified_plan.source_count);
  assert.equal(data.unified_plan.lanes.length,8);
  assert.equal(data.unified_plan.coordination.dependency_aware,true);
  assert.equal(data.unified_plan.coordination.shared_file_locking_required,true);
  assert.ok(data.structured_stage_plan.group_count>0);
  assert.ok(data.structured_stage_plan.stage_count>0);
  assert.ok(data.structured_stage_plan.groups.every(group=>group.status==='declared'));
  assert.equal(data.unified_plan.sources.some(source=>source.path.startsWith('reports/')),false);
});

test('master build page renders searchable audit data and is linked in navigation',()=>{
  assert.match(html,/DreamCo Master Build/);
  assert.match(html,/id="directive-list"/);
  assert.match(html,/id="audit-grid"/);
  assert.match(html,/id="lane-grid"/);
  assert.match(html,/id="plan-source-list"/);
  assert.match(html,/Structured build-stage index/);
  assert.match(html,/id="stage-list"/);
  assert.match(js,/master-directive-status\.json/);
  assert.match(js,/evidence_refs/);
  assert.match(js,/structured_stage_plan/);
  assert.match(nav,/master-build\.html/);
  assert.match(nav,/control-tower\.html/);
  assert.match(controlTower,/DreamCo GitHub Control Tower/);
  assert.match(controlTowerJs,/data\/control-tower\/github-status\.json/);
  assert.match(controlTowerJs,/textContent/);
  assert.doesNotMatch(controlTowerJs,/innerHTML/);
  assert.match(controlTowerJs,/review_summary/);
  assert.match(controlTowerJs,/changes requested/);
  assert.match(controlTowerJs,/More PR metadata/);
  assert.match(controlTowerJs,/commit_status/);
  assert.match(buddyCommandCenter,/href=[\"']control-tower\.html[\"']/);
  assert.match(worker,/master-build\.html/);
  assert.match(worker,/buddy-learning-os-connections\.json/);
  assert.match(html,/Buddy learning OS connections/);
  assert.match(js,/buddy-learning-os-connections\.json/);
  assert.equal(connectionGraph.summary.unlinked_node_count,0);
  assert.match(worker,/master-directive-status\.json/);
  assert.match(pagesWorkflow,/python3 tools\/generate_master_directive_status\.py\n/);
});

const missionControl=readFileSync(new URL('../website/mission-control.html',import.meta.url),'utf8');
const sitemap=readFileSync(new URL('../website/sitemap.xml',import.meta.url),'utf8');
const pagesBaseline=JSON.parse(readFileSync(new URL('../config/bots/pages-feature-baseline.json',import.meta.url),'utf8'));

test('Mission Control is in shared navigation, sitemap and feature inventory',()=>{
  assert.match(sitemap, /<loc>https:\/\/dreamco-technologies\.github\.io\/Dreamcobots\/mission-control\.html<\/loc>/);
  assert.equal(pagesBaseline.pages['mission-control.html'],'working');
  const workspaces=[...missionControl.matchAll(/<article class="mc-card mc-group" data-search="[^"]+">[\s\S]*?<a href="([^"]+\.html)"/g)];
  assert.ok(workspaces.length>=18);
  assert.equal(new Set(workspaces.map(match=>match[1])).size,workspaces.length);
  for(const [,destination] of workspaces){
    assert.ok(existsSync(new URL('../website/'+destination,import.meta.url)),destination);
  }
  assert.match(missionControl,/navigation and orientation layer/);
  assert.match(missionControl,/id="mc-search"[^>]+aria-label="Filter workspaces"/);
  assert.match(missionControl,/id="mc-empty"[^>]+role="status"/);
  // Author display:flex must not override the user-agent hidden style.
  assert.match(missionControl,/\.mc-card\[hidden\]\s*\{\s*display\s*:\s*none\s*\}/);
});

test('Shared navigation resolves Mission Control at both Pages layouts and marks the current page',()=>{
  for(const folder of ['https://example.test/Dreamcobots/','https://example.test/Dreamcobots/website/']){
    const placeholder={outerHTML:''};
    const createElement=()=>({dataset:{},setAttribute(){},appendChild(){}});
    const document={
      currentScript:{src:folder+'nav.js'},
      getElementById(id){return id==='nav-placeholder'?placeholder:null;},
      querySelector(){return null;},
      createElement,
      head:{appendChild(){}},
      body:{prepend(){}},
      addEventListener(){}
    };
    runInNewContext(nav,{document,location:new URL(folder+'mission-control.html'),URL,navigator:{},window:{}});
    const anchor='<a href="'+folder+'mission-control.html" class="nav-active">Mission Control</a>';
    assert.ok(placeholder.outerHTML.includes(anchor),folder);
    assert.equal(placeholder.outerHTML.split(anchor).length,2,'exactly one Mission Control link');
  }
});

test('Mission Control filter handles initial restored search, mixed case, no results, and clear',()=>{
  const cards=[...missionControl.matchAll(/<article class="mc-card mc-group" data-search="([^"]+)">([\s\S]*?)<\/article>/g)]
    .map(([,search,contents])=>({dataset:{search},textContent:contents.replace(/<[^>]*>/g,' '),hidden:false}));
  assert.ok(cards.length>=18);
  let onInput;
  const input={value:'  MEMORY  ',addEventListener(event,listener){assert.equal(event,'input');onInput=listener;}};
  const empty={textContent:''};
  const script=[...missionControl.matchAll(/<script>([\s\S]*?)<\/script>/gi)].find(match=>match[1].includes('mc-search'))[1];
  runInNewContext(script,{document:{
    getElementById(id){return id==='mc-search'?input:empty;},
    querySelectorAll(selector){assert.equal(selector,'.mc-card[data-search]');return cards;}
  }});
  const visible=()=>cards.filter(card=>!card.hidden);
  assert.equal(visible().length,1);
  assert.match(visible()[0].dataset.search,/memory/);
  assert.equal(empty.textContent,'');
  input.value='unmatchable-workspace-query';onInput();
  assert.equal(visible().length,0);
  assert.match(empty.textContent,/No workspaces match/);
  input.value='   ';onInput();
  assert.equal(visible().length,cards.length);
  assert.equal(empty.textContent,'');
});
