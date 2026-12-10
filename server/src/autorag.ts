import { copyFile, mkdir, readFile, writeFile, access, readdir, rm } from 'node:fs/promises';
import { basename, extname, join, relative, resolve, sep } from 'node:path';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { AutoRAGAgent, type AutoRAGAgentOptions, type SearchDocumentsResponse } from '@autorag/librarian';
import { ModelError } from './errors.ts';
import { redact } from './privacy.ts';
import { sha256 } from './qwen.ts';
import { QWEN_MODEL, type Settings } from './settings.ts';

export type CorpusDocument = { id: string; file: string; text: string; itemKey?: string; locator?: string };
export type SearchHit = { id: string; file: string; snippet: string; locator?: string; itemKey?: string };
export type Scope = { root: string; documents: CorpusDocument[]; files: Record<string, CorpusDocument> };
export type AgentReply = { hits: SearchHit[]; answer: string; ms: number; query: string; sessionId: string; diagnosticCodes: string[]; toolCalls:number; stopReason?:string };
export type AgentAttempt={attempt:number;ms:number;result:'ok'|'timeout'|'error'|'limit';toolCalls:number;stopReason:string;evidenceIds:string[];toolNames:string[]};
const COUNTED_TOOLS=new Set(['read','grep','find','ls','semantic_search_local_docs','search_all_documents','check_memory','jev','calculator','revise_answer']);
const INDEX_VERSION = 'masked-rag-v2';
const SAFE_FILE = /[^\p{L}\p{N}_.()-]+/gu;
const nameOf = (d: CorpusDocument) => `${d.id.replace(SAFE_FILE, '_')}__${d.file.replace(SAFE_FILE, '_').slice(0, 140)}.md`;
const canonicalSource=(value:string)=>value.replace(/\*\*/g,'').replace(/\s+/g,' ').trim();
/** The Agent's evidence may wrap a real source in rendered line/citation
 * markers. Resolve its scoped document first, then retain only literal content
 * of that document; never require a larger rendered wrapper to be contained in
 * the smaller original file. */
export function groundedSnippet(doc:CorpusDocument,excerpt:string):string|null{
 const clean=redact(excerpt);
 const source='# '+doc.file+'\n문서 ID: '+doc.id+'\n\n'+doc.text;
 const needle=canonicalSource(clean),hay=canonicalSource(source);
 if(!needle)return null;
 if(hay.includes(needle))return clean;
 if(needle.includes(canonicalSource(doc.text)))return doc.text;
 const matching=doc.text.split(/\r?\n/).filter(line=>line.trim()&&needle.includes(canonicalSource(line)));
 if(doc.itemKey){
  // Approved documents have an explicit current-value line; generic
  // metadata (case/version/source title) alone is not evidence.
  if(matching.some(line=>line.startsWith('확정 값:')))return matching.join('\n');
 }else if(matching.some(line=>line.trim().length>=12))return matching.join('\n');
 return null;
}
export const SUPPORTED_EXTENSIONS = new Set(['.xlsx', '.docx', '.pdf', '.eml', '.hwpx', '.pptx']);

const exists = async (path: string) => { try { await access(path); return true; } catch { return false; } };

/** Every index and query is confined to a directory containing only redacted material. */
export class Librarian {
  readonly config: Settings;
  readonly builds = new Map<string, Promise<Scope>>();
  constructor(config: Settings) { this.config = config; }

  options(root: string, withModel: boolean, runDir=root,traceId?:string): AutoRAGAgentOptions {
    const cfg = this.config;
    const model: NonNullable<AutoRAGAgentOptions['model']> = {
      id: QWEN_MODEL, name: QWEN_MODEL, api: 'openai-completions', provider: 'qwen-hackathon', baseUrl: cfg.qwenBaseUrl,
      reasoning: false, input: ['text'], contextWindow: 114_688, maxTokens: cfg.agentMaxTokens,
      cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
      compat: { supportsDeveloperRole: false, supportsStore: false, supportsReasoningEffort: false,
        maxTokensField: 'max_tokens', thinkingFormat: 'qwen' },
      samplingParams: { enable_thinking: false },
      ...(traceId?{headers:{'X-Request-Trace-Id':traceId}}:{}),
    };
    return {
      ...(withModel ? { model, apiKey: cfg.qwenKey, jev: { backend: 'sllm', sllm: { model, apiKey: cfg.qwenKey } },
        queryDecomposition: { model, apiKey: cfg.qwenKey } } : {}),
      searchPaths: [join(root, 'corpus')], workspacePath: root, memoryPath: join(runDir, 'memory.json'),
      piAgentDir: join(runDir, 'pi-agent'), persistPiSessions: false, languages: ['ko', 'en'],
      minSync: { binaryPath: cfg.minsync, autoInstall: false, maxChunkSize: 4096,
        embedder: { id: 'none' }, sparse: { id: cfg.retrievalMethod==='bm25_only'?'none':cfg.sparseModel }, bm25: { enabled: true, language: 'multilingual' } },
      memoryEmbedder: false, jikji: false, everything: false, fsearch: false, webSearch: false,
      dupey: false, filee: false, rerank: false, rankingLog: false, excludeExactDuplicates: false,
      visualParse: false, permissionMode: 'readonly', routeMode: 'local', thinking: { fast: 'off', final: 'off' },
      parallelFastPhase: false, limits: { mergedEvidenceCeiling: Math.max(8,cfg.topK), minSyncTopK: cfg.topK,
        prefetch: { minSyncTopK: cfg.topK, sectionLimit: Math.min(6,cfg.topK) } },
      toolCallBurstGuard: false,
    };
  }

