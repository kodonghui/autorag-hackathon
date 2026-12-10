// LangSmith tracing for Node experiment runners (agent_eval.mjs). Same rules as lstrace.py:
// project "autorag-hackathon", tag = arm, every string PII-masked before sending, failures never break a run.
// Usage: import { maskObj, traceLLM, wrapFetchForQwen } from './lstrace.mjs';
//        wrapFetchForQwen({ arm: 'R0', base: process.env.QWEN_BASE_URL, question_id }) once per process,
//        then set setTraceContext({ question_id }) before each question.
import { readFileSync, existsSync, appendFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
const PROJECT = process.env.LANGSMITH_PROJECT || 'autorag-hackathon';
const ENDPOINT = (process.env.LANGSMITH_ENDPOINT || 'https://api.smith.langchain.com').replace(/\/$/, '');
const RX = [
  [/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, '[이메일]'],
  [/(?<!\d)\d{6}[ -]?[1-8]\d{6}(?!\d)/g, '[주민번호]'],
  [/(?<!\d)(?:\d{4}[ -]){3}\d{4}(?!\d)/g, '[카드번호]'],
  [/(?<!\d)\d{3}-\d{2}-\d{5}(?!\d)/g, '[사업자번호]'],
  [/(?<!\d)0(?:1[016789]|2|[3-6][1-5]|70|80)[ .-]?\d{3,4}[ .-]?\d{4}(?!\d)/g, '[전화]'],
];
let NAME_RX;
function names() {
  const out = new Set();
  const walk = (o) => {
    if (Array.isArray(o)) return o.forEach(walk);
    if (o && typeof o === 'object') {
      if (typeof o.name === 'string' && ('phone' in o || 'email' in o) && !String(o.id ?? '').startsWith('C')) out.add(o.name);
      Object.values(o).forEach(walk);
    }
  };
  try { walk(JSON.parse(readFileSync('/home/orca/data/bootcamp-dummynator-scale/world.json', 'utf8'))); } catch {}
  return [...out].filter(n => n.length >= 2).sort((a, b) => b.length - a.length);
}
export function mask(s) {
  if (typeof s !== 'string') return s;
  for (const k of ['QWEN_API_KEY', 'LANGSMITH_API_KEY']) { const v = process.env[k]; if (v) s = s.split(v).join('[SECRET]'); }
  for (const [rx, rep] of RX) s = s.replace(rx, rep);
  if (NAME_RX === undefined) { const ns = names(); NAME_RX = ns.length ? new RegExp(ns.map(n => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|'), 'g') : null; }
  return NAME_RX ? s.replace(NAME_RX, '[이름]') : s;
}
export const maskObj = (o) => typeof o === 'string' ? mask(o) : Array.isArray(o) ? o.map(maskObj)
  : (o && typeof o === 'object') ? Object.fromEntries(Object.entries(o).map(([k, v]) => [k, maskObj(v)])) : o;
const stamp = (d) => d.toISOString().replace(/[-:]/g, '').replace(/\.(\d{3})Z$/, '$1000Z').replace('T', 'T');
export async function traceLLM({ arm, name, model, inputs, outputs = {}, usage, start, end, error, metadata = {}, tags = [] }) {
  const stop = '/home/orca/work/qwen-exp/langsmith-stop.json';
  if (existsSync(stop)) {
    // Monthly quota exhausted: retain metadata only, never upload or retry.
    appendFileSync('/home/orca/work/qwen-exp/results/ALL300/langsmith-unregistered.jsonl',
      JSON.stringify({arm,name,model,at:new Date().toISOString(),usage:usage??null,reason:'monthly trace quota',text:'[MASKED]'})+'\n');
    return null;
  }
  const key = process.env.LANGSMITH_API_KEY; if (!key) return null;
  const id = randomUUID(); start ??= new Date(); end ??= new Date();
  const out = { ...outputs };
  if (usage) out.usage_metadata = { input_tokens: usage.prompt_tokens ?? 0, output_tokens: usage.completion_tokens ?? 0, total_tokens: usage.total_tokens ?? 0 };
  const body = { id, trace_id: id, dotted_order: stamp(start) + id, name, run_type: 'llm', session_name: PROJECT, tags: [arm, ...tags],
    start_time: start.toISOString(), end_time: end.toISOString(), inputs: maskObj(inputs), outputs: maskObj(out), error: error ? mask(String(error)) : null,
    extra: { metadata: maskObj({ arm, ls_provider: 'qwen', ls_model_name: model, ...metadata }) } };
  try {
    const r = await (globalThis.__origFetch ?? fetch)(ENDPOINT + '/runs', { method: 'POST', headers: { 'Content-Type': 'application/json', 'x-api-key': key }, body: JSON.stringify(body), signal: AbortSignal.timeout(10000) });
    if (!r.ok) console.error(`[lstrace] trace failed: HTTP ${r.status}`);
    return r.ok ? id : null;
  } catch (e) { console.error(`[lstrace] trace failed: ${e?.name}`); return null; }
}
let ctx = {};
export const setTraceContext = (c) => { ctx = { ...c }; };
// Wraps globalThis.fetch: every call to the Qwen base URL (chat, embeddings, reranks) is traced after it finishes.
// Streams (SSE) are read from a clone, so the caller's stream is untouched.
export function wrapFetchForQwen({ arm, base, rerankBase }) {
  if (globalThis.__origFetch) return;
  const orig = globalThis.__origFetch = globalThis.fetch;
  const prefixes = [base, rerankBase].filter(Boolean).map(b => b.replace(/\/$/, ''));
  globalThis.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    if (!prefixes.some(p => url.startsWith(p))) return orig(input, init);
    const start = new Date(); let req = {}; try { req = JSON.parse(init?.body ?? '{}'); } catch {}
    const res = await orig(input, init);
    const c = res.clone(); const meta = { ...ctx, endpoint: url.slice(url.lastIndexOf('/') + 1) };
    (async () => {
      const text = await c.text(); let outputs = {}, usage;
      if (text.startsWith('data:') || text.includes('\ndata:')) {
        let content = '';
        for (const line of text.split('\n')) { if (!line.startsWith('data:') || line.includes('[DONE]')) continue;
          try { const j = JSON.parse(line.slice(5)); content += j.choices?.[0]?.delta?.content ?? ''; if (j.usage) usage = j.usage; } catch {} }
        outputs = { content };
      } else { try { const j = JSON.parse(text); usage = j.usage; outputs = j.choices ? { content: j.choices[0]?.message?.content, tool_calls: j.choices[0]?.message?.tool_calls } : j.results ? { results: j.results } : { note: 'embedding vectors omitted' }; } catch { outputs = { raw: text.slice(0, 2000) }; } }
      const inputs = req.messages ? { messages: req.messages, tools: (req.tools ?? []).map(t => t.function?.name) } : req.query ? { query: req.query, documents: req.documents } : { input: req.input };
      await traceLLM({ arm, name: `${meta.endpoint}:${req.model}`, model: req.model, inputs, outputs, usage, start, end: new Date(), error: res.ok ? null : `HTTP ${res.status}`, metadata: meta });
    })().catch(() => {});
    return res;
  };
}
