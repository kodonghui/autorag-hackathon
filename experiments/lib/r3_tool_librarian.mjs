// R3-tool: use the common Agent runner unchanged, adding exactly one read-only
// AgentTool at construction. The tool uses the same frozen graph as R3.
import { appendFileSync } from 'node:fs';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const realModule = process.env.R3_REAL_LIBRARIAN_MODULE;
const rowsPath = process.env.R3_ROWS_PATH;
const callLog = process.env.R3_TOOL_LOG;
if (!realModule || !rowsPath || !callLog) throw new Error('Missing R3-tool configuration');

const { AutoRAGAgent: BaseAgent } = await import(pathToFileURL(resolve(realModule)).href);
const graphScript = fileURLToPath(new URL('./r3_graph.py', import.meta.url));
const execute = promisify(execFile);
const qid = process.argv[process.argv.lastIndexOf('--child') + 1];

const tool = {
  name: 'kg_lookup',
  label: 'Knowledge graph lookup',
  description: 'Look up related knowledge-table rows and their original source document paths for a PJ-xxx project ID or an exact entity value. Include the question topic together with the entity so relevant items rank first. Useful for cross-document project facts and relations. Returns at most 12 rows and ranked source paths; verify facts in the source documents.',
  parameters: {
    type: 'object',
    properties: {
      entity: {
        type: 'string',
        description: 'PJ-xxx or exact entity value, optionally followed by the question/topic',
      },
    },
    required: ['entity'],
    additionalProperties: false,
  },
  replay: 'safe',
  executionMode: 'sequential',
  async execute(toolCallId, params, signal) {
    const start = Date.now();
    const call = { question_id: qid, tool_call_id: toolCallId, tool: 'kg_lookup' };
    try {
      const entity = params?.entity;
      if (typeof entity !== 'string' || !entity.trim() || entity.length > 1024) {
        throw new Error('Invalid entity argument');
      }
      // Pass the entity as an argument, never as shell code, with no API
      // credentials in the child environment. Only the input snapshot is read.
      const env = { ...process.env, PYTHONDONTWRITEBYTECODE: '1' };
      delete env.QWEN_API_KEY;
      delete env.LANGSMITH_API_KEY;
      const { stdout } = await execute('python3', [
        graphScript, '--rows', rowsPath, '--lookup=' + entity, '--limit', '12',
      ], { env, signal, timeout: 10_000, maxBuffer: 256 * 1024 });
      const result = JSON.parse(stdout);
      Object.assign(call, {
        projects: result.projects,
        matched_rows: result.matched_rows,
        row_ids: result.rows.map(r => r.row_id),
        source_documents: result.source_documents,
        ok: true,
      });
      return {
        content: [{ type: 'text', text: JSON.stringify(result) }],
        details: {
          projects: result.projects, matched_rows: result.matched_rows,
          row_ids: call.row_ids, source_documents: result.source_documents,
        },
      };
    } catch (e) {
      call.ok = false;
      call.error = e?.name ?? 'Error';
      return {
        content: [{ type: 'text', text: 'Knowledge graph lookup failed.' }],
        details: { error: call.error },
        isError: true,
      };
    } finally {
      call.ms = Date.now() - start;
      // Do not persist arbitrary model-generated arguments or tool text.
      appendFileSync(callLog, JSON.stringify(call) + '\n', { mode: 0o600 });
    }
  },
};

export class AutoRAGAgent extends BaseAgent {
  constructor(options) {
    super({ ...options, tools: [...(options.tools ?? []), tool] });
  }
}