  async scope(label: string, original: CorpusDocument[]): Promise<Scope> {
    const documents = original.map(d => ({ ...d, file: redact(d.file), text: redact(d.text) }));
    const digest = sha256(JSON.stringify([INDEX_VERSION,this.config.retrievalMethod,this.config.sparseModel,this.config.reranker, documents]));
    const key = `${label.replace(SAFE_FILE, '_')}-${digest.slice(0, 18)}`;
    const pending = this.builds.get(key);
    if (pending) return pending;
    const root = join(this.config.data, 'indexes', key);
    const files = Object.fromEntries(documents.map(d => [nameOf(d), d]));
    const scope = { root, documents, files };
    const build = (async () => {
      const ready = join(root, '.handoff-ready');
      if (await exists(ready)) return scope;
      if (!documents.length) throw new ModelError('error', '색인할 자료가 없습니다.', false);
      await mkdir(join(root, 'corpus'), { recursive: true, mode: 0o700 });
      for (const [name, doc] of Object.entries(files)) {
        await writeFile(join(root, 'corpus', name), `# ${doc.file}\n문서 ID: ${doc.id}\n\n${doc.text}`, { mode: 0o600 });
      }
      const extensions = join(root, 'pi-agent', 'extensions');
      await mkdir(extensions, { recursive: true, mode: 0o700 });
      await copyFile(fileURLToPath(new URL('./agent-guard.js', import.meta.url)), join(extensions, 'scope-guard.js'));
      const agent = new AutoRAGAgent(this.options(root, false));
      // Index preparation is local and separate from the 60-second model deadline.
      const result = await agent.refresh(false, { methods: ['parsed', 'minsync'], signal: AbortSignal.timeout(this.config.indexTimeoutMs), skipVisual: true });
      if (!result.minsync?.ok) throw new ModelError('error', 'AutoRAG MinSync 색인 실패');
      await writeFile(ready, JSON.stringify({ version: INDEX_VERSION, documents: documents.length, scanned: result.scanned, synced: result.minsync.synced }));
      return scope;
    })();
    this.builds.set(key, build);
    try { return await build; } finally { this.builds.delete(key); }
  }

  async resume(root:string, documents:CorpusDocument[]):Promise<Scope> {
    if(!(await exists(join(root,'.handoff-ready'))))throw new ModelError('error','저장된 색인을 읽을 수 없습니다.');
    return {root,documents, files:Object.fromEntries(documents.map(d=>[nameOf(d),d]))};
  }

