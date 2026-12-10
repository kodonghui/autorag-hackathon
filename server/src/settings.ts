import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const QWEN_MODEL = 'qwen3.7-plus';
export const QWEN_BASE_URL = 'https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1';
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
    timeoutMs: 60_000,
  };
}
export type Settings = ReturnType<typeof settings>;
