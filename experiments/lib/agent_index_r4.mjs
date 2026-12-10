// R4 ablation: reindex the same corpus in a fresh workspace, BM25 only.
// Based on qwen-prep/scripts/index.ts; no Qwen API call is needed.
import { pathToFileURL } from 'node:url';
import { resolve, join } from 'node:path';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';

const [wsArg, outArg] = process.argv.slice(2);
if (!wsArg || !outArg) throw new Error('Usage: node agent_index_r4.mjs <new-ws> <result-dir>');
const ws = resolve(wsArg), out = resolve(outArg);
if (existsSync(join(ws, '.autorag'))) throw new Error('R4 requires a fresh workspace');
const source = '/home/orca/data/bootcamp-dummynator-scale/documents';
const arm = JSON.parse(readFileSync(new URL('../configs/R4.json', import.meta.url), 'utf8'));
const config = {
  searchPaths: [source], workspacePath: ws, memoryPath: join(ws, 'memory.json'),
  languages: ['ko', 'en'],
  minSync: { enabled: true, autoInstall: false, binaryPath: resolve(process.env.MINSYNC_BINARY), ...arm.minSync },
  dupey: { enabled: false }, excludeExactDuplicates: false
};
mkdirSync(ws, { recursive: true, mode: 0o700 });
mkdirSync(out, { recursive: true, mode: 0o700 });
const configPath = join(ws, 'config.json');
writeFileSync(configPath, JSON.stringify(config, null, 2), { mode: 0o600 });
const { createAutoRAGLite } = await import(pathToFileURL(resolve(process.env.AUTORAG_LITE_MODULE)).href);
const lite = createAutoRAGLite({ env: { ...process.env, AUTORAG_CONFIG: configPath } });
const started = Date.now();
let result, error = null;
try {
  result = await lite.refresh(false, { methods: ['minsync'] });
} catch (e) {
  error = e?.name ?? 'Error';
}
const report = { source, workspace: ws, index_ms: Date.now() - started, error, result };
let text = JSON.stringify(report, null, 2);
for (const name of ['QWEN_API_KEY', 'LANGSMITH_API_KEY']) {
  if (process.env[name]) text = text.split(process.env[name]).join('[SECRET]');
}
writeFileSync(join(out, 'index-result.json'), text, { mode: 0o600 });
console.log(JSON.stringify({ index_ms: report.index_ms, ok: result?.minsync?.ok, error }));
process.exit(error || !result?.minsync?.ok ? 1 : 0);
