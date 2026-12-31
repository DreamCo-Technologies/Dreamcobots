import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import {buildFleetCatalog,compactCatalog,writeFleetCatalog} from '../tools/generate_bot_fleet_catalog.ts';
import {loadSupplementalBotSources,buildSupplementalBotSeeds} from '../server/seed-supplemental-bots.ts';
import {FleetRuntimeRegistry} from '../server/fleet-runtime.ts';
test('all registered growth specifications survive supplemental routing without promoting readiness',()=>{
 const sources=loadSupplementalBotSources(), seeds=buildSupplementalBotSeeds(), catalog=buildFleetCatalog();
 assert.equal(sources.length,69,`expected the canonical 69 original growth specifications; found ${sources.length}`);
 assert.equal(seeds.length,sources.length);
 assert.equal(catalog.bots.length,catalog.summary.profiles);
 assert.equal(catalog.supplemental_bots.length,69);
 assert.equal(catalog.supplemental_bots.length,sources.length);
 assert.equal(catalog.summary.supplemental_profiles,sources.length);
 assert.equal(catalog.summary.combined_routable_profiles,catalog.bots.length+catalog.supplemental_bots.length);
 const seedBySlug=new Map(seeds.map(seed=>[seed.slug,seed]));
 const runtime=FleetRuntimeRegistry.fromFile();
 for(const {profile,source} of sources){
  const raw=JSON.parse(readFileSync(source,'utf8')).bots.find((b:any)=>b.slug===profile.slug);
  assert.deepEqual(profile.capabilities,raw.capabilities);assert.equal(profile.description,raw.description);
  const seed=seedBySlug.get(profile.slug);assert.ok(seed,profile.slug);assert.equal(seed.status,'sandbox');assert.deepEqual(seed.capabilities,profile.capabilities);
  const bot=runtime.get(profile.slug);assert.ok(bot,profile.slug);
  for(const c of profile.capabilities){const result=bot.testCapability(c);assert.equal(result.status,'sandbox_contract_passed');assert.equal(result.liveExternalActionTaken,false);}
  const result=bot.execute({objective:'Prepare a sandbox acceptance test for this original specification.',input:{},requestedCapabilities:profile.capabilities,liveActionRequested:true});assert.equal(result.status,'approval_required');assert.equal(result.liveExternalActionTaken,false);
 }
});
test('supplemental count mismatch and duplicate identities are rejected',()=>{
 const catalog=JSON.parse(readFileSync('config/generated/bots.catalog.json','utf8'));
 const bad=structuredClone(catalog);bad.summary.supplemental_profiles++;assert.throws(()=>new FleetRuntimeRegistry(bad),/Supplemental/);
 const duplicate=structuredClone(catalog);duplicate.supplemental_bots[0].identity.slug=duplicate.bots[0].identity.slug;assert.throws(()=>new FleetRuntimeRegistry(duplicate),/Duplicate/);
});
test('compact published fleet preserves every canonical and supplemental profile',()=>{
 const catalog=buildFleetCatalog();
 const publicCatalog=JSON.parse(readFileSync('website/data/bot-fleet-catalog.json','utf8'));
 const {tool_sets:toolSets,...published}=publicCatalog;
 const restore=({tool_set:index,...bot}:any)=>({...bot,tool_summary:toolSets[index]});
 assert.equal(new Set(toolSets.map((tools:any)=>JSON.stringify(tools))).size,toolSets.length);
 assert.deepEqual({...published,bots:published.bots.map(restore),supplemental_bots:published.supplemental_bots.map(restore)},compactCatalog(catalog,{includeSupplemental:true}));
 const allBots=[...catalog.bots,...catalog.supplemental_bots];
 const expectedProfiles=allBots.length;
 const expectedDivisions=catalog.divisions.length+catalog.supplemental_divisions.length;
 const expectedCapabilities=allBots.reduce((total,bot)=>total+bot.capabilities.length,0);
 assert.equal(publicCatalog.bots.length,expectedProfiles);
 assert.equal(publicCatalog.summary.profiles,expectedProfiles);
 assert.equal(publicCatalog.summary.canonical_profiles,catalog.bots.length);
 assert.equal(publicCatalog.summary.supplemental_profiles,catalog.supplemental_bots.length);
 assert.equal(publicCatalog.divisions.length,expectedDivisions);
 assert.equal(publicCatalog.summary.declared_capability_slots,expectedCapabilities);
 for(const bot of [...catalog.bots,...catalog.supplemental_bots]){
  const shard=JSON.parse(readFileSync(`website/data/bot-fleet/${bot.identity.division}.json`,'utf8'));
  assert.deepEqual(shard.bots.find((item:any)=>item.identity.slug===bot.identity.slug),bot);
 }
});
test('Dream3D remains a 19-profile supplemental portfolio with its own generated shard',()=>{
 const catalog=buildFleetCatalog();
 writeFleetCatalog();
 const dream3d=JSON.parse(readFileSync('website/data/bot-fleet/Dream3D.json','utf8'));
 assert.equal(dream3d.schema,'dreamco.bot_fleet_portfolio.v1');
 assert.equal(dream3d.portfolio_type,'supplemental_specialist_portfolio');
 assert.equal(dream3d.division,'Dream3D');
 assert.equal(dream3d.source_portfolio,'App_bots/Dream3D.json');
 assert.equal(dream3d.bots.length,19);
 assert.ok(dream3d.bots.every((bot:any)=>bot.identity.division==='Dream3D'));
 assert.equal(catalog.divisions.some((division:any)=>division.name==='Dream3D'),false);
 assert.equal(catalog.supplemental_divisions.some((division:any)=>division.name==='Dream3D'),false);
});

test('published routing and sandbox certifications agree for every fleet profile',()=>{
 const context={window:{} as Record<string,any>};
 for(const path of ['website/data/buddy-routing-index.js','website/data/buddy-capability-certifications.js'])vm.runInNewContext(readFileSync(path,'utf8'),context);
 const routing=context.window.BUDDY_ROUTING_INDEX;
 const certification=context.window.BUDDY_CAPABILITY_CERTIFICATIONS;
 const catalog=JSON.parse(readFileSync('website/data/bot-fleet-catalog.json','utf8'));
 const expectedProfiles=catalog.summary.canonical_profiles+catalog.summary.supplemental_profiles;
 assert.equal(catalog.summary.profiles,expectedProfiles);
 assert.equal(routing.summary.profiles,expectedProfiles);
 assert.equal(routing.summary.canonical_profiles,catalog.summary.canonical_profiles);
 assert.equal(routing.summary.supplemental_profiles,catalog.summary.supplemental_profiles);
 assert.equal(certification.summary.profilesTested,expectedProfiles);
 assert.equal(certification.summary.declaredCapabilitiesTested,catalog.summary.declared_capability_slots);
 assert.equal(certification.summary.liveExternalFlowComplete,false);
 const routes=new Set(routing.bots.map((row:any[])=>row[0]));
 for(const bot of catalog.bots){
  assert.ok(routes.has(bot.identity.slug),bot.identity.slug);
  const evidence=certification.bots[bot.identity.slug];assert.ok(evidence,bot.identity.slug);
  assert.equal(evidence.declaredCapabilityCount,bot.capability_count);
  assert.equal(evidence.capabilityTestsPassed,bot.capability_count);
  assert.equal(evidence.capabilityTestsFailed,0);
 }
});