  /** Real model-backed AutoRAG Agent, not Lite retrieval or CLI. */
  async search(scope: Scope, question: string,traceId?:string,onAttempt?:(metric:AgentAttempt)=>void): Promise<AgentReply> {
    const start = Date.now();
    const query = redact(question.trim());
    if (!this.config.qwenKey) throw new ModelError('error', 'QWEN_API_KEY가 설정되지 않았습니다.', false);
    const deadline = start + this.config.agentTimeoutMs;
    let toolCalls=0;
    let last: ModelError = new ModelError('error', 'AutoRAG Agent 검색 실패');
    for (let attempt = 0; attempt <= this.config.retries; attempt++) {
      const remaining = deadline - Date.now();
      if (remaining < 200) throw new ModelError('timeout', 'AutoRAG Agent 시간 초과');
      const attemptStart=Date.now(),beforeCalls=toolCalls;
      const toolNames:string[]=[];
      const metric=(result:AgentAttempt['result'],stopReason:string,evidenceIds:string[]=[])=>{
        try{onAttempt?.({attempt,ms:Date.now()-attemptStart,result,toolCalls:toolCalls-beforeCalls,stopReason,evidenceIds,toolNames});}catch{/* observability is nonblocking */}
      };
      const runDir=join(scope.root,'.queries',randomUUID());
      const extensions=join(runDir,'pi-agent','extensions');
      await mkdir(extensions,{recursive:true,mode:0o700});
      const guard=await readFile(fileURLToPath(new URL('./agent-guard.js',import.meta.url)),'utf8');
      await writeFile(join(extensions,'scope-guard.js'),guard.replace('const RUN_DIR = null;', 'const RUN_DIR = '+JSON.stringify(runDir)+';'),{mode:0o600});
      const agent = new AutoRAGAgent(this.options(scope.root, true,runDir,traceId));
      await writeFile(join(runDir,'.tool-budget'),String(Math.max(0,this.config.maxToolCalls-toolCalls)));
      await writeFile(join(runDir,'.tool-count'),'0');
      await writeFile(join(runDir,'.scope-guard-active'),'inactive');
      const callRemaining=Math.max(1,deadline-Date.now());
      const signal = AbortSignal.timeout(callRemaining);
      const abort = () => agent.abort();
      signal.addEventListener('abort', abort, { once: true });
      let timer: ReturnType<typeof setTimeout> | undefined; let counted=false;
      // When the final permitted tool has completed, do not let the model
      // repeatedly request a blocked fourth tool until the network deadline.
      // These are results emitted by the real Agent's own retrieval tool,
      // not an alternate retriever. Only successful, scoped retrievals can
      // support this budget-stop path; transport failures remain failed.
      const available=this.config.maxToolCalls-toolCalls;
      let completed=0,successfulRetrieval=0;
      const budgetHits:SearchHit[]=[];
      let resolveBudget!:(value:{kind:'budget';hits:SearchHit[]})=>void;
      const budgetStop=new Promise<{kind:'budget';hits:SearchHit[]}>(r=>resolveBudget=r);
      const unsub=agent.subscribe(event=>{
        if(event.type!=='tool_execution_end'||!COUNTED_TOOLS.has(event.toolName)||event.durationMs===undefined)return;
        completed++;toolNames.push(event.toolName);
        if(!event.isError&&['search_all_documents','semantic_search_local_docs','grep'].includes(event.toolName)){
          const details=event.result?.details;
          const diagnostics=Array.isArray(details?.diagnostics)?details.diagnostics:[];
          if(!diagnostics.some((d:any)=>d?.severity==='error'||d?.code==='retrieval-method-failed')){
            successfulRetrieval++;
            if(Array.isArray(details?.results))for(const entry of details.results){
              if(typeof entry?.source!=='string'||typeof entry?.excerpt!=='string'||!entry.excerpt.trim())continue;
              const doc=scope.files[basename(entry.source)];
              if(!doc)continue;
              const snippet=groundedSnippet(doc,entry.excerpt);
              if(!snippet)continue;
              if(!budgetHits.some(h=>h.id===doc.id&&h.snippet===snippet))budgetHits.push({id:doc.id,file:doc.file,itemKey:doc.itemKey,locator:doc.locator,snippet});
            }
          }
        }
        if(completed>=available&&successfulRetrieval>0)resolveBudget({kind:'budget',hits:budgetHits.slice(0,18)});
      });
      const work = agent.searchDocuments(query, { routeOverride: 'local', scope: join(scope.root, 'corpus'), topK: this.config.topK, signal });
      try {
        const outcome = await Promise.race([work.then(response=>({kind:'response' as const,response})),budgetStop, new Promise<never>((_, reject) => {
          timer = setTimeout(() => { abort(); reject(new ModelError('timeout', 'AutoRAG Agent 시간 초과')); }, callRemaining);
        })]);
        if(outcome.kind==='budget'){
          toolCalls+=Number(await readFile(join(runDir,'.tool-count'),'utf8'));counted=true;
          if((await readFile(join(runDir,'.scope-guard-active'),'utf8'))!=='active')throw new ModelError('error','AutoRAG 검색 범위 보호 확장 미적용',false);
          abort();
          metric('limit','limit',outcome.hits.map(h=>h.id));
          return {answer:'',hits:outcome.hits,ms:Date.now()-start,query,sessionId:'budget-'+basename(runDir),diagnosticCodes:['tool-budget-limit'],toolCalls,stopReason:'limit'};
        }
        const response=outcome.response;
        const codes = (response.diagnostics ?? []).map(d => d.code);
        toolCalls+=Number(await readFile(join(runDir,'.tool-count'),'utf8')); counted=true;
        if ((await readFile(join(runDir, '.scope-guard-active'),'utf8'))!=='active') throw new ModelError('error', 'AutoRAG 검색 범위 보호 확장 미적용', false);
        if (!response.answer?.trim() || codes.some(c => ['model-request-failed', 'no-final-answer', 'tool-call-burst', 'minsync-sync-failed', 'retrieval-method-failed', 'embedder-unavailable'].includes(c))) {
          throw new ModelError('error', `AutoRAG Agent 응답 실패 (${codes.filter(c => ['model-request-failed', 'no-final-answer', 'tool-call-burst', 'minsync-sync-failed', 'retrieval-method-failed', 'embedder-unavailable'].includes(c)).join(',') || 'empty'})`);
        }
        const hits=this.hits(scope,response),limit=toolCalls>=this.config.maxToolCalls;
        metric(limit?'limit':'ok',limit?'limit':'ok',hits.map(h=>h.id));
        return { answer: redact(response.answer), hits, ms: Date.now() - start,
          query, sessionId: response.sessionId, diagnosticCodes: codes,toolCalls,stopReason:limit?'limit':undefined };
      } catch (error) {
        // Never echo provider headers, raw diagnostics or model payloads.
        if(!counted) toolCalls+=Number(await readFile(join(runDir,'.tool-count'),'utf8').catch(()=>'0'));
        last = signal.aborted ? new ModelError('timeout', 'AutoRAG Agent 시간 초과') : error instanceof ModelError ? error : new ModelError('error', 'AutoRAG Agent 호출 오류');
        last.agentStats={toolCalls,ms:Date.now()-start,stopReason:toolCalls>=this.config.maxToolCalls?'limit':last.reason};
        metric(last.reason,last.agentStats.stopReason);
        if (!last.retryable || signal.aborted || toolCalls>=this.config.maxToolCalls) throw last;
      } finally {
        if (timer) clearTimeout(timer);
        signal.removeEventListener('abort', abort);
        unsub();
        void work.finally(()=>rm(runDir,{recursive:true,force:true})).catch(()=>{});
      }
    }
    throw last;
  }

