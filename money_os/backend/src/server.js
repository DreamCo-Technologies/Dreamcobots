import express from 'express';
import { listOpportunities, runDiscovery } from './opportunity-engine.js';
const app = express();
app.use(express.json({ limit: '32kb' }));
const state = { startedAt: new Date().toISOString(), mode: process.env.MONEY_OS_MODE || 'dry-run' };
function authorizeRun(req, res, next) {
  const token = process.env.MONEY_OS_API_TOKEN;
  if (process.env.NODE_ENV === 'production' && !token) return res.status(503).json({ error: 'MONEY_OS_API_TOKEN is required for production discovery runs.' });
  if (token && req.get('authorization') !== 'Bearer ' + token) return res.status(401).json({ error: 'Unauthorized' });
  return next();
}
app.get('/health', (_req, res) => res.json({ ok: true, service: 'dreamco-money-os', ...state }));
app.get('/api/opportunities', async (req, res, next) => { try { res.json(await listOpportunities({ limit: req.query.limit })); } catch (e) { next(e); } });
app.post('/api/run', authorizeRun, async (_req, res, next) => { try { res.json({ accepted: true, mode: state.mode, ...(await runDiscovery()) }); } catch (e) { next(e); } });
app.use((error, _req, res, _next) => { console.error(error); res.status(500).json({ error: 'Money OS request failed', detail: process.env.NODE_ENV === 'production' ? undefined : error.message }); });
const port = Number(process.env.PORT || 3100);
app.listen(port, () => console.log('DreamCo Money OS listening on ' + port + ' (' + state.mode + ')'));
