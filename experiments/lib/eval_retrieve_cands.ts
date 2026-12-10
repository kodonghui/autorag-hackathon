// Arm A candidate export: based on qwen-prep/scripts/eval_retrieve.ts.
// Usage: node eval_retrieve_cands.ts <indexRoot> <golden.jsonl> <outCandsJsonl> <outDocsJsonl>
// Keep all returned chunks in rank order; deduplicate documents only for the recall@50 summary.
import { pathToFileURL } from "node:url";
import { resolve, join } from "node:path";
import { readFileSync, writeFileSync, renameSync, readdirSync, statSync } from "node:fs";
const [root, golden, candsOut, docsOut] = process.argv.slice(2);
if (!root || !golden || !candsOut || !docsOut || resolve(candsOut) === resolve(docsOut)) {
  throw new Error("Usage: node eval_retrieve_cands.ts <indexRoot> <golden.jsonl> <outCandsJsonl> <outDocsJsonl>");
}
const topK = 50;
const { createAutoRAGLite } = await import(pathToFileURL(resolve(process.env.AUTORAG_LITE_MODULE ?? "")).href);
const lite = createAutoRAGLite({ env: { ...process.env, AUTORAG_CONFIG: join(resolve(root), "config.json") } });
// staging map: "/documents/<rel>" -> {outputPath}; build reverse map outputPath -> "documents/<rel>"
function findStaging(d: string): string | null {
  for (const e of readdirSync(d)) { const p = join(d, e); const s = statSync(p);
    if (s.isFile() && e === ".minsync-autorag-staging.json") return p;
    if (s.isDirectory()) { const r = findStaging(p); if (r) return r; } }
  return null;
}
const rev = new Map<string, string>();
const sp = findStaging(join(resolve(root), "ws"));
if (sp) { const j = JSON.parse(readFileSync(sp, "utf8")); const ent = j.entries ?? j;
  for (const [key, v] of Object.entries<any>(ent)) { const o = typeof v === "string" ? v : v?.outputPath; if (o) rev.set(resolve(o), key.replace(/^\//, "")); } }
const toDoc = (src: string) => { const r = rev.get(resolve(src)); if (r) return r; const i = src.indexOf("/documents/"); return (i >= 0 ? src.slice(i + 1) : src).replace(/\.md$/, ""); };
const lines = readFileSync(golden, "utf8").split("\n").filter(Boolean).map(l => JSON.parse(l));
const rows: string[] = [];
const candRows: string[] = [];
let loggedKeys = false;
for (const q of lines) {
  const t0 = Date.now(); let res: any = null, err: any = null;
  try { res = await lite.retrieve(q.question, { topK }); } catch (e) { err = String(e); }
  const ms = Date.now() - t0;
  if (err || (res?.unsearched ?? []).length || !Array.isArray(res?.results)) {
    throw new Error(`Incomplete retrieval for ${q.id}: ${err ?? JSON.stringify(res?.unsearched)}`);
  }
  if (!loggedKeys && res.results.length) {
    console.log(Object.keys(res.results[0]));
    loggedKeys = true;
  }
  if (res.results.length > topK) {
    throw new Error(`Unexpected candidate count for ${q.id}: ${res.results.length}`);
  }
  const cands = res.results.map((r: any, i: number) => {
    if (typeof r.source !== "string" || !r.source ||
        typeof r.content !== "string" || !r.content.trim() ||
        typeof r.score !== "number" || !Number.isFinite(r.score)) {
      throw new Error(`Invalid result fields for ${q.id} at rank ${i + 1}`);
    }
    return { doc: toDoc(r.source), chunk_text: r.content, score: r.score, rank: i + 1 };
  });
  const docs = [...new Set<string>(cands.map((c: any) => c.doc))];
  const gold = [...new Set((q.evidence ?? []).map((e: any) => e.file))];
  const hit = gold.filter(g => docs.includes(g));
  candRows.push(JSON.stringify({ id: q.id, type: q.type, gold, cands }));
  rows.push(JSON.stringify({ id: q.id, type: q.type, gold, docs, hit: hit.length, need: gold.length, ms, err,
    diag: (res?.diagnostics ?? []).map((d: any) => d.code), unsearched: (res?.unsearched ?? []).map((u: any) => u.surface) }));
  if (rows.length % 10 === 0 || rows.length === lines.length) {
    console.log(`Candidates: ${rows.length}/${lines.length} questions`);
  }
}
// Publish the shared candidate file only once every question has been retrieved.
const docsTmp = `${docsOut}.partial-${process.pid}`;
const candsTmp = `${candsOut}.partial-${process.pid}`;
writeFileSync(docsTmp, rows.join("\n") + "\n");
writeFileSync(candsTmp, candRows.join("\n") + "\n");
renameSync(docsTmp, docsOut);
renameSync(candsTmp, candsOut);
process.exit(0);