  hits(scope: Scope, response: SearchDocumentsResponse): SearchHit[] {
    const result: SearchHit[] = [];
    for (const hit of response.results) {
      const candidates = [hit.source, hit.title].filter((v): v is string => typeof v === 'string');
      const doc = candidates.map(s => scope.files[basename(s)]).find(Boolean);
      if (!doc) continue; // Out-of-scope or unverifiable source: never disclose it.
      for (const evidence of hit.evidence) {
        if (!evidence.excerpt?.trim()) continue;
        const snippet=groundedSnippet(doc,evidence.excerpt);
        if(!snippet)continue;
        result.push({ id: doc.id, file: doc.file, itemKey: doc.itemKey,
          locator: doc.locator ?? (evidence.lineNumber !== undefined ? `L${evidence.lineNumber}${evidence.lineEnd ? `–${evidence.lineEnd}` : ''}` : evidence.section),
          snippet: snippet.slice(0, 2400) });
      }
    }
    return result.slice(0, 18);
  }

  /** Reuse the prepared corpus's parsed MinSync mirrors, not any manifest answer values.
   * 1,062 source records are enumerated; unsupported images/HTML and unreadable scans
   * are excluded. The derived index is redacted and persisted in our own data volume. */
  async bootcamp(): Promise<{scope: Scope; total: number; readable: number; unsupported: number; unreadable: number}> {
    const manifest = JSON.parse(await readFile(join(this.config.corpus, 'manifest.json'), 'utf8')) as Record<string, {path: string}>;
    const docs: CorpusDocument[] = [];
    let unsupported = 0, unreadable = 0;
    for (const [id, meta] of Object.entries(manifest)) {
      const file = meta.path;
      if (!SUPPORTED_EXTENSIONS.has(extname(file).toLowerCase())) { unsupported++; continue; }
      if (!file.startsWith('documents/PJ-018/') || file.split('/').includes('..')) { unreadable++; continue; }
      try {
        const text = await readFile(join(this.config.prepared, '.autorag', 'minsync', 'files', `${file}.md`), 'utf8');
        if (text.trim().length < 40) { unreadable++; continue; }
        docs.push({ id, file: basename(file), text: redact(text) });
      } catch { unreadable++; }
    }
    return { scope: await this.scope('case-1-pj018', docs), total: Object.keys(manifest).length, readable: docs.length, unsupported, unreadable };
  }
}
