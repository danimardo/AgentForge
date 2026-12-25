// Solo observación. Nunca guardar argumentos, mensajes, rutas de herramientas o salidas.
const id = 'agentforge'
const options = [
  ['stats','Estadísticas de cuota'],['report','Informe local · today, week o month'],
  ['quotas','Consultar las cuotas de CCAM'],
  ['refresh', 'Actualizar rama y tareas'],
  ['config', 'Abrir los ajustes del panel'],
  ['on', 'Activar en este proyecto'],
  ['off', 'Desactivar en este proyecto']
]
const optionHint = '[' + options.map(([name])=>name).join(' | ') + ']'

let projectInfo=null
async function inspectProject($,action='inspect'){
  const token=epoch
  try {
    const r=await $.process.run(['python','-I','-S','projects.py',action],{
      cwd:$.plugin.root,stdin:JSON.stringify({root}),timeoutMs:8000})
    if(r.exitCode||r.isStdoutTruncated)throw Error('catalog')
    const info=JSON.parse(r.stdout)
    if(token===epoch&&Array.isArray(info.tech)&&Array.isArray(info.harness)) projectInfo=info
  } catch {
    if(action==='init')warning='No se pudo registrar el proyecto'
  }
}
let root = '', projectKey = '', enabled = false, auto = false
let branch = '', specs = [], warning = '', page = 0, tab = 'home', generation = 0
let timer, loading = false
let today=null, copies=null, remote=null, remoteCache=null, hasGit=false, mainRoot='', stamp='', scanStatus='', lastSnapshot='', checkedAt=0
const readingTime=ms=>{
  const d=new Date(ms), two=n=>String(n).padStart(2,'0')
  return two(d.getDate())+'/'+two(d.getMonth()+1)+' '+d.toTimeString().slice(0,8)
}
// Copias de trabajo y avance de hoy. Si falla, el recuento principal sigue siendo válido.
async function fetchExtras($,main,remote) {
  const result=await $.process.run(['python','-I','-S','progress.py'],{
    cwd:$.plugin.root,stdin:JSON.stringify({main,ref:remote?.sha,local:remote?[...remote.changed]:[]}),timeoutMs:15000})
  if(result.exitCode||result.isStdoutTruncated)throw Error('progress')
  const data=JSON.parse(result.stdout)
  const valid=data.copies&&Object.values(data.copies).every(n=>Number.isSafeInteger(n)&&n>0)
  return {daily:data.daily||null,
    copies:valid?new Map(Object.entries(data.copies).map(([name,n])=>[clean(name),n])):null}
}
// Regla única de Spec Kit: specs/<especificación>/tasks.md, exista o no un script de progreso.
async function readSpecs($,base,known,current) {
  const path=base+'/specs', list=[]
  if (!await $.fs.exists(path)) return {list,notice:''}
  if ((await $.fs.list(base)).some(i=>i.name==='specs' && i.isLink)) throw Error('link')
  const folders=(await $.fs.list(path)).filter(i=>!i.isLink && i.kind!=='file' &&
    !i.name.startsWith('.') && !/[\\/]/.test(i.name)).sort((a,b)=>a.name.localeCompare(b.name))
  for (let i=0;i<Math.min(folders.length,200);i+=5) {
    if (!current()) break
    list.push(...await Promise.all(folders.slice(i,Math.min(i+5,200)).map(async item=>{
      const name=clean(item.name), dir=path+'/'+item.name
      try {
        const file=(await $.fs.list(dir)).find(f=>f.name==='tasks.md')
        if (!file) return {name,empty:true}
        if (file.isLink) return {name,error:'tasks.md es un enlace'}
        if (file.size>2*1024*1024) return {name,error:'supera 2 MiB'}
        const body=await $.fs.read(dir+'/tasks.md')
        return {name,modified:file.mtimeMs||0,...count(body),phases:phases(body)}
      } catch {
        // Un agente puede estar escribiendo el archivo: conservar la cifra anterior con aviso.
        return {...known.find(s=>s.name===name),name,error:'sin lectura actual'}
      }
    })))
  }
  return {list,notice:folders.length>200?'Vista parcial · primeras 200 carpetas':''}
}
let checks = [], live = new Map(), serial = 0
const clean = s => String(s).replace(/[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g, '').slice(0,120)
function count(text) {
  let total=0, done=0, fence=''
  for (const raw of text.replace(/^\uFEFF/,'').split(/\r?\n/)) {
    const line=raw.trim()
    if (fence) {
      if (line.length>=fence.length && [...line].every(c=>c===fence[0])) fence=''
      continue
    }
    fence=line.match(/^(?:\x60{3,}|~{3,})/)?.[0] || ''
    const marker=line.match(/^[-*+]\s+\[([ xX])\](?:\s|$)/)
    if (marker) { total++; if (marker[1]!==' ') done++ }
  }
  return {total,done}
}

async function locate($, cwd) {
  let dir=cwd.replace(/\\/g,'/').replace(/\/+$/,'')
  const fallback=dir
  while (dir && !/^[A-Za-z]:$/.test(dir)) {
    if (await $.fs.exists(dir+'/.specify') || await $.fs.exists(dir+'/.git') ||
        await $.fs.exists(dir+'/specs')) return dir
    const cut=dir.lastIndexOf('/')
    if (cut<=0) break
    dir=dir.slice(0,cut)
  }
  return fallback
}

// Donde se integra en el servidor, la carpeta principal puede llevar semanas sin actualizarse.
// Si solo va por detrás de su rama remota ya descargada, se cuenta lo que tendría al ponerse al día.
async function readRemote($,base) {
  const git=(...args)=>$.process.run(['git','--no-optional-locks','--no-lazy-fetch','-C',base,...args],{timeoutMs:8000})
  const must=async(...args)=>{
    const r=await git(...args)
    if(r.exitCode||r.isStdoutTruncated)throw Error('git')
    return r.stdout
  }
  const up=await git('rev-parse','@{upstream}','--abbrev-ref','@{upstream}')
  const [sha,name]=up.stdout.trim().split(/\r?\n/)
  if(up.exitCode||!name||!/^[0-9a-f]{40,64}$/.test(sha))return null
  const [ahead,behind]=(await must('rev-list','--left-right','--count','HEAD...'+sha)).trim().split(/\s+/).map(Number)
  if(ahead!==0||!(behind>0))return null
  // Lo que se edita en la carpeta y aún no tiene commit se sigue leyendo de ella.
  const changed=new Set()
  for(const part of (await must('status','--porcelain','-z','--untracked-files=all','--','specs')).split('\0')){
    const m=part.match(/^(?:.. )?specs\/([^/]+)\/tasks\.md$/)
    if(m)changed.add(m[1])
  }
  if(remoteCache?.sha!==sha){
    const files=(await must('ls-tree','-r','-z','--name-only',sha,'specs/')).split('\0')
      .map(f=>f.match(/^specs\/([^/.][^/]*)\/tasks\.md$/)?.[1]).filter(Boolean).slice(0,200)
    const list=[]
    for(let i=0;i<files.length;i+=5)list.push(...await Promise.all(files.slice(i,i+5).map(async folder=>{
      const body=await must('show',sha+':specs/'+folder+'/tasks.md')
      return {folder,name:clean(folder),modified:0,...count(body),phases:phases(body)}
    })))
    remoteCache={sha,list}
  }
  return {sha,name:clean(name),behind,changed,list:remoteCache.list}
}
function mergeRemote(local,remote) {
  const kept=new Set([...remote.changed].map(clean)), names=new Set(remote.list.map(s=>s.name))
  return [...remote.list.filter(s=>!kept.has(s.name)),
    ...local.filter(s=>kept.has(s.name)||s.empty&&!names.has(s.name))].sort((a,b)=>a.name.localeCompare(b.name))
}
async function refresh($) {
  const token=++generation, current=()=>token===generation&&enabled
  loading=true
  redraw($)
  try {
    let nextBranch='', base=root
    const git=await $.fs.exists(root+'/.git')
    if (git) {
      try {
        const info=await $.process.run(['git','--no-optional-locks','-C',root,'rev-parse',
          '--abbrev-ref','HEAD','--path-format=absolute','--git-dir','--git-common-dir'],{timeoutMs:3000})
        const [name,dir,common]=info.stdout.trim().split(/\r?\n/)
        if (!info.exitCode && name && common) {
          nextBranch=clean(name)+(dir!==common?' · worktree':'')
          const main=dir!==common&&common.endsWith('/.git')?common.slice(0,-5):''
          if (main && await $.fs.exists(main+'/specs')) base=main
        }
      } catch {}
      if (!nextBranch) nextBranch='Rama sin confirmar'
    }
    let {list,notice}=await readSpecs($,base,base===mainRoot?specs:[],current)
    if (!current()) return
    let ahead=null
    if (git) {
      try { ahead=await readRemote($,base) } catch {
        // No alternar entre dos cifras distintas por un fallo pasajero.
        if (remote&&base===mainRoot) throw Error('remote')
        notice=notice||'Rama remota sin confirmar'
      }
      if (ahead) list=mergeRemote(list,ahead)
    }
    const at=await $.clock.now()
    if (!current()) return
    if (base!==mainRoot) { today=null; copies=null }
    remote=ahead
    mainRoot=base
    hasGit=git
    branch=nextBranch
    specs=list
    checkedAt=at
    stamp=readingTime(at)
    const snapshot=JSON.stringify(list.map(s=>[s.name,s.done,s.total]))
    scanStatus=lastSnapshot===snapshot?'Mismas cifras':lastSnapshot?'Cifras actualizadas':'Leído'
    lastSnapshot=snapshot
    warning=notice || (list.some(i=>i.error) ? 'Recuento parcial · ver Tareas' : '')
    redraw($)
    let extra={daily:null,copies:null}
    if (list.length) try { extra=await fetchExtras($,base,ahead) } catch {}
    if (!current()) return
    today=extra.daily
    copies=extra.copies
  } catch {
    if (!current()) return
    checkedAt=now
    warning=stamp?'Error al actualizar · datos anteriores':'No se pudo leer specs'
  } finally {
    if(token===generation){loading=false;redraw($)}
  }
}

function schedule($) {
  timer?.cancel()
  loading=true
  timer=$.clock.after(100, async ()=>{
    timer=undefined
    if (!enabled) return
    try { await refresh($) } catch { warning='Lectura incompleta' }
    finally { redraw($) }
  })
}

function redraw($) {
  try { $.ui.invalidate('ui.render') } catch {}
}
function totals() {
  const done=specs.reduce((n,r)=>n+(r.done||0),0)
  const total=specs.reduce((n,r)=>n+(r.total||0),0)
  return {done,total,label:total?done+'/'+total+' marcadas · '+(total-done)+' por hacer':
    !stamp?'Sin lectura todavía':specs.length?'Sin tareas todavía':'Sin especificaciones'}
}
let knownAgents=false, agents=[], profile='', started=0, now=0, tick, polling=false, principal={}, cpuState='idle'
let context=null, records=[], picked='', detail='', prefs={}, peers=[], identity='', lastSync=0
let idMap=new Map(), samples=new Map(), epoch=0
const docsSeen=new Map()
function measureContext(e,item,result){
  const read=e.tool==='Read'
  const file=read && typeof e.file_path==='string'?e.file_path.replace(/\\/g,'/'):''
  if(read && !/\.(md|mdx|rst|txt|adoc)$/i.test(file))return
  const leaf=file.split('/').pop().toLowerCase()
  const category=!read?'mensaje':/^(claude|agents|constitution)\.md$/.test(leaf)?'normas':
    /^(spec|plan|tasks|research|data-model|quickstart)\.md$/.test(leaf)?'spec':
    /\/(arnes|harness)\//i.test(file)?'arnés':'documentación'
  if(read && !docsSeen.has(file)){
    if(docsSeen.size>=5000)return
    docsSeen.set(file,docsSeen.size+1)
  }
  const who=e.agentId||'principal'
  if(e.agentId&&!idMap.has(who))idMap.set(who,'A'+(idMap.size+1))
  const agent=e.agentId?idMap.get(who):'principal'
  const role=e.agentId?agents.find(a=>a.key===agent)?.role||'Subagente':'Coordinador'
  const text=read?result.result:e.tool==='SendMessage'?e.message:e.prompt
  const size=typeof text==='string'?text.length:null
  measure('context',item.start,item.end,{agent,role,category,size,
    document:read?docsSeen.get(file):0,batch:started,
    partial:read && (e.offset!=null||e.limit!=null||e.pages!=null)})
}
let queue=[], sequence=0, technology='', flushing=false, lost=0
function measure(kind,start,finish,data) {
  const spec=specs.find(s=>branch.split(' · ')[0].split('/').pop()===s.name)
  const phase=spec?.phases?.findIndex(x=>x.name&&x.done<x.total)??-1
  queue.push({id:identity+'-'+started+'-'+(++sequence),session:identity,profile:profile||'local',
    project:root.split('/').pop(),technology,spec:spec?.name||'—',phase:phase<0?'—':String(phase+1),
    parallel:knownAgents?agents.filter(a=>a.status==='running').length:null,
    kind,start,finish,...data})
  if(queue.length>2000){queue.shift();lost++}
}
async function flush($) {
  if(flushing||!queue.length) return
  const token=epoch, events=queue.splice(0)
  flushing=true
  try {await backend($,'events',{events,root})}
  catch {if(token===epoch){queue=events.concat(queue);lost+=Math.max(0,queue.length-2000);queue=queue.slice(-2000)}}
  finally {if(token===epoch) flushing=false}
}
let stats=[], requestId=0
async function loadStats($) {
  const request=++requestId
  const period=['week','today','month'][prefs.period||0]
  try {
    const data=await backend($,'stats',{period,weekly:!!prefs.weekly})
    if(request===requestId) stats=data.trends
  } catch {if(request===requestId) stats=null}
}
let lastPoll=0
let visible=false, quota={}, pending='', expand='', confirmUntil=0, dueAt=0
const orders=['Margen 5h','Margen semanal','Combinado','Reinicio','Nombre','CCAM']
async function backend($,mode,data={}) {
  const cwd=$.plugin.root
  const result=await $.process.run(['python','-I','monitor.py',mode],{
    cwd,stdin:JSON.stringify(data),timeoutMs:mode==='renew'?50000:24000})
  if(result.exitCode || result.isStdoutTruncated) throw Error('monitor')
  return JSON.parse(result.stdout)
}
function fetchQuota($,mode) {
  if(pending) return
  const token=epoch
  pending=mode
  $.clock.after(1,async()=>{
    if(token!==epoch) return
    try {
      const result=await backend($,mode)
      if(token!==epoch) return
      quota=result
    } catch { if(token===epoch) quota={...quota,error:true} }
    if(token!==epoch) return
    pending=''
    if(mode!=='cache'&&!quota.busy) lastPoll=now
    dueAt=now+(quota.busy?5000:(quota.settings?.visible||60)*1000)
    for(const a of quota.accounts||[]) for(const w of [a.five,a.week,...a.models])
      if(w.reset*1000>now) dueAt=Math.min(dueAt,w.reset*1000)
    redraw($)
    if(mode==='cache'&&visible&&tab==='quotas'&&!quota.busy) {
      const ages=(quota.accounts||[]).filter(a=>a.status==='ok').map(a=>now-a.at*1000)
      const oldest=Math.max(...ages)
      if(!ages.length||oldest>=60000||quota.error) fetchQuota($,'poll')
      else dueAt=Math.min(dueAt,now+60000-oldest)
    }
  })
}
function sortAccounts(accounts,order) {
  const score=a=>{
    const f=a.five.p??Infinity,w=a.week.p??Infinity
    if(order===1) return w
    if(order===2) return Math.max(f,w)
    if(order===3) return Math.min(...[a.five,a.week,...a.models].map(v=>v.reset).filter(r=>r*1000>now))
    return order===0?f:0
  }
  const rank=a=>a.name===profile?0:a.status==='ok'?1:2
  return [...accounts].sort((a,b)=>rank(a)-rank(b)||(order===4?a.name.localeCompare(b.name):score(a)-score(b)))
}
function span(seconds) {
  const m=Math.max(0,Math.ceil(seconds/60))
  return m>=1440?Math.floor(m/1440)+'d '+Math.floor(m%1440/60)+'h':m>=60?Math.floor(m/60)+'h '+m%60+'m':m+'m'
}
let machine=null, reading=false
async function resources($){
  if(reading)return
  reading=true
  try {machine=await backend($,'resources')} catch {machine=null}
  finally {reading=false}
  redraw($)
}
let cards=null
async function loadCards($){
  const token=epoch
  try {
    const data=await backend($,'memory',{project:projectInfo?.label||root.split('/').pop()})
    if(token===epoch)cards=data
  } catch {if(token===epoch)cards=null}
}
const titles={resources:'Recursos',knowledge:'Conocimiento',stats:'Estadísticas',quotas:'Cuotas',home:'General',agents:'Agentes',specs:'Tareas',tests:'Tests',sessions:'Sesiones',
  usage:'Eficiencia',live:'Actividad',alerts:'Alertas',config:'Ajustes',more:'Más'}
const statuses={running:'trabajando',pending:'pendiente',idle:'en pausa',waiting:'esperando',
  paused:'pausado',completed:'terminado',failed:'error',killed:'detenido',busy:'trabajando'}
const active=a=>['running','pending','waiting','paused','idle'].includes(a.status)
const compactModel=m=>clean(m||'modelo s/d').replace(/^claude-/i,'').replace(/^(sonnet|haiku|opus)/i,x=>x[0].toUpperCase()+x.slice(1))
const effort=v=>v==null?'esfuerzo sin confirmar':clean(v)
const duration=ms=>{
  const s=Math.floor(Math.max(0,ms)/1000)
  return [Math.floor(s/3600),Math.floor(s/60)%60,s%60].slice(s>=3600?0:1).map(n=>String(n).padStart(2,'0')).join(':')
}
const role=s=>clean(s||'Agente').replace(/^.*:/,'').replace(/^./,c=>c.toUpperCase())
const number=n=>Number.isFinite(n)?String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'.'):'s/d'
function phases(text) {
  const sections=[]
  let name='',code=''
  for (const raw of text.split(/\r?\n/)) {
    const s=raw.trim()
    if (code) {
      if (s.length>=code.length && [...s].every(c=>c===code[0])) code=''
      continue
    }
    code=s.match(/^(?:\x60{3,}|~{3,})/)?.[0]||''
    if (/^#{2,3}\s+/.test(s)) name=clean(s.replace(/^#+\s+/,''))
    const m=s.match(/^[-*+]\s+\[([ xX])\](?:\s|$)/)
    if (!m) continue
    if (sections.at(-1)?.name!==name) sections.push({name,total:0,done:0,items:[]})
    const part=sections.at(-1)
    part.items.push({done:m[1]!==' ',text:clean(s.slice(m[0].length))})
    part.total++
    if (m[1]!==' ') part.done++
  }
  return sections
}
function selected() {
  const direct=specs.find(s=>s.name===picked)
  if (direct) return direct
  const label=branch.split(' · ')[0].split('/').pop()
  return specs.find(s=>label===s.name)
}
function kind(cmd) {
  const types=[
    [/\bcargo\s+nextest\s+run\b/i,'Tests Rust · Nextest'],
    [/\bcargo\s+test\b/i,'Tests Rust · Cargo'],
    [/\bcargo\s+clippy\b/i,'Lint Rust · Clippy'],
    [/\bcargo\s+check\b/i,'Chequeo Rust · Cargo'],
    [/\bcargo\s+fmt\b/i,'Formato Rust'],
    [/\btauri\s+build\b/i,'Compilación Tauri'],
    [/\bcargo\s+build\b/i,'Compilación Rust'],
    [/\b(?:playwright|wdio|e2e)\b/i,'E2E'],
    [/\b(?:go test|vitest|pytest|unittest|svelte-check|eslint|prettier)\b/i,m=>m[0]],
    [/\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?(test|build|lint|check)\b/i,m=>m[0]]
  ]
  const labels=[]
  for (const [pattern,value] of types) {
    const m=cmd.match(pattern)
    if (m) labels.push(typeof value==='string'?value:value(m))
  }
  return labels.join(' + ')
}
function describe(e) {
  const command=String(e.command||'')
  if (['Bash','PowerShell'].includes(e.tool)) {
    const git=command.match(/\bgit\s+(diff|status|commit|push|log)\b/)
    return git?'Git · '+git[1]:'Comando de terminal'
  }
  return ({Read:'Lectura de archivo',Edit:'Edición',Write:'Escritura',Grep:'Búsqueda de texto',
    Glob:'Búsqueda de archivos',Agent:'Delegación',Task:'Delegación',AskUserQuestion:'Aclaración pendiente'})[e.tool]||'Herramienta'
}
function observe(list) {
  knownAgents=true
  const rows=list.map(a=>{
    if (!idMap.has(a.id)) idMap.set(a.id,'A'+(idMap.size+1))
    const last=a.lastRequest
    return {key:idMap.get(a.id),parent:a.parentId,role:role(a.type),status:a.status,
      model:compactModel(last?.model||a.model),level:effort(last?last.effort:a.effort),
      source:last?'última petición':'configuración',start:a.startTime,
      task:String(a.description||'').match(/\bT\d{3,5}\b/)?.[0],
      usage:a.usage?.length?a.usage.reduce((sum,r)=>sum+(r.output_tokens||0),0):null}
  })
  for (const r of rows) r.parent=idMap.get(r.parent)
  const previous=new Map(agents.map(a=>[a.key,a]))
  for(const a of rows) {
    const old=previous.get(a.key)
    if (!active(a)) a.end=old?.end||now
    previous.set(a.key,a)
  }
  const visible=new Set(rows.map(a=>a.key))
  for (const a of previous.values()) if (active(a)&&!visible.has(a.key)) a.status='unknown'
  const all=[...previous.values()]
  agents=[...all.filter(active),...all.filter(a=>!active(a)).slice(-30)]
}
function alertText() {
  if ([...live.values()].some(i=>i.question)) return '! Aclaración pendiente'
  if (cpuState==='waiting') return '! Claude espera intervención'
  return ''
}
function headline() {
  return alertText() || [...live.values()].reverse().find(a=>a.check)?.name ||
    [...live.values()].at(-1)?.name || (cpuState==='busy'?'Trabajando':'')
}
async function share($,token) {
  if (!identity || prefs.share!=='shared') {peers=[];return}
  if (lastSync && now-lastSync<5000) return
  lastSync=now
  const state=alertText()?'atención':headline()?'activo':'sin actividad'
  await $.store.set(identity,{at:now,profile,project:clean(root.split('/').pop()),state,agents:agents.filter(active).length})
  if (!enabled || token!==epoch || prefs.share!=='shared') {await $.store.delete(identity);return}
  if (tab!=='sessions') return
  const keys=(await $.store.keys()).filter(k=>k.startsWith('af3:')&&k!==identity).slice(-60)
  const result=[]
  for (const k of keys) {
    const peer=await $.store.get(k)
    if (peer && now>=peer.at && now-peer.at<20000) result.push(peer)
  }
  if (token===epoch && prefs.share==='shared') peers=result
}
async function sample($) {
  if (!enabled || polling) return
  const token=epoch
  polling=true
  try {
    now=await $.clock.now()
    let list
    try {list=await $.agent.list()} catch {knownAgents=false}
    if (token!==epoch || !enabled) return
    if (Array.isArray(list)) observe(list)
    try { await share($,token) } catch {warning='Sesiones sin sincronizar'}
  } catch { /* No interrumpir Claude si el host no expone una señal. */ }
  finally {polling=false;redraw($)}
}
async function startMonitor($) {
  const token=epoch
  try {
    technology='—'
    for(const [file,tech] of [['src-tauri','Tauri'],['wails.json','Wails'],['svelte.config.js','SvelteKit'],['svelte.config.ts','SvelteKit']])
      if(await $.fs.exists(root+'/'+file)){technology=tech;break}
  } catch {}
  try {profile=clean(await $.env.get('CCAM_PROFILE')||'')} catch {}
  try {principal.model=await $.session.model()} catch {}
  try {
    const level=await $.env.get('CLAUDE_CODE_EFFORT_LEVEL') || await $.settings.read({key:'effortLevel'})
    if (/^(low|medium|high|xhigh|max|[0-9]+)$/.test(String(level)) && principal.effort==null) {
      principal.effort=level
      principal.configured=true
    }
  } catch {}
  try {started=now=await $.clock.now()} catch {}
  try {identity='af3:'+await $.session.id()} catch {}
  if (!enabled || token!==epoch) return
  await sample($)
  if (!enabled || token!==epoch) return
  tick?.cancel()
  let turns=0
  tick=$.clock.every(1000,async ()=>{
    if (!enabled || token!==epoch) return
    now=await $.clock.now()
    turns++
    if(turns%30===0) await flush($)
    if(visible&&!loading&&['home','specs'].includes(tab)&&now-checkedAt>=60000) schedule($)
    if(visible&&tab==='quotas') {
      if(now>=dueAt) fetchQuota($,dueAt?'poll':'cache')
    } else {
      const mode=live.size||agents.some(a=>a.status==='running')||cpuState==='busy'?'active':'idle'
      const period=quota.settings?.[mode]||(mode==='active'?300:900)
      if(now-(lastPoll||started)>=period*1000 || (!lastPoll&&turns===10)) fetchQuota($,mode)
    }
    if (turns%5===0 || (turns%2===0 && (live.size||agents.some(active)))) await sample($)
    else if (live.size||agents.some(active)) redraw($)
  })
}
async function stopMonitor($) {
  await flush($)
  queue=[];lost=0;flushing=false
  lastPoll=0;visible=false;pending='';quota={};dueAt=0;expand='';confirmUntil=0
  epoch++; tick?.cancel();tick=undefined
  if (identity && prefs.share==='shared') try {await $.store.delete(identity)} catch {}
  knownAgents=false;agents=[];peers=[];records=[];profile='';principal={};context=null;identity='';picked='';detail=''
  cards=null;stats=[];requestId++;prefs={};samples.clear();idMap.clear();docsSeen.clear();cpuState='idle';started=0;lastSync=0
}
function draw($,e) {
  const {Box,Text,Button}=$.ui.resolve(e)
  const width=Math.max(8,e.props.bodyColumns || 36)
  const rows=e.props.bodyRows || e.props.scroll?.bodyRows || 22
  const themes=['AgentForge','Minimalista','Alto contraste','Claude','Monocromático']
  const line=(str,props={})=>{
    const style={...props}
    if(prefs.theme===1&&style.color&&!['error','warning','success'].includes(style.color))style.color='text'
    if(prefs.theme===2){style.bold=true;delete style.dimColor}
    if(prefs.theme===3&&['cyan','magenta','merged','remember','planMode','autoAccept'].includes(style.color))style.color='claude'
    if(prefs.theme===4||prefs.colors===false) delete style.color
    if(prefs.bold===false) delete style.bold
    return Text({...style,children:[str.length>width?str.slice(0,width-1)+'…':str]})}
  const row=children=>Box({flexDirection:'row',columnGap:1,children})
  const accent={color:'suggestion',bold:true}
  const attention={color:'warning',bold:true}
  const controlStyle=state=> {
    if (state==='OK') return {color:'success'}
    if (state==='error'||state==='denegada') return {color:'error',bold:true}
    return state==='en curso'?accent:attention
  }
  const modelLine=(model,level,suffix='')=>line(model+' · '+level+suffix,
    ['high','xhigh','max'].includes(level)?{color:'magenta',bold:true}:{})
  const button=(key,label,fn,style)=>Button({key,label,...(style?{children:[line(label,style)]}:{}),plain:true,onPress:async()=>{try{await fn()}catch{warning='Preferencia sin guardar'}redraw($)}})
  const save=()=>$.store.set('view:'+projectKey,prefs)
  const go=async key=>{
    tab=key;detail='';confirmUntil=0
    if(['home','specs'].includes(key)&&!loading&&now-checkedAt>15000) await refresh($)
    if(key==='resources'){await inspectProject($);await resources($)}
    if(key==='knowledge') await loadCards($)
    if(key==='stats') await loadStats($)
    if(key==='quotas') fetchQuota($,'cache')
    if (prefs.remember && !['more','config'].includes(key)) {prefs.open=key;await save()}
    if (key==='sessions'||key==='agents') {lastSync=0;await sample($)}
  }
  const counters={agents:agents.filter(active).length,tests:checks.filter(c=>c.end==null).length,
    alerts:checks.filter(c=>c.state==='error').length+Number(!!alertText())+Number(context>=[80,90,95,101][prefs.threshold||0])}
  const label=k=>titles[k]+(counters[k]?' '+counters[k]:'')
const colors={home:'suggestion',agents:'success',specs:'cyan',tests:'claude',live:'magenta',
    sessions:'planMode',usage:'autoAccept',quotas:'warning',stats:'merged',alerts:'error',resources:'cyan',knowledge:'remember',config:'text'}
  const standard=Object.keys(colors).filter(k=>titles[k])
  const order=[...new Set([...(prefs.orderTabs||['home',prefs.pin]),...standard])].filter(k=>standard.includes(k))
  const visibleTabs=order.filter(k=>k===tab||k==='config'||!prefs.hidden?.includes(k))
  const nav=k=>button(k,(k===tab?(prefs.icons===false?'>':'•'):'')+label(k),()=>go(k),
    {color:colors[k]||'text',bold:k===tab,underline:k===tab})
  const main=[], groups=[]
  const compactNav=prefs.singleRow===true
  let group=[], room=width-(compactNav?6:0)
  for(const k of visibleTabs){
    const space=label(k).length+(k===tab?1:0)+(group.length?1:0)
    if(space>room&&group.length){
      if(compactNav) break
      groups.push(group); group=[]; room=width
    }
    room-=label(k).length+(k===tab?1:0)+(group.length?1:0)
    main.push(k); group.push(k)
  }
  if(compactNav&&main.length<visibleTabs.length) group.push('more')
  if(group.length) groups.push(group)
  const badge=profile?' · '+profile:''
  const out=[line((root.split('/').pop()||'AgentForge')+badge,accent)]
  if (branch) out.push(line(branch,{dimColor:true}))
  for(const g of groups) out.push(row(g.map(nav)))
  if(prefs.rules!==false) out.push(line('─'.repeat(width),{dimColor:true}))
  if (!main.includes(tab)) out.push(line(titles[tab],accent))
  const toggle=async k=>{prefs[k]=!prefs[k];await save()}
  const cycle=(key,values,caption,fn)=>button('set-'+key,caption+' · '+values[prefs[key]||0]+' ›',async()=>{
    prefs[key]=((prefs[key]||0)+1)%values.length
    if(fn) await fn()
    await save()
  },{color:'suggestion'})
  const section=(name,color=colors[tab])=>line((prefs.icons===false?'':'▌ ')+name,{bold:true,color})
  const ratio=(n,total)=>total>0&&Number.isFinite(n)?100*n/total:null
  const shadeFor=(p,kind)=>kind==='progress'?(p===0?'inactive':p<25?'suggestion':p<50?'cyan':p<75?'merged':'success'):
    kind==='resource'?(p>=95?'error':p>=80?'claude':p>=60?'warning':'success'):kind
  const bar=(value,kind='resource',title='',tail='',limit=26,recent=null)=>{
    if(!Number.isFinite(value)) return line((title?title+' · ':'')+'—',{dimColor:true})
    const pct=Math.max(0,Math.min(100,value)), color=shadeFor(pct,kind)
    const suffix=' '+(Math.round(pct*10)/10).toString().replace('.',',')+' %'+tail
    const prefix=title?title+' ':''
    const size=Math.min(limit,width-prefix.length-suffix.length)
    if(size<2) return line(prefix+suffix.trim(),{color,bold:true})
    const filled=pct===100?size:pct?Math.max(1,Math.min(size-1,Math.round(pct*size/100))):0
    const dayCells=recent>0&&filled?Math.min(filled,Math.max(1,Math.round(size*recent/100))):0
    const old=filled-dayCells
    return Text({children:[prefix,...(old?[line('█'.repeat(old),{color:recent==null?color:'success'})]:[]),
      ...(dayCells?[line('█'.repeat(dayCells),{color:'cyan',bold:true})]:[]),
      ...(filled<size?[line('░'.repeat(size-filled),{dimColor:true})]:[]),line(suffix,{color,bold:true})]})
  }
  const note=text=>{
    let part=''
    for(const word of text.split(' ')){
      if(part.length+word.length+1>width&&part){out.push(line(part,{dimColor:true}));part=''}
      part+=(part?' ':'')+word
    }
    if(part)out.push(line(part,{dimColor:true}))
  }

  if (loading) out.push(line('Actualizando…',{dimColor:true}))
  if (warning) out.push(line(warning,{color:'yellow'}))
  if (alertText()) out.push(line(alertText(),attention))
  const t=totals(), current=selected(), running=agents.filter(active)
  const checksShowing=[...checks.filter(i=>i.end==null),...checks.filter(i=>i.end!=null)]
  const principalLine=()=>{out.push(line('Coordinador · sesión principal',{color:'claude',bold:true}),
    modelLine(compactModel(principal.model),effort(principal.effort),(principal.configured?' (config.)':'')))}
  const stat=i=>i.name+' · '+i.state+' · '+duration((i.end||now)-i.start)
  const roleColor=s=>/coordin/i.test(s)?'claude':/implement/i.test(s)?'success':/revis/i.test(s)?'suggestion':
    /verifi|valida/i.test(s)?'warning':/director/i.test(s)?'merged':/doc/i.test(s)?'magenta':'cyan'
  function agent(a,full) {
    const since=active(a)?' · '+duration(now-(a.start??now)):''
    const prefix=a.parent?a.parent+' › ':''
    out.push(button('agent-'+a.key,(prefix+a.key+' '+a.role+(a.task?' '+a.task:'')+since).slice(0,width),()=>{detail=detail===a.key?'':a.key;tab='agents'},{color:roleColor(a.role),bold:true}))
    out.push(modelLine(a.model,a.level))
    if (full || a.key===detail) out.push(line((statuses[a.status]||'sin confirmar')+' · '+a.source,{dimColor:true}))
    if (a.key===detail) out.push(line('Superior · '+(a.parent||'—')+' · '+(a.task||'sin tarea confirmada')),line('Salida · '+number(a.usage)+' tokens'),line('Más detalles en /tasks'))
  }
  const blocks={state:['Estado','live'],progress:['Proyecto','specs'],focus:['Especificación','specs'],
    team:['Equipo','agents'],tests:['Verificaciones','tests'],resources:['Contexto','usage'],
    balance:['Cuotas','quotas'],timer:['Sesión','sessions']}
  const homeOrder=prefs.blocks||Object.keys(blocks)
  const emptyLabel=s=>s.error||(s.empty?'Sin tareas todavía':'Sin casillas')
  const globalProgress=()=>{
    if(!t.total){out.push(line(t.label));return}
    const n=t.done+'/'+t.total, left=t.total-t.done
    const value=today?.done==null?'—':(today.estimated?'≈':'')+'+'+today.done
    const label='Hoy '+value
    const layouts=[
      [(prefs.icons===false?'':'✓ ')+n,' · '+left+' pendientes · ',label],
      [n,' · '+left+' pend. · ',label],
      [n,' · −'+left+' · ',label],
      [n,' −'+left+' ',label],
      [n,' ',label],
      ['','',label],['','',value]]
    const [done,remaining,daily]=layouts.find(parts=>parts.join('').length<=width)||['','','—']
    out.push(Text({children:[line(done,{color:'success',bold:true}),
      line(remaining,{color:'warning'}),line(daily,{color:'cyan',bold:true})]}))
    out.push(bar(ratio(t.done,t.total),'progress','','',26,ratio(today?.done||0,t.total)))
    const waiting=[...copies?.values()||[]].reduce((n,v)=>n+v,0)
    if(waiting)out.push(line('+'+waiting+' en copias',accent))
    if(remote)out.push(line('Según '+remote.name,{dimColor:true}))
  }
  if (tab==='home') {
    for(const k of homeOrder){
      const collapsed=prefs.folded?.includes(k)
      if(!blocks[k]||prefs[k]===false||k==='balance'&&!prefs.balance||
        k==='focus'&&!current||k==='tests'&&!checksShowing.length||k==='resources'&&context==null) continue
      const [name,dest]=blocks[k]
      out.push(row([button('fold-'+k,collapsed?'+':'−',async()=>{
        prefs.folded=collapsed?prefs.folded.filter(x=>x!==k):[...(prefs.folded||[]),k];await save()
      }),button('block-'+k,name.toUpperCase(),()=>go(dest),{color:colors[dest],bold:true})]))
      if(collapsed) continue
      if(k==='state'){
        const last=[...live.values()].at(-1)
        out.push(line((headline()||'Sin actividad observada')+(last?' · '+duration(now-last.start):''),alertText()?attention:last?accent:{}))
      }
      if(k==='progress') globalProgress()
      if(k==='focus'){
        out.push(line((picked?'Elegida · ':'Rama · ')+current.name,{bold:true}))
        if(current.total)out.push(bar(ratio(current.done,current.total),'progress','', ' · '+current.done+'/'+current.total))
        else out.push(line(emptyLabel(current),current.error?attention:{dimColor:true}))
        const phase=current.phases?.find(x=>x.name&&x.done<x.total)
        if(phase&&prefs.phase!==false) out.push(line('Pendiente · '+phase.name,attention),
          bar(ratio(phase.done,phase.total),'progress','',' · '+phase.done+'/'+phase.total))
      }
      if(k==='tests') for(const check of checksShowing.slice(0,2)) out.push(line(stat(check),controlStyle(check.state)))
      if(k==='team'){
        principalLine()
        if(!knownAgents) out.push(line('Agentes sin confirmar · /tasks'))
        const limit=prefs.compact?1:Math.max(1,Math.floor((rows-out.length-6)/2))
        for(const a of running.slice(0,limit)) agent(a,false)
        if (running.length>limit) out.push(line('+'+(running.length-limit)+' en Agentes'))
        if (!running.length) for (const a of [...live.values()].filter(i=>i.delegation).slice(-3))
          out.push(line(a.role+' · solicitado'),modelLine(a.model,a.level))
      }
      if(k==='resources')out.push(bar(context))
      if(k==='balance'){
        const a=quota.accounts?.find(a=>a.name===profile&&a.status==='ok')
        if(a)out.push(bar(a.five.p,'resource','5h'),bar(a.week.p,'resource','Sem'))
        else out.push(line('Sin lectura activa · abrir Cuotas',{dimColor:true}))
      }
      if(k==='timer')out.push(line(duration(now-started)+' desde la carga',{bold:true}))
    }
    out.push(button('update',loading?'Actualizando…':'Actualizar',()=>refresh($),accent))
    if(stamp)out.push(line(scanStatus+' · '+stamp,{dimColor:true}))
  } else if (tab==='specs') {
    globalProgress()
    out.push(button('update','Actualizar · '+(stamp||'tareas'),()=>refresh($),accent))
    if(stamp)out.push(line(scanStatus,{dimColor:true}))
    if(remote)note('La carpeta principal va '+remote.behind+' commits por detrás de '+remote.name+'. Se cuenta la última descarga de esa rama.')
    if(mainRoot&&mainRoot!==root)out.push(line('Cifras de la carpeta principal',{dimColor:true}))
    if(copies?.size)note('En copias: tareas marcadas en otros worktrees que todavía no se han integrado.')
    else if(hasGit&&!copies&&!loading&&specs.length)out.push(line('Copias · sin confirmar',{dimColor:true}))
    for(const [name,n] of copies||[])if(!specs.some(s=>s.name===name))out.push(line(name+' · +'+n+' solo en copias',accent))
    if(today){
      out.push(line('Base · '+today.anchor+' · '+today.source,{dimColor:true}))
      out.push(line('Reabiertas '+today.reopened+' · Nuevas '+(today.added??'—'),{dimColor:true}))
      if(today.partial)note('Día parcial. Se cuentan cambios desde la primera lectura disponible.')
      else if(today.estimated)note('≈ indica una referencia reconstruida o alejada de medianoche.')
    }else if(t.total)note('Hoy — indica que falta la referencia diaria.')
    const filters=['Todas','Pendientes','Completadas','Sin iniciar']
    const filtered=specs.filter(s=>[true,s.total>s.done,s.total>0&&s.total===s.done,s.total>0&&!s.done][prefs.taskFilter||0])
    const sorter=[null,(a,b)=>(b.done/b.total||0)-(a.done/a.total||0),(a,b)=>(b.total-b.done||0)-(a.total-a.done||0),(a,b)=>(b.modified||0)-(a.modified||0)][prefs.taskSort||0]
    if(sorter)filtered.sort(sorter)
    const detailed=prefs.taskDetail||width<30
    const size=Math.max(1,Math.min(30,Math.floor((rows-out.length-4)/(detailed?3:2))))
    const pages=Math.max(1,Math.ceil(filtered.length/size))
    page=Math.min(page,pages-1)
    out.push(cycle('taskSort',['Número','Progreso','Pendientes','Cambio reciente'],'Orden',()=>page=0),
      cycle('taskFilter',filters,'Filtro',()=>page=0),
      row([button('prev','‹',()=>page=Math.max(0,page-1)),line((page+1)+'/'+pages),
      button('next','›',()=>page=Math.min(pages-1,page+1)),
      button('task-density',prefs.taskDetail?'Detallada':'Compacta',()=>toggle('taskDetail'))]))
    for(const [i,s] of filtered.slice(page*size,(page+1)*size).entries()){
      const percent=ratio(s.done,s.total),open=detail===s.name
      const activeBranch=branch.split(' · ')[0].split('/').pop()===s.name
      out.push(button('pick-'+i,(open?'− ':'+ ')+(activeBranch?'★ ':'')+s.name,()=>{detail=open?'':s.name},
        {color:activeBranch?'claude':shadeFor(percent,'progress'),bold:true}))
      if(!s.total)out.push(line(emptyLabel(s),{dimColor:true}))
      else {
        out.push(bar(percent,'progress','',detailed?'':' · '+s.done+'/'+s.total+' · −'+(s.total-s.done)))
        if(detailed)out.push(line(s.done+'/'+s.total+' marcadas · restan '+(s.total-s.done)))
      }
      if(open){
        if(copies?.has(s.name))out.push(line('+'+copies.get(s.name)+' en copias',accent))
        if(s.error&&s.total)out.push(line(s.error,attention))
        out.push(button('choose-'+i,'Seleccionar en General',()=>{picked=s.name;tab='home'},accent))
        for(const [j,phase] of (s.phases||[]).entries()){
          const key='part-'+i+'-'+j,expanded=prefs.openPhase===s.name+'#'+j
          out.push(button(key,(expanded?'− ':'+ ')+(phase.name||'Tareas sin fase'),()=>{prefs.openPhase=expanded?'':s.name+'#'+j},accent),
            bar(ratio(phase.done,phase.total),'progress','',' · '+phase.done+'/'+phase.total))
          if(expanded)for(const task of phase.items)out.push(line((task.done?'✓ ':'○ ')+task.text,{color:task.done?'success':'text'}))
        }
      }
    }
    if(!filtered.length)out.push(line('Sin especificaciones para este filtro'))
    note('Las barras cuentan casillas marcadas. El signo − indica cuántas quedan. Una marca no confirma pruebas ni aceptación.')

  } else if (tab==='agents') {
    const past=agents.filter(a=>!active(a)),work=running.filter(a=>a.status==='running').length
    out.push(section('EQUIPO · '+running.length+' ACTIVOS'))
    if(knownAgents)out.push(line('Trabajando '+work+' · otros activos '+(running.length-work),accent),
      line('Terminados '+past.filter(a=>a.status==='completed').length+' · errores '+past.filter(a=>a.status==='failed').length,attention))
    principalLine()
    if (!knownAgents) out.push(line('Sin datos actuales · /tasks'))
    else if (!agents.length) out.push(line('Sin agentes observados'))
    out.push(cycle('teamSort',['Jerarquía','Duración','Salida','Estado','Identificador'],'Vista'),
      cycle('teamFilter',['Todos','En ejecución','En espera','Finalizados','Errores'],'Filtro'))
    const filter=prefs.teamFilter||0
    const list=running.filter(a=>!filter||filter===1&&a.status==='running'||filter===2&&a.status!=='running')
    const sorted=[...list]
    if(!prefs.teamSort){
      sorted.length=0
      const seen=new Set()
      function visit(a){
        if(seen.has(a.key))return
        seen.add(a.key);sorted.push(a)
        for(const other of list)if(other.parent===a.key)visit(other)
      }
      for(const a of list)if(!a.parent)visit(a)
      for(const a of list)visit(a)
    }else sorted.sort((a,b)=>[0,(a.start||0)-(b.start||0),(b.usage||0)-(a.usage||0),
      a.status.localeCompare(b.status),+a.key.slice(1)- +b.key.slice(1)][prefs.teamSort])
    const sum=sorted.reduce((n,a)=>n+(a.usage||0),0)
    for(const a of sorted){
      agent(a,true)
      if(sum&&a.usage!=null)out.push(bar(ratio(a.usage,sum),roleColor(a.role),'Salida'))
    }
    if(past.length&&!filter)out.push(button('history','Historial · '+past.length,()=>{detail=detail==='history'?'':'history'},accent))
    if(detail==='history'||past.some(a=>a.key===detail)||filter>=3)
      for(const a of past)if(!filter||filter===3&&a.status==='completed'||filter===4&&a.status==='failed') agent(a,true)
    out.push(button('to-usage','Comparar consumo ›',()=>go('usage'),accent))

  } else if (tab==='tests'||tab==='live') {
    const testing=tab==='tests'
    const items=testing?checksShowing:[...live.values(),...records]
    const pendingItems=items.filter(i=>i.end==null)
    const done=items.filter(i=>i.end!=null)
    const errors=done.filter(i=>i.state==='error'||i.state==='denegada')
    out.push(section(testing?'Controles detectados':'Herramientas observadas'),
      line(pendingItems.length+' en curso · '+errors.length+' errores',errors.length?attention:accent))
    if(done.length) out.push(bar(ratio(done.filter(i=>i.state==='OK').length,done.length),'success','OK'))
    const key=testing?'testFilter':'eventFilter'
    out.push(cycle(key,['Todos','En curso','Errores','Más largos'],'Mostrar'))
    const list=[items,pendingItems,errors,[...done].sort((a,b)=>(b.end-b.start)-(a.end-a.start))][prefs[key]||0]
    if(!list.length) out.push(line('Sin eventos observados',{dimColor:true}))
    for(const item of list){
      out.push(line(item.name,{bold:true,color:item.check?'cyan':'suggestion'}),
        line(item.state+' · '+duration((item.end??now)-item.start)+' · '+item.owner,controlStyle(item.state)))
      if(item.end==null&&item.check){
        const prev=done.filter(i=>i.name===item.name&&i.state==='OK')
        if(prev.length>=2)out.push(line('Media del tipo · '+duration(prev.reduce((n,i)=>n+i.end-i.start,0)/prev.length)+' ('+prev.length+')',{dimColor:true}))
      }
    }
    if(testing) note('OK indica la salida del comando. La duración media agrupa controles del mismo tipo y puede incluir suites distintas.')
} else if(tab==='stats') {
    out.push(cycle('period',['7 días','Hoy','30 días'],'Periodo',()=>loadStats($)),
      cycle('weekly',['5 horas','Semanal'],'Cuota',()=>loadStats($)),
      button('stats-refresh','Actualizar',()=>loadStats($),accent))
    if(!stats?.length) out.push(line(stats?'Sin muestras':'Historial no disponible',attention))
    for(const a of stats||[]){
      const age=Math.max(0,now/1000-a.at)
      out.push(section(a.name),bar(a.used,'resource','Uso'),
        line((a.series||[]).map(v=>v==null?'·':'▁▂▃▄▅▆▇█'[Math.min(7,Math.floor(v*8/100))]).join('')+'  '+span(age),{color:'cyan'}),
        line(a.samples+' muestras · '+a.resets+' reinicios'))
      if(a.rate==null) out.push(line(a.reason||'Datos insuficientes',attention))
      else {
        out.push(line(a.rate+' puntos/h',{color:'suggestion',bold:true}))
        if(a.reset<=now/1000||age>600) out.push(line('Última lectura antigua',attention))
        else if(a.hours!=null&&a.used<100) out.push(line(a.hours*3600<a.reset-a.at?'Hasta agotar ≈ '+span(a.hours*3600)+' desde lectura':'Se reiniciaría antes',accent))
      }
    }
    out.push(section('Cómo leer los datos'))
    note('Cada muestra es una lectura de CCAM. La curva resume hasta 16 lecturas en orden y muestra la edad de la última. Un punto indica un dato ausente.')
    note('Contamos reinicios al observar otra ventana tras vencer la anterior. Con dos lecturas separadas al menos 10 minutos en la misma ventana calculamos puntos de cuota por hora. La previsión supone un ritmo constante.')
    out.push(line('/agentforge report '+['week','today','month'][prefs.period||0],accent))
} else if(tab==='quotas') {
    const order=prefs.order||0
    const accounts=sortAccounts(quota.accounts||[],order)
    const pct=w=>w.p==null?'—':w.p+'%'
    const shade=p=>p==null?{dimColor:true}:{color:p>=95?'error':p>=80?'claude':p>=60?'warning':'success',bold:p>=80}
    const status={logged_out:'Sin sesión',expired:'Caducada',network_error:'Sin conexión',unauthorized:'Sin autorización'}
    out.push(button('sort','Orden · '+orders[order]+' ›',async()=>{prefs.order=(order+1)%orders.length;await save()}))
    if(pending||quota.busy) out.push(line(pending==='renew'?'Renovando…':'Consultando…',accent))
    if(quota.error) out.push(line('Sin datos nuevos · revisar CCAM y Python',attention))
    if(!accounts.some(a=>a.name===profile)) out.push(line('Perfil activo sin identificar',{dimColor:true}))
    const meter=(tag,w,size)=>{
      const used=w.p
      if(prefs.free&&used!=null) w={...w,p:100-used}
      const label=tag+' '
      if(w.p==null) return [line(label+'—'.padEnd(size+5),{dimColor:true})]
      const units=w.p===0?0:w.p===100?size*8:Math.min(size*8-1,Math.max(1,Math.round(w.p*size*8/100)))
      const filled='█'.repeat(Math.floor(units/8))+(' ▏▎▍▌▋▊▉'[units%8].trim())
      const rest='░'.repeat(size-filled.length)
      return [line(label,{bold:true}),...(filled?[line(filled,shade(used))]:[]),
        ...(rest?[line(rest,{dimColor:true})]:[]),line(' '+pct(w).padStart(4),shade(used))]
    }
    const bars=a=>{
      if(width>=30) {
        const n=Math.min(16,Math.floor((width-20)/2))
        out.push(Text({children:[...meter('5h',a.five,n),'  ',...meter('Sem',a.week,n)]}))
      } else {
        for(const [tag,w] of [['5h',a.five],['Sem',a.week]])
          out.push(Text({children:meter(tag,w,Math.max(1,width-9))}))
      }
    }
    out.push(cycle('free',['Consumo','Disponible'],'5 horas y semanal'))
    for(const [i,a] of accounts.entries()) {
      const current=a.name===profile, open=expand?expand===a.name:current
      const ok=a.status==='ok', age=a.at?now/1000-a.at:null
      const suffix=ok?'':' · '+(status[a.status]||'Sin datos')
      const prefix=current?'★ ':open?'− ':'+ '
      out.push(button('account-'+i,prefix+a.name.slice(0,Math.max(3,width-suffix.length-4))+suffix,
        ()=>{expand=open?' ':a.name},current?accent:ok?{bold:true}:{dimColor:true}))
      if(ok) bars(a)
      if(!open) continue
      out.push(line((current?'Activa · ':'')+(age==null?'Edad desconocida':(age>90?'Antiguos · ':'Datos · ')+span(age)),age>90?attention:{dimColor:true}))
      if(!ok) {
        if(a.five.p==null&&a.week.p==null) continue
        out.push(line('Última lectura conocida',attention))
        bars(a)
      }
      for(const [name,w] of [['5h',a.five],['Sem',a.week],...a.models.map(m=>[m.name,m])]) {
        const model=w!==a.five&&w!==a.week
        if(model) out.push(Text({children:meter(name.slice(0,Math.max(3,width-17)),w,Math.min(10,Math.max(1,width-10)))}))
        const left=w.reset-now/1000
        out.push(line((model?'':name+' ')+(!w.reset?'Reinicio desconocido':left<=0?'Reinicio pendiente de confirmar':
          '↻ '+span(left)+' · '+w.local),left>0&&left<=900?attention:{dimColor:true}))
      }
    }
    if(!pending&&!quota.busy) {
      out.push(button('retry','Actualizar / reintentar',()=>fetchQuota($,'retry')))
      if(confirmUntil>now) out.push(line('Todas las sesiones compatibles',attention),
        button('confirm-renew','Confirmar renovación global',()=>{confirmUntil=0;fetchQuota($,'renew')}),
        button('cancel-renew','Cancelar',()=>{confirmUntil=0}))
      else if(accounts.some(a=>a.status!=='ok')) out.push(button('renew','Renovar sesiones…',()=>{confirmUntil=now+30000}))
    }
  } else if (tab==='usage') {
    out.push(section('EFICIENCIA · DESDE LA CARGA'))
    out.push(bar(context,'resource','Contexto'))
    if(lost)out.push(line('Eventos perdidos · '+lost,attention))
    const metrics=['output','input','cache','written','time']
    const data=[...samples.entries()].map(([key,x])=>{
      const id=key==='main'?'Coordinador':idMap.get(key)||'Subagente'
      return {id,x,agent:agents.find(a=>a.key===id)}
    })
    if(!data.length)out.push(line('Sin peticiones medidas',{dimColor:true}))
    else {
      const total=Object.fromEntries(metrics.map(k=>[k,data.reduce((v,r)=>v+r.x[k],0)]))
      const names=['Salida','Entrada nueva','Lectura caché','Escritura caché','Duración de peticiones']
      const k=metrics[prefs.metric||0]
      const summary=x=>out.push(line('Entrada '+number(x.input)+' · salida '+number(x.output),accent),
        line('Lectura caché · '+number(x.cache),{color:'success'}),
        line('Escritura caché · '+number(x.written),{color:'merged'}))
      summary(total)
      out.push(bar(ratio(total.cache,total.input+total.cache+total.written),'success','Reutilización'))
      out.push(cycle('metric',names,'Comparar'),cycle('usageSort',['Consumo','Identificador','Duración'],'Orden'))
      data.sort((a,b)=>prefs.usageSort===1?a.id.localeCompare(b.id):prefs.usageSort===2?b.x.time-a.x.time:b.x[k]-a.x[k])
      for(const [i,{id,x,agent:a}] of data.entries()){
        const hue=roleColor(a?.role||id)
        out.push(button('usage-'+i,(detail===id?'− ':'+ ')+id+(a?' · '+a.role+' · '+(statuses[a.status]||'—'):''),
          ()=>{detail=detail===id?'':id},{color:hue,bold:true}))
        out.push(bar(ratio(x[k],total[k]),hue,'',' · '+(k==='time'?duration(x.time):number(x[k]))))
        if(detail===id){
          out.push(modelLine(x.model,x.level),line(x.calls+' peticiones · '+duration(x.time)))
          summary(x)
        }
      }
      note('Porcentaje del total observado para la métrica elegida. Las duraciones pueden solaparse.')
    }

  } else if(tab==='resources'){
    if(projectInfo){
      const registered=projectInfo.state==='active'
      out.push(section(clean(projectInfo.label)+(projectInfo.worktree?' · worktree':'')))
      out.push(line(registered?'Registrado · observación':'Sin registrar',registered?{color:'success'}:attention))
      note(projectInfo.tech.join(' · ')||'Tecnología sin identificar')
      note('Arnés · '+(projectInfo.harness.length?'detectado':'sin indicios')+' · '+(projectInfo.harness.includes('.local/arnes/ejecuciones-v2.csv')?'CSV de Cargo disponible':'sin CSV de Cargo'))
      if(registered)out.push(line(projectInfo.events?'Registro de eventos activo':'Registro de eventos pausado',{dimColor:true}))
      else if(projectInfo.state!=='excluded')out.push(button('register-project','Registrar este proyecto',()=>inspectProject($,'init'),accent))
    }
    out.push(section('Equipo · todos los proyectos'),button('read-machine','Actualizar lectura',async()=>{await inspectProject($);await resources($)},accent))
    if(machine){
      const age=Math.max(0,now/1000-machine.at)
      out.push(line((age>30?'Antigua · ':'Hace ')+span(age),age>30?attention:accent),
        bar(machine.cpu,'resource','CPU'),bar(machine.ram,'resource','RAM'),
        line('Disco · '+(machine.io??'—')+' MiB/s'),
        line('Cargo '+machine.cargo+' · rustc '+machine.rust,accent),
        section('Observador'),line(machine.mb+' MiB · CPU '+machine.own+' %'))
      if(age<=30&&machine.cpu>=90) note('Carga alta. Comprueba los controles en curso antes de iniciar otro trabajo pesado.')
    }else note('Sin muestras. Inicia el observador desde AgentForge.')
    out.push(line('http://127.0.0.1:18743',accent))
  } else if(tab==='knowledge'){
    out.push(section('Índice local'),button('read-cards','Actualizar fichas',()=>loadCards($),accent))
    note('Coincidencia por nombre de carpeta. Solo se muestran identificadores, estado y número de referencias.')
    if(!cards) note('Índice no disponible. Ejecuta python agentforge.py index desde AgentForge.')
    else if(!cards.length)note('Sin fichas para este nombre de proyecto.')
    else {
      out.push(cycle('accepted',['Todos','Aprobados'],'Mostrar'))
      for(const c of cards.slice(0,50)){
        if(prefs.accepted&&c.state!=='aprobado')continue
        out.push(line(clean(c.id)+' v'+c.version,{bold:true}),
          line(clean(c.state)+' · '+c.evidence+' referencias',{color:c.state==='aprobado'?'success':'suggestion'}))
      }
      if(cards.length>50)note('Vista limitada a las primeras 50 fichas.')
    }
  } else if (tab==='sessions') {
    out.push(section('Sesión local'),bar(context,'resource','Contexto'),line('Esta sesión · '+duration(now-started)),line('Perfil · '+(profile||'sin CCAM')))
    if (prefs.share!=='shared') out.push(line('Privada · activar en Ajustes'))
    else {
      out.push(line('Otras señales recientes · '+peers.length))
      out.push(cycle('peerOrder',['Reciente','Proyecto','Cuenta','Estado'],'Orden'))
      const field=['','project','profile','state'][prefs.peerOrder||0]
      for(const p of [...peers].sort((a,b)=>field?String(a[field]).localeCompare(String(b[field])):b.at-a.at))
        out.push(section(p.project+' · '+(p.profile||'local')),line(p.state+' · agentes '+p.agents,p.state==='atención'?attention:accent),line('Hace '+duration(now-p.at),{dimColor:true}))
      note('Señales compartidas durante los últimos 20 segundos en este almacén local.')
    }
  } else if (tab==='alerts') {
    const failed=checks.filter(c=>c.state==='error')
    const threshold=[80,90,95,101][prefs.threshold||0]
    out.push(cycle('threshold',['80 %','90 %','95 %','Desactivado'],'Aviso de contexto'))
    if(context>=threshold) out.push(section('Contexto alto','warning'),bar(context))
    if (!failed.length&&!warning&&!alertText()&&!(context>=threshold)) out.push(line('Sin alertas observadas',{color:'success'}))
    if(failed.length)out.push(section('Errores registrados'),button('review-tests','Ver controles',()=>go('tests'),accent))
    for(const c of failed) out.push(line(stat(c),controlStyle(c.state)),line('Hace '+duration(now-c.end),{dimColor:true}))
    note('Un error anterior puede seguir aquí tras un reintento correcto.')
  } else if (tab==='config') {
    for(const [key,title,def] of [['team','Equipo',true],['progress','Progreso',true],['tests','Controles',true],['compact','Vista compacta',false],['band','Banda de actividad',true],['remember','Recordar pestaña',false]]) {
      const val=prefs[key]??def
      out.push(button('pref-'+key,(val?'[x] ':'[ ] ')+title,async()=>{prefs[key]=!val;await save()}))
    }
    if(!profile&&prefs.scope===2)prefs.scope=1
    const slot='appearance:'+(['global',projectKey,profile?'profile:'+profile:projectKey][prefs.scope||0])
    const visual=['theme','colors','icons','bold','rules','singleRow','orderTabs','hidden','blocks','pin','compact','helpMode']
    const capture=()=>Object.fromEntries(visual.filter(k=>prefs[k]!=null).map(k=>[k,prefs[k]]))
    const apply=async view=>{
      if(!view){warning='Sin diseño guardado';return}
      await $.store.set('undo:'+projectKey,capture())
      for(const k of visual) if(view[k]!=null)prefs[k]=view[k];else delete prefs[k]
      if(warning==='Sin diseño guardado')warning=''
      await save()
    }
    out.push(section('Diseños locales'),cycle('scope',profile?['General','Proyecto','Cuenta']:['General','Proyecto'],'Guardar o leer en'),
      button('save-view','Guardar diseño',()=>$.store.set(slot,capture()),accent),
      button('apply-view','Aplicar guardado',async()=>apply(await $.store.get(slot)),accent),
      button('default-view','Restaurar diseño inicial',()=>apply({})),
      button('undo-view','Deshacer restauración o carga',async()=>apply(await $.store.get('undo:'+projectKey))),
      section('Diagnóstico'),line(width+' columnas · '+specs.length+' carpetas'),line('CCAM · '+(profile||'sin identificar')),
      line('Datos de agentes · '+(knownAgents?'disponibles':'sin confirmar')))
    out.push(section('Apariencia'),cycle('theme',themes,'Tema'))
    for(const [key,title,def] of [['colors','Color',true],['bold','Negritas',true],['icons','Iconos',true],['rules','Separadores',true],['singleRow','Menú compacto',false]]){
      const on=prefs[key]??def
      out.push(button('look-'+key,(on?'[x] ':'[ ] ')+title,async()=>{prefs[key]=!on;await save()}))
    }
    out.push(button('edit-tabs','Organizar pestañas',()=>toggle('editTabs'),accent))
    if(prefs.editTabs) for(const key of order.filter(k=>k!=='config')){
      const hidden=prefs.hidden||[]
      out.push(row([button('show-'+key,(hidden.includes(key)?'[ ] ':'[x] ')+titles[key],async()=>{
        prefs.hidden=hidden.includes(key)?hidden.filter(x=>x!==key):[...hidden,key];await save()
      },{color:colors[key]}),button('up-'+key,'↑',async()=>{
        const i=order.indexOf(key)
        if(i>0){[order[i],order[i-1]]=[order[i-1],order[i]];prefs.pin=null;prefs.orderTabs=order;await save()}
      })]))
    }
    out.push(button('edit-home','Organizar General',()=>toggle('editHome'),accent))
    if(prefs.editHome){
      for(const k of homeOrder)out.push(row([button('visible-'+k,((prefs[k]??(k!=='balance'))?'[x] ':'[ ] ')+blocks[k][0],async()=>{
        prefs[k]=!(prefs[k]??(k!=='balance'));await save()
      }),button('lift-'+k,'↑',async()=>{
        const list=[...homeOrder],i=list.indexOf(k)
        if(i>0){list.splice(i,1);list.splice(i-1,0,k);prefs.blocks=list;await save()}
      })]))
    }
    const pins=['agents','specs','tests','sessions','quotas','stats','usage','live','alerts']
    out.push(button('pin','Acceso · '+titles[prefs.pin||'agents']+' ›',async()=>{
      prefs.pin=pins[(pins.indexOf(prefs.pin||'agents')+1)%pins.length]
      await save()
    }))
    out.push(button('privacy',prefs.share==='shared'?'Compartido · pasar a privado':'Privado · compartir estado',async()=>{
      prefs.share=prefs.share==='shared'?'private':'shared'
      peers=[];lastSync=0
      if (prefs.share!=='shared' && identity) await $.store.delete(identity)
      await save()
    }),line('Comparte proyecto y perfil,'),line('estado y número de agentes.'))
  } else {
    for(const k of visibleTabs.filter(k=>!main.includes(k))) out.push(nav(k))
  }
  const tips={
    home:'Verde indica marcas previas y cian las de hoy. ≈ indica estimación y — falta de datos. Consulta la base en Tareas. Las marcas no acreditan verificaciones.',
    specs:'La barra cuenta las casillas de specs/*/tasks.md en la carpeta principal, o en su rama remota si solo le falta actualizarse. Pulsa una carpeta para consultar sus fases.',
    agents:'El rol puede deducirse de la descripción. Un esfuerzo sin confirmar indica que falta una señal del proveedor.',
    usage:'Contexto mide la ventana actual. Reutilización divide lecturas de caché entre entrada nueva, lectura y escritura. Ninguna barra mide ahorro económico.',
    live:'Se conservan hasta 60 herramientas finalizadas desde la carga. Los tiempos pueden solaparse.',
    tests:'Se reconocen comandos de prueba y compilación. Un proceso activo puede estar esperando. El panel no conoce el foco de sus ventanas.',
    quotas:'La estrella señala el perfil activo. Disponible es el complemento del consumo. El color avisa según el uso. Una raya indica que falta el dato.',
    stats:'Las muestras pertenecen a la cuenta completa. Un reinicio observado no equivale a agotar la cuota.',
    sessions:'Compartir es opcional. Otras configuraciones de Claude pueden utilizar almacenes diferentes.',
    alerts:'El contador reúne errores recientes, avisos de contexto y solicitudes de intervención.',
    config:'Guardar copia la apariencia al ámbito elegido. Aplicar la recupera en este proyecto. La privacidad se configura por separado.',
    resources:'El alta registra la raíz común y no modifica archivos del proyecto. Actualiza bajo demanda. Los procesos de Cargo incluyen pruebas. El tráfico de disco no mide saturación.',
    knowledge:'Esta vista consulta el índice de AgentForge. Las fichas se revisan fuera del panel.'
  }
  if(tab==='config')out.push(cycle('helpMode',['Automática','Abierta','Plegada'],'Ayuda',()=>{for(const k of Object.keys(tips))delete prefs['hint-'+k]}))
  if(tips[tab]){
    const show=prefs['hint-'+tab]??(prefs.helpMode===1||(!prefs.helpMode&&rows>out.length+6))
    out.push(button('tip',show?'− Ocultar ayuda':'+ Ayuda',async()=>{prefs['hint-'+tab]=!show;await save()},accent))
    if(show)note(tips[tab])
  }
  return Box({flexDirection:'column',children:out})
}

export function register(on) {
  on('session.start',async ($,e,next)=>{
    if (e.isInteractive && e.surface==='terminal') {
      await stopMonitor($); timer?.cancel(); timer=undefined; generation++; loading=false
      scanStatus='';mainRoot='';copies=null;remote=null;remoteCache=null;hasGit=false
      today=null;stamp='';lastSnapshot='';checkedAt=0
      projectInfo=null; root=''; projectKey=''; enabled=false; live.clear(); specs=[]; checks=[]
      branch=''; warning=''; tab='home'; page=0
      try {
        await $.command.register({name:id,description:'Abrir el panel de AgentForge',argumentHint:optionHint})
        root=await locate($,e.cwd)
        projectKey='project:'+root
        const pref=await $.store.get(projectKey)
        if (pref!==false) {
          auto=await $.fs.exists(root+'/.specify') || await $.fs.exists(root+'/specs')
          if(auto||pref===true||await $.fs.exists(root+'/.git'))await inspectProject($)
          enabled=projectInfo?.state!=='excluded'&&(auto || pref===true || projectInfo?.state==='active')
          if (enabled) {
            await $.ui.open({id,title:'AgentForge 2.6.1',columns:46,closeOnEscape:true})
            prefs=await $.store.get('view:'+projectKey)||{}
            if (prefs.remember && titles[prefs.open]) tab=prefs.open
            if(tab==='resources') await resources($)
            if(tab==='knowledge') await loadCards($)
            if(tab==='stats') await loadStats($)
            if(tab==='quotas') fetchQuota($,'cache')
            schedule($)
            await startMonitor($)
          }
        }
      } catch { warning='Inicio parcial · /agentforge refresh' }
    }
    return next(e)
  })
  on('prompt.autocomplete',{text:/^\/agentforge(?: +[a-z]*)?$/i},async ($,e,next)=>{
    const original=await next(e)
    if (e.cursor!==e.text.length) return original
    const base=e.start===0 && e.token==='/agentforge'
    if (!base && !/^\/agentforge +$/.test(e.text.slice(0,e.start))) return original
    const prefix=base?'':e.token.toLowerCase()
    const rows=options.filter(([name])=>name.startsWith(prefix) && name!==prefix)
      .map(([name,description])=>({text:base?'/agentforge '+name:name,label:'/agentforge '+name,description}))
    return {suggestions:[...original.suggestions,...rows]}
  })
  on('command.run',{command:'agentforge'},async ($,e)=>{
    const arg=(e.args||'').trim().toLowerCase()
    if (!root || !projectKey) return {text:'AgentForge no pudo identificar el proyecto.'}
    confirmUntil=0
    if (arg==='off') {
      await $.store.set(projectKey,false)
      timer?.cancel(); timer=undefined; loading=false; enabled=false; await stopMonitor($);generation++; live.clear(); specs=[]; checks=[]
      await $.ui.close({id})
      return {text:'AgentForge desactivado aquí. Para volver: /agentforge on'}
    }
    if(/^report( (today|week|month))?$/.test(arg)) {
      try {
        await flush($)
        const r=await backend($,'report',{period:arg.split(' ')[1]||'week'})
        return {text:'Informe local · '+r.path+'\\index.html'}
      } catch {return {text:'Error al generar informe · revisar Python y permisos locales'}}
    }
    if (!enabled) await inspectProject($)
    if(projectInfo?.state==='excluded')return {text:'Proyecto excluido. Para reactivarlo usa agentforge projects enable en su carpeta.'}
    if (arg==='on') await $.store.set(projectKey,true)
    else if (arg && arg!=='refresh' && arg!=='config' && arg!=='quotas' && arg!=='stats') return {text:'/agentforge · quotas · stats · report · refresh · config · off · on'}
    else if (!enabled && await $.store.get(projectKey)===false) return {text:'Desactivado. Usa /agentforge on'}
    if (!enabled) {
      enabled=true
      prefs=await $.store.get('view:'+projectKey)||{}
      await startMonitor($)
    } else await sample($)
    if(arg==='stats') await loadStats($)
    if (arg==='config'||arg==='quotas'||arg==='stats') tab=arg
    else if (!arg) tab='home'
    try { await refresh($) } catch { warning='Lectura incompleta' }
    const placed=await $.ui.open({id,title:'AgentForge 2.6.1',columns:46,focus:true,closeOnEscape:true})
    visible=!!placed?.isPlaced
    if(visible&&tab==='quotas') fetchQuota($,'cache')
    return placed?.isPlaced?{}:{text:totals().label}
  })
  on('ui.close',async ($,e,next)=>{if(e.id===id){visible=false;confirmUntil=0}return next(e)})
  on('session.stop',async ($,e,next)=>{
    enabled=false
    timer?.cancel()
    await stopMonitor($)
    return next(e)
  })
  on('session.state',async ($,e,next)=>{
    if(enabled){cpuState=e.status;redraw($)}
    return next(e)
  })
  on('turn.step',async function* ($,e,next){
    const token=epoch
    if (enabled&&!e.agentId) principal={model:e.model,effort:e.effort}
    const begin=enabled?await $.clock.now():0
    const result=yield* next(e)
    if (enabled && token===epoch && result?.usage) {
      const k=e.agentId||'main', u=result.usage
      if(e.agentId&&!idMap.has(k))idMap.set(k,'A'+(idMap.size+1))
      const x=samples.get(k)||{input:0,output:0,cache:0,written:0,time:0,calls:0}
      const finish=await $.clock.now()
      x.time+=Math.max(0,finish-begin);x.calls++;x.model=compactModel(u.model||e.model);x.level=effort(e.effort)
      x.input+=u.input_tokens||0;x.output+=u.output_tokens||0;x.cache+=u.cache_read_input_tokens||0;x.written+=u.cache_creation_input_tokens||0
      samples.set(k,x)
      const agent=agents.find(a=>a.key===idMap.get(k))
      measure('turn',begin,finish,{agent:e.agentId?idMap.get(k)||'—':'principal',
        role:e.agentId?agent?.role||'Agente':'Coordinador',model:compactModel(u.model||e.model),
        effort:effort(e.effort),input:u.input_tokens,output:u.output_tokens,
        cache:u.cache_read_input_tokens,written:u.cache_creation_input_tokens})
      if (!e.agentId && u.model) principal.model=u.model
      redraw($)
    }
    return result
  })
  on('session.measure',async ($,e,next)=>{
    if (enabled) context=e.context?.percent
    return next(e)
  })
  on('tool.call',async ($,e,next)=>{
    if (!enabled) return next(e)
    const key=++serial,token=epoch
    const name=clean(e.tool), label=['Bash','PowerShell'].includes(name)?kind(String(e.command||'')):''
    const item={name:label||describe(e),state:'en curso',check:!!label,start:await $.clock.now(),
      owner:e.agentId?idMap.get(e.agentId)||'Subagente':'Principal',question:name==='AskUserQuestion',delegation:name==='Agent'||name==='Task'}
    if(item.delegation) Object.assign(item,{role:role(e.subagent_type),model:compactModel(e.model),level:effort(e.effort)})
    if(label) checks.unshift(item)
    live.set(key,item)
    redraw($)
    let result
    try {
      result=await next(e)
      return result
    } finally {
      live.delete(key)
      if (enabled && token===epoch) {
        try {
          item.end=await $.clock.now()
          item.state=!result?'interrumpida':result.deny?'denegada':result.isError?'error':
            e.run_in_background?'segundo plano · sin confirmar':'OK'
          if(item.state==='OK' && ['Read','SendMessage','Agent','Task'].includes(name))measureContext(e,item,result)
          if(item.check) measure('check',item.start,item.end,{check:item.name,state:item.state})
          records.unshift(item);records=records.slice(0,60)
          checks=checks.filter((x,i)=>!x.end||i<40)
          if (['Write','Edit','MultiEdit','Bash','PowerShell'].includes(name) &&
              /tasks\.md|git\s+(switch|checkout|pull|merge)/i.test(String(e.file_path||e.command||''))) schedule($)
          redraw($)
        } catch {}
      }
    }
  })
  on('ui.render',{component:'AbovePrompt'},async ($,e,next)=>{
    const status=headline()
    if (!enabled||prefs.band===false||!status) return next(e)
    const {Text}=$.ui.resolve(e)
    return Text({children:[('AF · '+status+(knownAgents?' · agentes '+agents.filter(active).length:'')).slice(0,e.props.bodyColumns||70)]})
  })
  on('ui.render',{component:'Pane'},async ($,e,next)=>{
    if (e.requestId!==id || !enabled) return next(e)
    visible=true
    return draw($,e)
  })
}
