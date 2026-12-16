// Run from the detached pilot worktree. Only fixture data and temporary databases.
import assert from 'node:assert/strict'
import { copyFileSync, mkdtempSync, existsSync, readFileSync, writeFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { performance } from 'node:perf_hooks'
import { execFileSync } from 'node:child_process'
import { DatabaseSync } from 'node:sqlite'

const root=process.cwd()
const git=(...args)=>execFileSync('git',args,{encoding:'utf8'}).trim()
assert.equal(git('rev-parse','--abbrev-ref','HEAD'),'HEAD','Solo worktree separado')
assert.ok(statSync('.git').isFile())
const base=git('rev-parse','HEAD')
const dir=mkdtempSync(join(root,'.local/agentforge-'))
const moduleAt=name=>import(pathToFileURL(resolve('scripts/arnes',name)).href)
const {procesar}=await moduleAt('registrar-modelos.mjs')
const {registrar}=await moduleAt('registrar-resultado.mjs')
const {PROYECTO_ID:project}=await moduleAt('telemetria/proyecto.mjs')
const fixture=resolve('scripts/arnes/telemetria/fixtures/om-03/agent-fx0001.jsonl')
const input={session_id:'pilot',agent_id:'fx0001',agent_type:'implementador',
  description:'[T123] prueba aislada',agent_transcript_path:fixture}
const opts=tag=>({rutaDb:join(dir,tag+'.sqlite'),rutaJsonl:join(dir,tag+'.jsonl'),
  rutaErrores:join(dir,tag+'-errors.jsonl')})
const normal=opts('normal'), measured=opts('measured')
const id='pilot:fx0001',attempt='i1'
const nativeRows=db=>db.prepare('SELECT * FROM request ORDER BY request_key').all()
const dbAt=opt=>new DatabaseSync(opt.rutaDb)
delete process.env.AF_PILOT_JOURNAL
const previous=process.env.AF_PILOT_ATTEMPT
delete process.env.AF_PILOT_ATTEMPT
const original=await procesar(input,normal)
const timing=[[],[]], cpu=[[],[]]
const first=dbAt(normal)
const run=first.prepare('SELECT * FROM run').get()
assert.equal(run.task_id,'T123')
const start=Date.parse(run.started_at), end=Date.parse(run.ended_at)
first.close()
const journal=measured.rutaDb+'.af.sqlite'
const log=new DatabaseSync(journal)
log.exec('CREATE TABLE events(kind TEXT,id TEXT,data TEXT,PRIMARY KEY(kind,id))')
const record=e=>log.prepare('INSERT INTO events VALUES(?,?,?)').run(e.kind,e.id,JSON.stringify(e))
record({kind:'attempt',id:attempt,project,spec:'001-demo',task:'T123',number:1,base,start:start-1000,required:['unit']})
process.env.AF_PILOT_ATTEMPT=attempt
assert.deepEqual(await procesar(input,measured),original)
assert.equal(log.prepare("SELECT COUNT(*) n FROM events WHERE kind='link'").get().n,1)
for(let i=0;i<24;i++) {
  for(const mode of [i%2,1-i%2]){
    if(mode) process.env.AF_PILOT_ATTEMPT=attempt
    else delete process.env.AF_PILOT_ATTEMPT
    const opt=mode?measured:normal
    const t=performance.now(),u=process.cpuUsage()
    await procesar(input,opt)
    const elapsed=performance.now()-t,v=process.cpuUsage(u)
    timing[mode].push(elapsed)
    cpu[mode].push((v.user+v.system)/1000)
  }
}
process.env.AF_PILOT_ATTEMPT='absent'
assert.deepEqual(await procesar(input,measured),original)
process.env.AF_PILOT_ATTEMPT=attempt
log.exec('BEGIN IMMEDIATE')
try { assert.deepEqual(await procesar(input,measured),original) }
finally { log.exec('ROLLBACK') }
process.env.AF_PILOT_JOURNAL='invalid/name'
assert.deepEqual(await procesar(input,measured),original)
delete process.env.AF_PILOT_JOURNAL
delete process.env.AF_PILOT_ATTEMPT
assert.equal(existsSync(normal.rutaDb+'.af.sqlite'),false)
const a=dbAt(normal),b=dbAt(measured)
assert.deepEqual(nativeRows(a),nativeRows(b))
assert.equal(nativeRows(b).length,3)
assert.equal(log.prepare("SELECT COUNT(*) n FROM events WHERE kind='link'").get().n,1)
assert.ok(!existsSync(normal.rutaErrores)&&!existsSync(measured.rutaErrores))
const verdict={proyecto:project,tarea:'T123',intento:1,rol:'implementador',modelo:run.effective_model,
  esfuerzo:'medium',veredicto:'aceptado',run_id:id}
for(let n=0;n<2;n++) registrar(b,verdict,{ahora:()=>new Date(end+2000).toISOString()})
assert.equal(b.prepare('SELECT COUNT(*) n FROM quality').get().n,1)
assert.equal(b.prepare('SELECT COUNT(*) n FROM run').get().n,1)
record({kind:'check',id:'u',name:'unit',attempt,start:end+100,end:end+1100,result:'pass'})
record({kind:'decision',id:attempt,end:end+2000,result:'aceptado'})
a.close();b.close();log.close()
if(previous!==undefined) process.env.AF_PILOT_ATTEMPT=previous
function summary(values){
  const sorted=[...values].sort((a,b)=>a-b)
  return {median:(sorted[11]+sorted[12])/2,p95:sorted[22],mean:values.reduce((a,b)=>a+b)/values.length}
}
// Second run: synthetic fixture with explicit cache breakdown in every request.
const full=opts('full')
const enriched=readFileSync(fixture,'utf8').trim().split('\n').map(line=>{
  const event=JSON.parse(line), usage=event.message?.usage
  if(usage&&!usage.cache_creation) usage.cache_creation={ephemeral_5m_input_tokens:usage.cache_creation_input_tokens,ephemeral_1h_input_tokens:0}
  return JSON.stringify(event)
}).join('\n')
const fullInput={...input,agent_transcript_path:join(dir,'agent-full.jsonl')}
writeFileSync(fullInput.agent_transcript_path,enriched)
const fullJournal=full.rutaDb+'.af.sqlite'
const extra=new DatabaseSync(fullJournal)
extra.exec('CREATE TABLE events(kind TEXT,id TEXT,data TEXT,PRIMARY KEY(kind,id))')
const rows=new DatabaseSync(journal,{readOnly:true})
for(const e of rows.prepare("SELECT * FROM events WHERE kind IN ('attempt','check')").all()){
  extra.prepare('INSERT INTO events VALUES(?,?,?)').run(e.kind,e.id,e.data)
}
process.env.AF_PILOT_ATTEMPT=attempt
await procesar(fullInput,full)
assert.equal(extra.prepare("SELECT COUNT(*) n FROM events WHERE kind='link'").get().n,1)
const decision=rows.prepare("SELECT data FROM events WHERE kind='decision'").get()
extra.prepare("INSERT INTO events VALUES('decision',?,?)").run(attempt,decision.data)
rows.close();extra.close()
const complete=dbAt(full)
registrar(complete,verdict,{ahora:()=>new Date(end+2000).toISOString()})
assert.equal(complete.prepare("SELECT COUNT(*) n FROM request WHERE confidence='measured'").get().n,3)
complete.close()
delete process.env.AF_PILOT_ATTEMPT
// Fresh associations, including the first journal write. Exclude fixture setup.
const {linkMeasured}=await moduleAt('agentforge-bridge.mjs')
const trialDb=join(dir,"fresh.sqlite")
copyFileSync(full.rutaDb,trialDb)
copyFileSync(fullJournal,trialDb+".af.sqlite")
const bench=new DatabaseSync(trialDb)
const benchLog=new DatabaseSync(trialDb+".af.sqlite")
const writes=[],writeCpu=[]
for(let i=0;i<100;i++){
  const agent_id='trial'+i,runId='pilot:'+agent_id,key='id'+i
  bench.prepare('INSERT INTO run(run_id,project_id,role,task_id,session_id,agent_id,provider,started_at) VALUES(?,?,?,?,?,?,?,?)')
    .run(runId,project,'implementador','T123','pilot',agent_id,'demo',run.started_at)
  benchLog.prepare('INSERT INTO events VALUES(?,?,?)').run('attempt',key,JSON.stringify({
    kind:'attempt',id:key,project,spec:'001-demo',task:'T123',number:i+2,base,start:start-1000,required:['unit']}))
  const t=performance.now(),u=process.cpuUsage()
  assert.equal(linkMeasured(bench,trialDb,{...input,agent_id},key),true)
  writes.push(performance.now()-t)
  const v=process.cpuUsage(u)
  writeCpu.push((v.user+v.system)/1000)
}
benchLog.close()
bench.close()
const fresh={n:writes.length,median_ms:writes.sort((a,b)=>a-b)[49],p95_ms:writes[94],
  mean_cpu_ms:writeCpu.reduce((a,b)=>a+b)/writeCpu.length}
const result={fresh,fullJournal,fullDb:full.rutaDb,base,journal,db:measured.rutaDb,repeats:24,elapsed_ms:timing.map(summary),cpu_ms:cpu.map(summary),
  bytes:statSync(journal).size,requests:3,runs:1,verdicts:1}
writeFileSync(join(dir,'benchmark.json'),JSON.stringify(result,null,2))
console.log(JSON.stringify(result))
