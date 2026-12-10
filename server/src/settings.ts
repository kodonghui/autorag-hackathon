import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const QWEN_MODEL = 'qwen3.7-plus';
export const QWEN_BASE_URL = 'http://127.0.0.1:18765/service/compatible-mode/v1';
const root = fileURLToPath(new URL('../', import.meta.url));

export function settings(env: NodeJS.ProcessEnv = process.env) {
  return {
    port: Number(env.PORT ?? 8080),
    host: env.HOST ?? '127.0.0.1',
    data: resolve(env.HANDOFF_DATA_DIR ?? `${root}/data`),
    web: resolve(env.WEB_DIR ?? `${root}/../web`),
    corpus: resolve(env.BOOTCAMP_DIR ?? '/home/orca/data/bootcamp-dummynator-scale'),
    prepared: resolve(env.BOOTCAMP_PREP_WORKSPACE ?? '/home/orca/work/qwen-prep/index/bootcamp1062/ws'),
    minsync: env.MINSYNC_BINARY || '/home/orca/work/qwen-prep/tools/bin/minsync',
    liveSmoke: env.ENABLE_LIVE_SMOKE === '1',
    qwenKey: env.QWEN_API_KEY ?? '',
    qwenBaseUrl: (env.QWEN_BASE_URL || QWEN_BASE_URL).replace(/\/$/, ''),
    langsmithKey: env.LANGSMITH_API_KEY ?? '',
    langsmithEnabled: env.LANGSMITH_TRACING === 'true' || env.LANGSMITH_TRACING === '1',
    timeoutMs: Number(env.QWEN_TIMEOUT_MS ?? 30_000),
    agentTimeoutMs: Number(env.RAG_AGENT_TIMEOUT_MS ?? 45_000),
    indexTimeoutMs: Number(env.INDEX_TIMEOUT_MS ?? 120_000),
    maxToolCalls: Math.max(1,Number(env.RAG_MAX_TOOL_CALLS ?? 3)),
    topK: Math.max(1,Math.min(12,Number(env.RAG_TOP_K ?? 6))),
    agentMaxTokens: Math.max(512,Math.min(8192,Number(env.RAG_AGENT_MAX_TOKENS ?? 2048))),
    retrievalMethod: env.RAG_RETRIEVAL_METHOD === 'bm25_only' ? 'bm25_only' : 'sparse_bm25',
    sparseModel: env.RAG_SPARSE_MODEL || 'native:nlpai-lab/KURE-Sparse-nano',
    reranker: env.RAG_RERANKER_ENABLED === 'true',
    retries: Math.min(1,Math.max(0,Number(env.AI_MAX_RETRIES ?? 1))),
    earlyUnknown: env.RAG_EARLY_UNKNOWN !== 'false',
  };
}
export type Settings = ReturnType<typeof settings>;
