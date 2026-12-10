// V2-only Agent runner, derived from agent_eval.mjs; no old result/cache writes.
// --config JSON supplies arm, topK and Agent option overrides (e.g. minSync, rerank).
// --ws2 is optional: a second, independent copy of the workspace for parallel evaluation.
// Each question runs in a fresh process/session with separate retrieval memory.
import {
  appendFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync,
  writeFileSync, openSync, closeSync, cpSync
} from 'node:fs';
import { createHash, randomUUID } from 'node:crypto';
import { fork } from 'node:child_process';
import { dirname, join, resolve, basename, isAbsolute, relative } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { traceLLM } from './lstrace.mjs';

const EXP = '/home/orca/work/qwen-exp';
const SOURCE = '/home/orca/data/bootcamp-dummynator-scale';
// Explicit opt-in prevents changing URL-bearing cache identities in old runs.
const BASE = process.env.AGENT_QWEN_BASE_URL ?? 'http://127.0.0.1:18765/exp:v2-agent/compatible-mode/v1';
const RERANK_BASE = BASE.replace('/compatible-mode/v1', '/compatible-api/v1');
// Transport can use the usage proxy while preserving pre-proxy cache identity.
const CACHE_BASE = process.env.AGENT_CACHE_BASE_URL ?? BASE;
const CACHE_RERANK_BASE = CACHE_BASE.replace('/compatible-mode/v1', '/compatible-api/v1');
const MODEL = 'qwen3.7-plus';
const VERSION = process.env.AGENT_PROMPT_VERSION ?? 'AGENT-2.16.4-V2-whole-chunk-v1';
const V2 = join(EXP,'results','V2');
// 0 means the coordinator's shared dollar guard is authoritative.
const CAP = Number(process.env.AGENT_TOKEN_CAP ?? 3000000) || Infinity;
const INITIAL = Number(process.env.AGENT_CONCURRENCY ?? 2);
const MAX_CONCURRENCY = Number(process.env.AGENT_MAX_CONCURRENCY ?? INITIAL);
const RETRIES = Number(process.env.AGENT_RETRIES ?? 0);
const COST_GUARD = process.env.AGENT_BUDGET_STOP_FILE ?? join(V2, 'AGENT-STOP');
const budgetStopped = () => existsSync(COST_GUARD) || existsSync(join(EXP,'agent-budget-stop.json'));
const STOP_AT = Number(process.env.AGENT_STOP_AT_EPOCH_MS ?? Infinity);
const stopNewQuestion = () => budgetStopped() || Date.now() >= STOP_AT;
// Drain new waves three minutes before recording; protect the service with
// a cross-process semaphore, not merely a per-arm concurrency cap.
const DEMO_START = Number(process.env.AGENT_DEMO_LIMIT_START_MS ?? Date.parse('2026-12-10T16:32:00+09:00'));
const DEMO_END = Number(process.env.AGENT_DEMO_LIMIT_END_MS ?? Date.parse('2026-12-10T17:10:00+09:00'));
const DEMO_TOTAL = Number(process.env.AGENT_DEMO_TOTAL ?? 200);
const leaseControl=join(V2,'_ready','lease-control.json');
function leaseSettings(){
  try {const x=JSON.parse(readFileSync(leaseControl,'utf8'));return {total:x.total,reserved:x.recording_reserved??2,workerMax:Math.min(60,x.worker_max??60)};}
  catch {return {total:DEMO_TOTAL,reserved:2,workerMax:60};}
}
const demoWindow = () => existsSync(leaseControl) || (Date.now() >= DEMO_START && Date.now() < DEMO_END);
const demoDir = join(EXP,'agent-demo-slots');
const demoLog = join(V2,'agent-demo-slot-events.jsonl');
const workerDir=join(V2,'agent-worker-slots');
const activeCells=join(V2,'_ready','agent-active-cells.json');
function cellLimit(){
  let n=1;try{n=Math.max(1,JSON.parse(readFileSync(activeCells,'utf8')).length);}catch{}
  return Math.max(1,Math.min(Number(process.env.AGENT_CELL_LANE_CAP??60),Math.floor(leaseSettings().workerMax/n)));
}
async function workerSlot(){
  mkdirSync(workerDir,{recursive:true,mode:0o700});
  while(!stopNewQuestion()){
    for(let i=0;i<leaseSettings().workerMax;i++){
      const p=join(workerDir,String(i));
      try{const fd=openSync(p,'wx',0o600);writeFileSync(fd,JSON.stringify({pid:process.pid,at:new Date().toISOString()}));closeSync(fd);return p;}catch(e){if(e.code!=='EEXIST')throw e;}
    }
    await wait(150);
  }
  return null;
}
async function acquireDemoSlot() {
  if (!demoWindow()) return null;
  mkdirSync(demoDir,{recursive:true,mode:0o700});
  while (demoWindow() && !stopNewQuestion()) {
    const {total,reserved}=leaseSettings();
    for(let i=reserved;i<total;i++){
      const path=join(demoDir,String(i));
      try {
        const fd=openSync(path,'wx',0o600);
        try { writeFileSync(fd,JSON.stringify({pid:process.pid,at:new Date().toISOString()})); }
        finally { closeSync(fd); }
        appendFileSync(demoLog,JSON.stringify({event:'acquire',slot:i,pid:process.pid,at:new Date().toISOString()})+'\n');
        return path;
      } catch(e) {
        if(e.code!=='EEXIST')throw e;
        // A stale lease only reduces available slots; never unlink another
        // process's lease during a concurrent acquire.
      }
    }
    await new Promise(r=>setTimeout(r,200+Math.random()*100));
  }
  return null;
}
function releaseDemoSlot(path) {
  if (!path)return;
  appendFileSync(demoLog,JSON.stringify({event:'release',slot:Number(basename(path)),pid:process.pid,at:new Date().toISOString()})+'\n');
  rmSync(path,{force:true});
}
function quotaGuard(status, errorBody, arm) {
  const exhausted = [401,402,403].includes(status) ||
    /arrearage|insufficient[ _.-]?(?:balance|quota|credit)|payment[ _.-]?required|billing[ _.-]?(?:error|disabled|limit)|credit.{0,30}exhaust|free[ _.-]?tier.{0,30}(?:only|exhaust)|quota.{0,30}(?:exhaust|insufficient)|allocationquota/i.test(errorBody);
  if (!exhausted) return false;
  try { writeFileSync(COST_GUARD, JSON.stringify({reason:'Qwen auth/payment/allocation failure',http:status,arm,at:new Date().toISOString()}), {flag:'wx',mode:0o600}); }
  catch(e) { if(e.code!=='EEXIST') throw e; }
  return true;
}
const QUESTION_TIMEOUT = 120_000;
const key = process.env.QWEN_API_KEY;
const args = Object.fromEntries(Array.from({ length: (process.argv.length - 2) / 2 }, (_, i) => process.argv.slice(2 + 2 * i, 4 + 2 * i)));
function clean(s) {
  let t = String(s ?? '');
  for (const k of [key, process.env.LANGSMITH_API_KEY]) if (k) t = t.split(k).join('[SECRET]');
  return t;
}
const safeJson = (v) => clean(JSON.stringify(v));
const readJSON = (p) => JSON.parse(readFileSync(p, 'utf8'));
const readRows = (p) => existsSync(p) ? readFileSync(p, 'utf8').split('\n').filter(Boolean).map(JSON.parse) : [];
const writeJSON = (p, v) => {
  const tmp = p + '.tmp-' + process.pid + '-' + randomUUID();
  writeFileSync(tmp, safeJson(v) + '\n', { mode: 0o600 });
  renameSync(tmp, p);
};
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const zero = () => ({ calls: 0, cached_hits: 0, prompt_tokens: 0, completion_tokens: 0, total_tokens: 0, missing_usage: 0, cached_tokens: 0 });
function addUsage(summary, call) {
  const s = summary[call.model] ??= zero();
  if (call.cache_hit) {
    s.cached_hits++;
    s.cached_tokens += call.usage?.total_tokens ?? 0;
  } else if (call.api_called) {
    s.calls++;
    if (!call.usage) {
      s.missing_usage++;
    } else {
      for (const k of ['prompt_tokens', 'completion_tokens', 'total_tokens']) s[k] += call.usage[k] ?? 0;
    }
  }
}
function usageFrom(text, stream) {
  let usage;
  if (stream) {
    for (const line of text.split(/\r?\n/)) {
      if (!line.startsWith('data:') || line.slice(5).trim() === '[DONE]') continue;
      try {
        const parsed = JSON.parse(line.slice(5));
        if (parsed.usage && Number.isFinite(parsed.usage.total_tokens)) usage = parsed.usage;
      } catch {}
    }
  } else {
    try { usage = JSON.parse(text)?.usage; } catch {}
  }
  if (!usage || !Number.isFinite(usage.total_tokens)) return null;
  return Object.fromEntries(['prompt_tokens', 'completion_tokens', 'total_tokens'].filter(k => Number.isFinite(usage[k])).map(k => [k, usage[k]]));
}
function merge(a, b) {
  const out = { ...a };
  for (const [k, v] of Object.entries(b)) {
    out[k] = v && typeof v === 'object' && !Array.isArray(v) && a[k] && typeof a[k] === 'object' && !Array.isArray(a[k]) ? merge(a[k], v) : v;
  }
  return out;
}
// The lock is held only during atomic JSON reads/updates, not during a network call.
async function withLock(path, action) {
  const until = Date.now() + 15_000;
  while (true) {
    let fd;
    try { fd = openSync(path, 'wx', 0o600); }
    catch (e) {
      if (e.code !== 'EEXIST' || Date.now() > until) throw new Error('experiment lock unavailable');
      await wait(20 + Math.random() * 50);
      continue;
    }
    try { return action(); }
    finally { closeSync(fd); rmSync(path); }
  }
}

