import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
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

test('nav links to the reviewed public documentation route', () => {
  assert.match(nav, /href:\s*'public-documentation\.html',\s*label:\s*'Public documentation'/);
  const publicDocs = readFileSync(new URL('../website/public-documentation.html', import.meta.url), 'utf8');
  assert.match(publicDocs, /data\/public-documentation-discovery\.json/);
  assert.match(pagesWorkflow, /python3 tools\/stage_public_pages\.py --target public_site/);
  assert.doesNotMatch(pagesWorkflow, /source:\s*\.\/docs/);
});
