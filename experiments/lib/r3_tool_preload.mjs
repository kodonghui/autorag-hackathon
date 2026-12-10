// Keep the common Agent runner's original cache interception, while routing its
// actual upstream requests through the approved logging proxy. node --import
// is inherited by the per-question forked processes.
//
// The shared runner also traces every actual Qwen call; add the family tag R3
// to its already-masked R3-tool LangSmith payloads.
const direct = 'https://ws-xy0x6eo72e8uuer8.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1';
const proxy = 'http://127.0.0.1:18765/exp:R3/compatible-mode/v1';
const selected = (process.env.QWEN_BASE_URL ?? '').replace(/\/$/, '');
if (![direct, proxy].includes(selected)) throw new Error('Unexpected R3-tool Qwen endpoint');
const lsRuns = (process.env.LANGSMITH_ENDPOINT ?? 'https://api.smith.langchain.com')
  .replace(/\/$/, '') + '/runs';
const nativeFetch = globalThis.fetch.bind(globalThis);

globalThis.fetch = async (input, init) => {
  const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
  if (selected !== direct && url.startsWith(direct + '/')) {
    const redirected = selected + url.slice(direct.length);
    if (input instanceof Request) {
      return nativeFetch(new Request(redirected, input), init);
    }
    return nativeFetch(redirected, init);
  }
  if (url === lsRuns && typeof init?.body === 'string') {
    const body = JSON.parse(init.body);
    if (Array.isArray(body.tags) && body.tags.includes('R3-tool')) {
      body.tags = [...new Set(['R3', ...body.tags])];
      return nativeFetch(input, { ...init, body: JSON.stringify(body) });
    }
  }
  return nativeFetch(input, init);
};
