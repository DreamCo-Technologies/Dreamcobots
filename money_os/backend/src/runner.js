import { runDiscovery } from './opportunity-engine.js';
import { runOpportunityBridge } from './opportunity-bridge.js';
try {
  const report = await runDiscovery();
  const resources = await runOpportunityBridge({ operation: 'refresh_free_resources' });
  console.log(JSON.stringify({ mode: process.env.MONEY_OS_MODE || 'dry-run', status: 'completed', ...report, resource_refresh: resources.result }, null, 2));
  if (report.source_results.some(x => x.status === 'error')) process.exitCode = 1;
} catch (error) {
  console.error(JSON.stringify({ status: 'failed', error: error.message }, null, 2));
  process.exitCode = 1;
}
