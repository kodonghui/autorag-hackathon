import { DatabaseSync, type SQLInputValue } from 'node:sqlite';
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';
export const CASE = 'case-1';
export const now = () => new Date().toISOString();
export const uid = () => randomUUID();
export type Row = Record<string, any>;
export class Store {
  db: DatabaseSync;
  constructor(data: string) {
    mkdirSync(data, { recursive: true, mode: 0o700 });
    this.db = new DatabaseSync(join(data, 'handoff.sqlite'));
    this.db.exec('PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;');
    if (!this.db.prepare('PRAGMA user_version').get()?.user_version) {
      this.tx(() => {
        this.db.exec(readFileSync(new URL('./schema.sql', import.meta.url), 'utf8'));
        this.run('INSERT INTO cases(id,title,member_a,member_c,member_b,created_at) VALUES(?,?,?,?,?,?)', CASE, 'PJ-018 도래온 연구정보 업무 서버 18차 구축', '전임자', '상급자', '후임자', now());
        this.db.exec('PRAGMA user_version=2');
      });
    }
    if(this.db.prepare('PRAGMA user_version').get()?.user_version===1){
      this.tx(()=>{
        const ddl=readFileSync(new URL('./schema.sql',import.meta.url),'utf8');
        const start=ddl.indexOf('CREATE TABLE drafts (');
        const end=ddl.indexOf('\n);',start)+3;
        this.db.exec(ddl.slice(start,end).replace('CREATE TABLE drafts (','CREATE TABLE drafts_v2 ('));
        this.db.exec('INSERT INTO drafts_v2 SELECT * FROM drafts; DROP TABLE drafts; ALTER TABLE drafts_v2 RENAME TO drafts;');
        this.db.exec('ALTER TABLE answers ADD COLUMN trace_json TEXT; PRAGMA user_version=2;');
      });
    }
    // Process state is never reported as an indefinite running success after a restart.
    this.db.exec("UPDATE files SET status='failed',error='서버 재시작으로 처리 중단' WHERE status='processing'; UPDATE drafts SET bot_status='failed',bot_reason='error' WHERE bot_status='running'; UPDATE rag_indexes SET status='failed',error='서버 재시작으로 처리 중단' WHERE status='building'; UPDATE packages SET status='failed',error='서버 재시작으로 처리 중단' WHERE status='building';");
  }
  get(sql: string, ...args: SQLInputValue[]): Row | undefined { return this.db.prepare(sql).get(...args); }
  all(sql: string, ...args: SQLInputValue[]): Row[] { return this.db.prepare(sql).all(...args); }
  run(sql: string, ...args: SQLInputValue[]) { return this.db.prepare(sql).run(...args); }
  tx<T>(fn: () => T): T {
    this.db.exec('BEGIN IMMEDIATE');
    try { const r = fn(); this.db.exec('COMMIT'); return r; } catch (e) { this.db.exec('ROLLBACK'); throw e; }
  }
  case() { const r = this.get('SELECT * FROM cases WHERE id=?', CASE)!;
    return {id:r.id,title:r.title,status:r.status,collectionClosed:!!r.collection_closed,latestVersion:r.latest_version,searchableVersion:this.get("SELECT max(version) AS n FROM rag_indexes WHERE case_id=? AND scope='approved' AND status='ready'",CASE)?.n ?? null,members:{A:r.member_a,C:r.member_c,B:r.member_b}};
  }
}