async function main() {
  if (!key) throw new Error('QWEN_API_KEY missing');
  for (const k of ['--config', '--ws', '--sample', '--out']) if (!args[k]) throw new Error('Missing ' + k);
  const conf = readJSON(args['--config']);
  const arm = conf.arm ?? basename(args['--config'], '.json');
  if (!/^[A-Za-z0-9_-]+$/.test(arm)) throw new Error('Invalid arm');
  const questions = readRows(args['--golden'] ?? join(SOURCE, 'golden-dev.jsonl'));
  const wanted = args['--sample'] === 'all' ? questions.map(q => q.id) : readFileSync(args['--sample'], 'utf8').trim().split(/\s+/);
  const questionById = new Map(questions.map(q => [q.id, q]));
  const questionField = args['--question-field'] ?? 'question';
  if (wanted.some(id => typeof questionById.get(id)?.[questionField] !== 'string')) throw new Error('Missing question field');
  if (new Set(wanted).size !== wanted.length || wanted.some(id => !questionById.has(id))) throw new Error('Invalid question sample');
  const out = resolve(args['--out']);
  const resultDir = dirname(out);
  const cacheDir = join(V2, 'cache', arm);
  const callLog = join(resultDir, 'agent-calls.jsonl');
  const budgetPath = join(resultDir, 'agent-budget.json');
  mkdirSync(resultDir, { recursive: true, mode: 0o700 });
  mkdirSync(cacheDir, { recursive: true, mode: 0o700 });
  const gold = q => [...new Set((q.evidence ?? []).map(e => e.file))];
  const errorRow = (q, err, ms) => ({ id: q.id, type: q.type, gold: gold(q), docs: [], hit: 0, need: gold(q).length, ms, err, answer: '', usage: {}, diag: [] });

  if (args['--child']) {
    const q = questionById.get(args['--child']);
    const ws = resolve(args['--ws']);
    const calls = [], pending = [], traces = [];
    const originalFetch = globalThis.fetch.bind(globalThis);
    const qwenUsage = {};
    const reserve = async (id, amount) => withLock(budgetPath + '.lock', () => {
      const b = existsSync(budgetPath) ? readJSON(budgetPath) : { spent: 0, unknown_reserved: 0, inflight: {} };
      const inFlight = Object.values(b.inflight).reduce((a, n) => a + n, 0);
      // Conservative upper bound: request UTF-8 bytes plus output limit and protocol overhead.
      if (b.spent + b.unknown_reserved + inFlight + amount > CAP) return false;
      b.inflight[id] = amount;
      writeJSON(budgetPath, b);
      return true;
    });
    const settle = async (id, usage) => withLock(budgetPath + '.lock', () => {
      const b = readJSON(budgetPath);
      if (usage) b.spent += usage.total_tokens;
      else b.unknown_reserved += b.inflight[id] ?? 0;
      delete b.inflight[id];
      writeJSON(budgetPath, b);
    });
    function traceCall(call, start, end) {
      // LangSmith counts provider calls, not local cache replays.
      if (!call.api_called || !process.env.V2_ENABLE_TRACES) return;
      // Do not send document, question, prompt, tool arguments or generated text
      // to LangSmith. Mask the entire text, not just known PII patterns.
      traces.push(traceLLM({
        arm, name: 'Agent Qwen call', model: call.model,
        inputs: { question_id: q.id, text: '[본문 전체 마스킹]' },
        outputs: { text: '[본문 전체 마스킹]', http: call.http, cache_hit: !!call.cache_hit },
        usage: call.usage, start, end,
        error: call.error ? 'QWEN_CALL_FAILED' : (call.http >= 400 ? 'HTTP ' + call.http : null),
        tags: conf.traceTags ?? [],
        metadata: { question_id: q.id, sample_n: wanted.length, cache_hit: !!call.cache_hit, call_id: call.call_id }
      }).then(id => { call.trace_ok = !!id; call.trace_run_id = id; }).catch(() => { call.trace_ok = false; }));
    }
    function finishCall(call, start) {
      call.ms = Date.now() - start.getTime();
      addUsage(qwenUsage, call);
      traceCall(call, start, new Date());
    }
    globalThis.fetch = async (input, init) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      if (![BASE, RERANK_BASE].some(prefix => url.startsWith(prefix + '/'))) return originalFetch(input, init);
      const raw = typeof init?.body === 'string' ? init.body : input instanceof Request ? await input.clone().text() : '';
      const body = JSON.parse(raw);
      if (typeof body.model !== 'string' || !/^(?:qwen|text-embedding-v4)/.test(body.model)) throw new Error('Non-Qwen model rejected');
      if (url.endsWith('/chat/completions')) {
        body.enable_thinking = false;
        body.temperature = 0;
        if (body.stream) body.stream_options = { ...body.stream_options, include_usage: true };
      }
      const isRerankAdapter = url.endsWith('/rerank') && body.model === 'qwen3-rerank';
      const payload = JSON.stringify(body);
      const cacheUrl = url.startsWith(BASE + '/') ? CACHE_BASE + url.slice(BASE.length) :
        CACHE_RERANK_BASE + url.slice(RERANK_BASE.length);
      const hash = createHash('sha256').update(q.id + '\n' + body.model + '\n' + VERSION + '\n' + cacheUrl + '\n' + payload).digest('hex');
      const cachedPath = join(cacheDir, hash + '.json');
      const call = { question_id: q.id, call_id: randomUUID(), model: body.model, cache_key: hash, api_called: false, cache_hit: false, usage: null };
      const start = new Date();
      calls.push(call);
      // Hold a per-request lock until the response is cached. Identical calls in
      // the two independent workspaces cannot both reach Qwen.
      const lock = cachedPath + '.lock';
      let fd;
      const deadline = Date.now() + QUESTION_TIMEOUT;
      try {
        while (!existsSync(cachedPath)) {
          try { fd = openSync(lock, 'wx', 0o600); break; }
          catch (e) {
            if (e.code !== 'EEXIST' || Date.now() > deadline) throw new Error('Qwen cache lock unavailable');
            await wait(80);
          }
        }
        if (existsSync(cachedPath)) {
          const c = readJSON(cachedPath);
          call.cache_hit = true; call.http = c.status; call.usage = c.usage;
          finishCall(call, start);
          return new Response(c.body, { status: c.status, headers: c.headers });
        }
        if (budgetStopped()) throw new Error('QWEN_QUOTA_STOP');
        const estimate = Buffer.byteLength(payload) + Math.max(Number(body.max_tokens ?? body.max_completion_tokens ?? 8192) || 8192, 8192) + 2048;
        if (!await reserve(call.call_id, estimate)) throw new Error('TOKEN_BUDGET_LIMIT');
        call.api_called = true;
        let res;
        try {
          const requestOptions = { ...init, body: payload };
          if (isRerankAdapter) {
            const r = await originalFetch(RERANK_BASE+'/reranks', {...requestOptions,body:JSON.stringify({model:body.model,query:body.query,documents:body.documents})});
            if (!r.ok) res = r;
            else {
              const data = await r.json();
              const results = data.results.map(x=>({index:x.index,relevance_score:x.relevance_score})).sort((a,b)=>b.relevance_score-a.relevance_score).slice(0,body.top_n??data.results.length);
              res = new Response(JSON.stringify({model:body.model,results,usage:data.usage}),{status:200,headers:{'content-type':'application/json'}});
            }
          } else {
            res = input instanceof Request && init?.body == null
              ? await originalFetch(new Request(input, requestOptions))
              : await originalFetch(input, requestOptions);
          }
        } catch (e) {
          await settle(call.call_id, null);
          throw e;
        }
        call.http = res.status;
        // Preserve the original streaming response; read a clone to collect
        // its complete SSE usage and store the replayable response body.
        const cachePromise = (async () => {
          try {
            const rawText = await res.clone().text();
            if (!res.ok && quotaGuard(res.status, rawText, arm)) call.error = 'QWEN_QUOTA_STOP';
            const text = clean(rawText);
            const stream = /text\/event-stream/i.test(res.headers.get('content-type') ?? '') || text.trimStart().startsWith('data:');
            call.usage = usageFrom(text, stream);
            const complete = !stream || /(?:^|\n)data:\s*\[DONE\]\s*(?:\r?\n|$)/m.test(text);
            if (complete && res.ok) {
              writeJSON(cachedPath, { status: res.status, headers: { 'content-type': res.headers.get('content-type') ?? 'application/json' }, body: text, usage: call.usage });
              call.cached_written = true;
            } else {
              call.error ||= res.ok ? 'INCOMPLETE_SSE_NOT_REPLAYABLE' : 'HTTP ' + res.status;
            }
            await settle(call.call_id, call.usage);
          } catch (e) {
            call.error = 'RESPONSE_CAPTURE_FAILED:' + clean(e?.name);
            await settle(call.call_id, call.usage);
          } finally {
            if (fd !== undefined) { closeSync(fd); fd = undefined; rmSync(lock, { force: true }); }
            finishCall(call, start);
          }
        })();
        pending.push(cachePromise);
        // Closure owns the lock until cachePromise completes.
        return res;
      } catch (e) {
        call.error = clean(e?.message).slice(0, 200);
        finishCall(call, start);
        if (fd !== undefined) { closeSync(fd); fd = undefined; rmSync(lock, { force: true }); }
        throw e;
      } finally {
        if (fd !== undefined && call.cache_hit) { closeSync(fd); fd = undefined; rmSync(lock, { force: true }); }
      }
    };

    const { AutoRAGAgent } = await import(pathToFileURL(resolve(process.env.LIBRARIAN_MODULE)).href);
    const memoryDir = join(ws, 'experiment-sessions', q.id + '-' + randomUUID());
    mkdirSync(memoryDir, { recursive: true, mode: 0o700 });
    const model = {
      id: MODEL, name: MODEL, api: 'openai-completions', provider: 'qwen-hackathon',
      baseUrl: BASE, reasoning: false, input: ['text'],
      cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
      contextWindow: 114688, maxTokens: 8192,
      compat: { supportsDeveloperRole: false, supportsStore: false, supportsReasoningEffort: false,
        maxTokensField: 'max_tokens', thinkingFormat: 'qwen', supportsUsageInStreaming: true },
      samplingParams: { enable_thinking: false, temperature: 0 }
    };
    const defaults = {
      model, apiKey: key, providerApiKeys: { [model.provider]: key },
      jev: { backend: 'sllm', sllm: { model, apiKey: key } },
      queryDecomposition: { model, apiKey: key },
      searchPaths: [join(SOURCE, 'documents')], workspacePath: ws,
      memoryPath: join(memoryDir, 'memory.json'), piAgentDir: join(memoryDir, 'pi-agent'), persistPiSessions: false,
      languages: ['ko', 'en'],
      minSync: { binaryPath: resolve(process.env.MINSYNC_BINARY), autoInstall: false, maxChunkSize: 4096,
        embedder: { id: 'none' }, sparse: { id: 'native:nlpai-lab/KURE-Sparse-nano' }, bm25: { enabled: true, language: 'multilingual' } },
      memoryEmbedder: false, jikji: false, everything: false, fsearch: false, webSearch: false, dupey: false, filee: false,
      rerank: false, rankingLog: false, excludeExactDuplicates: false, visualParse: false,
      permissionMode: 'readonly', routeMode: 'local', thinking: { fast: 'off', final: 'off' }, parallelFastPhase: false,
      limits: { mergedEvidenceCeiling: 15, minSyncTopK: 8, prefetch: { minSyncTopK: 8, sectionLimit: 8 } },
      toolCallBurstGuard: { maxCalls: 12, windowMs: 60000 }
    };
    const { arm: ignoredArm, topK: k = 5, agentOptions, traceTags, stripMirrorMd, ...overrides } = conf;
    const options = merge(defaults, agentOptions ?? overrides);
    mkdirSync(options.piAgentDir, { recursive: true, mode: 0o700 });
    const agent = new AutoRAGAgent(options);
    const docRoot = resolve(options.searchPaths[0]);
    const stageFile = join(ws, '.autorag/.minsync-autorag-staging.json');
    const reverse = new Map();
    if (existsSync(stageFile)) {
      for (const [p, v] of Object.entries(readJSON(stageFile).entries ?? {})) {
        if (v.outputPath) { reverse.set(v.outputPath, p.replace(/^\//, '')); reverse.set(basename(v.outputPath), p.replace(/^\//, '')); }
      }
    }
    function toDoc(src) {
      const s = String(src ?? '').replaceAll('\\', '/');
      const mapped = reverse.get(s) ?? reverse.get(basename(s));
      if (mapped) return stripMirrorMd ? mapped.replace(/\.md$/, '') : mapped;
      if (isAbsolute(s) && s.startsWith(docRoot + '/')) {
        const path = 'documents/' + relative(docRoot, s);
        return stripMirrorMd ? path.replace(/\.md$/, '') : path;
      }
      const idx = s.indexOf('/documents/');
      const path = idx >= 0 ? s.slice(idx + 1) : s;
      return stripMirrorMd ? path.replace(/\.md(?:\.md)?$/, '') : path.replace(/\.md$/, '');
    }
    const started = Date.now();
    let row, timer;
    try {
      const response = await Promise.race([
        agent.searchDocuments(q[questionField], { routeOverride: 'local', scope: docRoot, topK: k, signal: AbortSignal.timeout(QUESTION_TIMEOUT) }),
        new Promise((_, reject) => { timer = setTimeout(() => { agent.abort(); reject(new Error('QUESTION_TIMEOUT')); }, QUESTION_TIMEOUT); })
      ]);
      const rawResults = (response.results ?? []).slice(0, k);
      const results = rawResults.map(r => ({
        source: toDoc(r.source), rawSource: clean(r.source), title: clean(r.title),
        evidence: (r.evidence ?? []).map(e => ({ ...e, excerpt: clean(e.excerpt) }))
      }));
      const docs = results.map(r => r.source);
      const g = gold(q);
      const diag = (response.diagnostics ?? []).map(d => ({ code: d.code, severity: d.severity, source: d.source ? clean(d.source) : undefined, message: d.message ? clean(d.message) : undefined, reason: d.reason ? clean(d.reason) : undefined }));
      const bad = diag.filter(d => d.severity === 'error' || ['model-request-failed', 'no-final-answer', 'tool-call-burst', 'retrieval-method-failed'].includes(d.code));
      row = { id: q.id, type: q.type, gold: g, docs, hit: g.filter(d => docs.includes(d)).length, need: g.length,
        ms: Date.now() - started, err: bad.length ? bad.map(d => d.code).join(',') : null,
        answer: clean(response.answer), usage: qwenUsage, diag, results, sessionId: response.sessionId };
    } catch (e) {
      row = errorRow(q, clean(e?.message).slice(0, 300), Date.now() - started);
      row.usage = qwenUsage;
    } finally { clearTimeout(timer); }
    // Wait for usage/caching and trace uploads, without charging them as Agent latency.
    await Promise.allSettled(pending);
    await Promise.allSettled(traces);
    for (const c of calls) appendFileSync(callLog, safeJson(c) + '\n', { mode: 0o600 });
    row.trace = { attempted: calls.filter(c => c.api_called).length, succeeded: calls.filter(c => c.trace_ok).length };
    row.usage = qwenUsage;
    row.rate_limited = calls.some(c => c.http === 429);
    if (row.rate_limited && !row.err) row.err = 'HTTP_429';
    if (calls.some(c => c.error === 'TOKEN_BUDGET_LIMIT')) row.err = 'TOKEN_BUDGET_LIMIT';
    if (process.send) {
      await new Promise((done, fail) => process.send(row, err => err ? fail(err) : done()));
    }
    process.exit(0);
  } else {
    const sourceRoot = resolve(args['--ws']);
    const roots = [];
    if (new Set(roots).size !== roots.length) throw new Error('Parallel workers must use distinct workspaces');
    const prior = readRows(out);
    if (prior.some(r => !wanted.includes(r.id)) || new Set(prior.map(r => r.id)).size !== prior.length) throw new Error('Output sample mismatch');
    const have = new Set(prior.map(r => r.id));
    let queue = wanted.filter(id => !have.has(id));
    let retryQueue=[], round=0;
    let stop = false;
    let finished = prior.length;
    async function runQuestion(id, ws) {
      const own=await workerSlot();
      if(!own)return null;
      const slot=await acquireDemoSlot();
      if(stopNewQuestion()){releaseDemoSlot(slot);rmSync(own,{force:true});return null;}
      try { return await new Promise(done => {
        const start = Date.now();
        const childArgs = [...process.argv.slice(2), '--ws', ws, '--child', id];
        const worker = fork(fileURLToPath(import.meta.url), childArgs, { stdio: ['ignore', 'ignore', 'ignore', 'ipc'] });
        let row;
        worker.on('message', msg => { row = msg; });
        const timer = setTimeout(() => worker.kill('SIGKILL'), QUESTION_TIMEOUT + 35_000);
        worker.on('exit', (code, signal) => {
          clearTimeout(timer);
          done(row ?? errorRow(questionById.get(id), 'CHILD_EXIT:' + (signal ?? code), Date.now() - start));
        });
        worker.on('error', () => {
          clearTimeout(timer);
          done(errorRow(questionById.get(id), 'CHILD_SPAWN_FAILED', Date.now() - start));
        });
      }); } finally { releaseDemoSlot(slot); rmSync(own,{force:true}); }
    }
    // Use independent index copies; never share a mutable Agent workspace
    // between simultaneous questions. Each copied index preserves its config.
    const cloneBase = process.env.AGENT_REUSE_CLONE_BASE || join(resultDir, 'parallel-workspaces-' + process.pid);
    function ensureRoot(i) {
      if (!roots[i]) {
        const target = join(cloneBase, String(i));
        mkdirSync(target, { recursive: true, mode: 0o700 });
        if(!existsSync(join(target,'.autorag'))) cpSync(join(sourceRoot, '.autorag'), join(target, '.autorag'), { recursive: true });
        const staging = join(target,'.autorag/.minsync-autorag-staging.json');
        if(existsSync(staging)) writeFileSync(staging,readFileSync(staging,'utf8').replaceAll(sourceRoot,target));
        // Embeddings must be attributed to the V2 Agent caller, not the preparation caller.
        const cfg = join(target,'.autorag/minsync/.minsync/config.toml');
        if(conf.minSync?.embedder?.baseUrl && existsSync(cfg)) {
          const url=conf.minSync.embedder.baseUrl;
          writeFileSync(cfg,readFileSync(cfg,'utf8').replace(/^base_url\s*=.*$/m,'base_url = '+JSON.stringify(url)));
        }
        roots[i] = target;
      }
      return roots[i];
    }
    if (![INITIAL, MAX_CONCURRENCY, RETRIES].every(Number.isSafeInteger) || INITIAL < 1 || MAX_CONCURRENCY < INITIAL || MAX_CONCURRENCY > 100 || RETRIES < 0 || RETRIES > 1)
      throw new Error('Invalid concurrency/retry environment');
    const concurrencyLog = join(resultDir, basename(out) + '.concurrency.jsonl');
    let concurrency=MAX_CONCURRENCY, active=0, throttleTimes=[];
    let cooledUntil=0, streak=0;
    while(!stop && (queue.length || retryQueue.length)){
      if(!queue.length){
        round++;if(round>3)break;
        queue=retryQueue;retryQueue=[];
        await wait(Math.min(30000,1000*2**round));
      }
      // Work-conserving sliding pool; no wave barrier.
      async function lane(i){
        while(!stop && queue.length){
          if(stopNewQuestion()){stop=true;break;}
          const limit=Math.min(concurrency,cellLimit());
          if(active>=limit || Date.now()<cooledUntil){await wait(120);continue;}
          const id=queue.shift();if(!id)break;
          active++;
          appendFileSync(concurrencyLog,safeJson({time:new Date().toISOString(),event:'start',active,limit,round,id})+'\n');
          let row;
          try{row=await runQuestion(id,ensureRoot(i));}
          finally{active--;}
          if(!row){queue.unshift(id);stop=true;break;}
          row.attempts=round+1;
          if(row.rate_limited){
            const t=Date.now();throttleTimes=throttleTimes.filter(x=>t-x<60000);throttleTimes.push(t);
            if(throttleTimes.length>10){concurrency=Math.max(1,Math.floor(concurrency/2));cooledUntil=t+Math.min(30000,1000*2**round);throttleTimes=[];streak=0;}
          } else if(!row.err && ++streak>=20){concurrency=Math.min(MAX_CONCURRENCY,concurrency*2);streak=0;}
          if(row.err){
            appendFileSync(join(resultDir,basename(out)+'.attempts.jsonl'),safeJson({...row,attempt:round+1})+'\n',{mode:0o600});
            if(row.err==='TOKEN_BUDGET_LIMIT'){stop=true;break;}
            if(round<3){retryQueue.push(id);continue;}
          }
          appendFileSync(out,safeJson(row)+'\n',{mode:0o600});
          finished++;
          console.log(arm+' n='+wanted.length+' '+finished+'/'+wanted.length+' '+id+' ms='+row.ms+' error='+Boolean(row.err));
        }
      }
      await Promise.all(Array.from({length:Math.min(MAX_CONCURRENCY,queue.length)},(_,i)=>lane(i)));
    }
    const rows = readRows(out);
    const byId = new Map(rows.map(r => [r.id, r]));
    const tmp = out + '.sorted-' + process.pid;
    writeFileSync(tmp, wanted.filter(id => byId.has(id)).map(id => safeJson(byId.get(id))).join('\n') + '\n', { mode: 0o600 });
    renameSync(tmp, out);
    const usage = {};
    for (const c of readRows(callLog)) addUsage(usage, c);
    writeJSON(join(resultDir, 'agent-usage.json'), usage);
    if (stop || rows.length !== wanted.length) process.exitCode = 1;
    rmSync(cloneBase,{recursive:true,force:true});
  }
}
main().catch(e => {
  console.error(clean(e?.name) + ': ' + clean(e?.message).slice(0, 300));
  process.exit(1);
});
