// Optional, synchronous only while a measured run is already open.
import { DatabaseSync } from 'node:sqlite'
import { existsSync } from 'node:fs'
import { join } from 'node:path'

export function linkMeasured(db,rutaDb,datos,attempt) {
  const {session_id:session,agent_id:agent}=datos
  if(![session,agent,attempt].every(s=>typeof s==='string'&&/^[a-zA-Z0-9_-]{1,120}$/.test(s))) return false
  const name=process.env.AF_PILOT_JOURNAL
  if(name&&(!/^[a-z0-9][a-z0-9_-]{0,62}$/.test(name)||!process.env.LOCALAPPDATA)) return false
  const path=name?join(process.env.LOCALAPPDATA,'AgentForge','traces','trace-'+name+'.sqlite'):rutaDb+'.af.sqlite'
  if(!existsSync(path)) return false
  const id=session+':'+agent
  const run=db.prepare('SELECT project_id,task_id,session_id,agent_id,attempt,base_commit,started_at FROM run WHERE run_id=?').get(id)
  if(!run?.task_id||run.session_id!==session||run.agent_id!==agent) return false
  const log=new DatabaseSync(path,{timeout:10})
  try {
    log.exec('PRAGMA busy_timeout=10;BEGIN IMMEDIATE')
    const get=log.prepare('SELECT data FROM events WHERE kind=? AND id=?')
    const raw=get.get('attempt',attempt)
    if(!raw||get.get('decision',attempt)) return false
    const a=JSON.parse(raw.data)
    if(a.id!==attempt||a.project!==run.project_id||a.task!==run.task_id||
      (run.attempt!=null&&a.number!==run.attempt)||(run.base_commit&&run.base_commit!==a.base)||
      !(Date.parse(run.started_at)>=a.start)) return false
    const previous=get.get('link',id)
    if(previous) return JSON.parse(previous.data).attempt===attempt
    const event={kind:'link',id,attempt}
    log.prepare('INSERT INTO events VALUES(?,?,?)').run(event.kind,id,JSON.stringify(event))
    log.exec('COMMIT')
    return true
  } finally {log.close()}
}
