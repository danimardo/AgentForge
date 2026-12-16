// Registro auxiliar opcional. No modifica la base nativa ni almacena transcripciones.
import { DatabaseSync } from 'node:sqlite'
import { createHash } from 'node:crypto'
import { existsSync } from 'node:fs'
import { join } from 'node:path'

const key = value => createHash('sha256').update(value).digest('hex')

export function observe(db, root, data) {
  const {session_id:session,agent_id:agent}=data
  if (![session,agent].every(s=>typeof s==='string' && /^[a-zA-Z0-9_-]{1,120}$/.test(s))) return false
  const folder=join(root,'.local','agentforge')
  if(!existsSync(join(folder,'observe.enabled'))) return false
  const runId=session+':'+agent
  const run=db.prepare(`SELECT role,task_id,session_id,agent_id FROM run WHERE run_id=?`).get(runId)
  if(!run||run.session_id!==session||run.agent_id!==agent) return false
  const ids=new Set(String(data.description??'').match(/\b(?:T\d{3,5}|OM-\d{2})\b/g)??[])
  const task=run.task_id && /^(T\d{3,5}|OM-\d{2})$/.test(run.task_id)?run.task_id:null
  const candidate=ids.size===1?[...ids][0]:null
  const state=ids.size>1||task&&candidate&&task!==candidate?'ambiguous':task?'native':candidate?'candidate':'unknown'
  const role=['implementador','revisor','validador','agy','Explore','general-purpose'].includes(run.role)?run.role:'other'
  const log=new DatabaseSync(join(folder,'observation.sqlite'),{timeout:10})
  try {
    log.exec(`PRAGMA busy_timeout=10;
      CREATE TABLE IF NOT EXISTS observed(
        ref TEXT PRIMARY KEY, first_ms INTEGER NOT NULL, role TEXT NOT NULL,
        state TEXT NOT NULL, task TEXT)`)
    const totals=db.prepare(`SELECT count(*) n,
      count(CASE WHEN confidence='measured' AND input_new IS NOT NULL AND output_billed IS NOT NULL
        AND cache_read IS NOT NULL AND cache_write_5m IS NOT NULL AND cache_write_1h IS NOT NULL
        THEN 1 END) measured FROM request WHERE run_id=?`).get(runId)
    log.exec(`CREATE TABLE IF NOT EXISTS coverage(ref TEXT PRIMARY KEY, requests INTEGER, measured INTEGER);
      BEGIN IMMEDIATE`)
    log.prepare(`INSERT INTO observed VALUES(?,?,?,?,?)
      ON CONFLICT(ref) DO UPDATE SET
        state=CASE WHEN observed.state='ambiguous' OR excluded.state='ambiguous'
          OR observed.task<>excluded.task THEN 'ambiguous'
          WHEN observed.state='native' THEN 'native'
          WHEN excluded.state='unknown' THEN observed.state ELSE excluded.state END,
        task=CASE WHEN observed.state='ambiguous' OR excluded.state='ambiguous'
          OR observed.task<>excluded.task THEN NULL ELSE coalesce(excluded.task,observed.task) END`)
      .run(key(runId),Date.now(),role,state,state==='ambiguous'?null:task||candidate)
    log.prepare('INSERT OR REPLACE INTO coverage VALUES(?,?,?)').run(key(runId),totals.n,totals.measured)
    log.exec('COMMIT')
    return true
  } finally {log.close()}
}
