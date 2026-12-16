// Solo observación. Nunca guardar argumentos, mensajes, rutas de herramientas o salidas.
const id = 'agentforge'
const options = [
  ['refresh', 'Actualizar rama y tareas'],
  ['config', 'Abrir los ajustes del panel'],
  ['on', 'Activar en este proyecto'],
  ['off', 'Desactivar en este proyecto']
]
const optionHint = '[' + options.map(([name])=>name).join(' | ') + ']'

let root = '', projectKey = '', enabled = false, auto = false
let branch = '', specs = [], warning = '', page = 0, tab = 'home', generation = 0
let timer, loading = false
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

async function refresh($) {
  const token=++generation
  let nextBranch='', notice='', list=[]
  if (await $.fs.exists(root+'/.git')) {
    try {
      const git=await $.process.run(['git','--no-optional-locks','-C',root,'rev-parse',
        '--abbrev-ref','HEAD','--path-format=absolute','--git-dir','--git-common-dir'],{timeoutMs:3000})
      const [name,dir,common]=git.stdout.trim().split(/\r?\n/)
      if (!git.exitCode && name && common)
        nextBranch=clean(name)+(dir!==common?' · worktree':'')
    } catch {}
    if (!nextBranch) nextBranch='Rama sin confirmar'
  }
  try {
    const path=root+'/specs'
    if (await $.fs.exists(path)) {
      const entries=await $.fs.list(root)
      if (entries.some(i=>i.name==='specs' && i.isLink)) throw Error('link')
      const folders=(await $.fs.list(path)).filter(i=>!i.isLink && i.kind!=='file' &&
        !i.name.startsWith('.') && !/[\\/]/.test(i.name)).sort((a,b)=>a.name.localeCompare(b.name))
      if (folders.length>200) notice='Vista parcial · primeras 200 carpetas'
      for (let i=0;i<Math.min(folders.length,200);i+=5) {
        if (token!==generation || !enabled) return
        list.push(...await Promise.all(folders.slice(i,Math.min(i+5,200)).map(async item=>{
          const name=clean(item.name), dir=path+'/'+item.name
          try {
            const file=(await $.fs.list(dir)).find(f=>f.name==='tasks.md')
            if (!file || file.isLink) return {name,error:'sin tasks.md local'}
            if (file.size>2*1024*1024) return {name,error:'supera 2 MiB'}
            const body=await $.fs.read(dir+'/tasks.md')
            return {name,...count(body),phases:phases(body)}
          } catch { return {name,error:'sin lectura'} }
        })))
      }
    }
  } catch { notice='No se pudo leer specs' }
  if (token!==generation || !enabled) return
  specs=list
  branch=nextBranch
  warning=notice || (list.some(i=>i.error) ? 'Recuento parcial · ver Tareas' : '')
  page=0
  redraw($)
}

function schedule($) {
  timer?.cancel()
  loading=true
  timer=$.clock.after(100, async ()=>{
    timer=undefined
    if (!enabled) return
    try { await refresh($) } catch { warning='Lectura incompleta' }
    finally { loading=false; redraw($) }
  })
}

function redraw($) {
  try { $.ui.invalidate('ui.render') } catch {}
}
function totals() {
  const done=specs.reduce((n,r)=>n+(r.done||0),0)
  const total=specs.reduce((n,r)=>n+(r.total||0),0)
  return {done,total,label:total?done+'/'+total+' marcadas · '+(total-done)+' por hacer':'Sin casillas visibles'}
}
let knownAgents=false, agents=[], profile='', started=0, now=0, tick, polling=false, principal={}, cpuState='idle'
let context=null, records=[], picked='', detail='', prefs={}, peers=[], identity='', lastSync=0
let idMap=new Map(), samples=new Map(), epoch=0
const titles={home:'General',agents:'Agentes',specs:'Tareas',tests:'Tests',sessions:'Sesiones',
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
    if (sections.at(-1)?.name!==name) sections.push({name,total:0,done:0})
    const part=sections.at(-1)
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
    if (turns%5===0 || (turns%2===0 && (live.size||agents.some(active)))) await sample($)
    else if (live.size||agents.some(active)) redraw($)
  })
}
async function stopMonitor($) {
  epoch++; tick?.cancel();tick=undefined
  if (identity && prefs.share==='shared') try {await $.store.delete(identity)} catch {}
  knownAgents=false;agents=[];peers=[];records=[];profile='';principal={};context=null;identity='';picked='';detail=''
  prefs={};samples.clear();idMap.clear();cpuState='idle';started=0;lastSync=0
}
function draw($,e) {
  const {Box,Text,Button}=$.ui.resolve(e)
  const width=Math.max(8,e.props.bodyColumns || 36)
  const rows=e.props.bodyRows || e.props.scroll?.bodyRows || 22
  const size=Math.max(1,Math.min(15,Math.floor((rows-7)/2)))
  const pages=Math.max(1,Math.ceil(specs.length/size))
  page=Math.min(page,pages-1)
  const line=(str,props={})=>Text({...props,children:[str.length>width?str.slice(0,width-1)+'…':str]})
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
    tab=key;detail=''
    if (prefs.remember && !['more','config'].includes(key)) {prefs.open=key;await save()}
    if (key==='sessions'||key==='agents') {lastSync=0;await sample($)}
  }
  const counters={agents:agents.filter(active).length,tests:checks.filter(c=>c.end==null).length,
    alerts:checks.filter(c=>c.state==='error').length+Number(!!alertText())}
  const label=k=>titles[k]+(counters[k]?' '+counters[k]:'')
  const nav=k=>button(k,(k===tab?'•':'')+label(k),()=>go(k),k===tab?accent:undefined)
  const order=[...new Set(['home',prefs.pin,'agents','specs','tests','live','sessions','usage','alerts'])].filter(k=>titles[k])
  const main=[]
  let room=width-5
  for (const k of order) {
    if (room<label(k).length+2) break
    main.push(k); room-=label(k).length+2
  }
  main.push('more')
  const badge=profile?' · '+profile:''
  const out=[line((root.split('/').pop()||'AgentForge')+badge,accent)]
  if (branch) out.push(line(branch,{dimColor:true}))
  out.push(row(main.map(nav)))
  if (!main.includes(tab)) out.push(line(titles[tab],{bold:true}))
  if (loading) out.push(line('Actualizando…',{dimColor:true}))
  if (warning) out.push(line(warning,{color:'yellow'}))
  if (alertText()) out.push(line(alertText(),attention))
  const t=totals(), current=selected(), running=agents.filter(active)
  const checksShowing=[...checks.filter(i=>i.end==null),...checks.filter(i=>i.end!=null)]
  const principalLine=()=>{out.push(line('Coordinador · sesión principal',{color:'claude',bold:true}),
    modelLine(compactModel(principal.model),effort(principal.effort),(principal.configured?' (config.)':'')))}
  const stat=i=>i.name+' · '+i.state+' · '+duration((i.end||now)-i.start)
  function agent(a,full) {
    const since=active(a)?' · '+duration(now-(a.start??now)):''
    const prefix=a.parent?a.parent+' › ':''
    out.push(button('agent-'+a.key,(prefix+a.key+' '+a.role+(a.task?' '+a.task:'')+since).slice(0,width),()=>{detail=detail===a.key?'':a.key;tab='agents'},a.status==='running'?accent:active(a)?attention:undefined))
    out.push(modelLine(a.model,a.level))
    if (full || a.key===detail) out.push(line((statuses[a.status]||'sin confirmar')+' · '+a.source,{dimColor:true}))
    if (a.key===detail) out.push(line('Salida · '+number(a.usage)+' tokens'),line('Más detalles en /tasks'))
  }
  if (tab==='home') {
    if (current) {
      out.push(line((picked?'Elegida · ':'Rama · ')+current.name,{bold:true}),line(current.error||current.done+'/'+current.total+' marcadas',current.error?attention:accent))
      const phase=current.phases?.find(x=>x.name&&x.done<x.total)
      if (phase) out.push(line('Pendiente · '+phase.name,attention),line(phase.done+'/'+phase.total+' en esa fase'))
    }
    if (prefs.progress!==false) {
      out.push(line(t.label))
      if (t.total) {
        const n=Math.max(4,Math.min(width-9,30)), f=t.done/t.total, fill=Math.floor(n*f)
        out.push(Text({children:[
          Text({color:'suggestion',children:['█'.repeat(fill)]}),
          Text({dimColor:true,children:['░'.repeat(n-fill)]}),
          Text({bold:true,children:[' '+(Math.floor(f*1000)/10).toFixed(1).replace('.',',')+' %']})
        ]}))
      }
    }
    if (checksShowing.length && prefs.tests!==false) {
      out.push(line(checksShowing[0].end!=null?'Último control':'Comprobando',{bold:true}))
      for (const check of checksShowing.slice(0,2)) out.push(line(stat(check),controlStyle(check.state)))
    }
    if (prefs.team!==false) {
      principalLine()
      if(!knownAgents) out.push(line('Agentes sin confirmar · /tasks'))
      const limit=prefs.compact?1:Math.max(1,Math.floor((rows-out.length-2)/2))
      for(const a of running.slice(0,limit)) agent(a,false)
      if (running.length>limit) out.push(line('+'+(running.length-limit)+' en Agentes'))
      if (!running.length) for (const a of [...live.values()].filter(i=>i.delegation).slice(-3))
        out.push(line(a.role+' · solicitado'),modelLine(a.model,a.level))
    }
    if (live.size && !alertText() && ![...live.values()].some(i=>i.check)) out.push(line('Ahora · '+headline(),accent))
    out.push(button('update','Actualizar',()=>refresh($)))
  } else if (tab==='specs') {
    out.push(row([button('prev','‹',()=>page=Math.max(0,page-1)),line((page+1)+'/'+pages),
      button('next','›',()=>page=Math.min(pages-1,page+1))]))
    for (const [i,s] of specs.slice(page*size,(page+1)*size).entries()) {
      out.push(button('pick-'+i,(s===current?'• ':'')+s.name.slice(0,width-2),()=>{picked=s.name;tab='home'}),
        line(s.error || (s.total?s.done+'/'+s.total+' · restan '+(s.total-s.done):'Sin casillas'),{dimColor:true}))
    }
    if (!specs.length) out.push(line('Sin especificaciones'))
  } else if (tab==='agents') {
    principalLine()
    if (!knownAgents) out.push(line('Sin datos actuales · /tasks'))
    else if (!agents.length) out.push(line('Sin agentes observados'))
    for(const a of running) agent(a,true)
    const past=agents.filter(a=>!active(a))
    if (past.length) out.push(button('history','Historial · '+past.length,()=>{detail=detail==='history'?'':'history'}))
    if (detail==='history'||past.some(a=>a.key===detail)) for(const a of past) agent(a,true)
  } else if (tab==='tests'||tab==='live') {
    const items=tab==='tests'?checksShowing:[...live.values(),...records]
    if (!items.length) out.push(line('Sin eventos observados'))
    for(const item of items) out.push(line(item.name,{bold:true}),line(item.state+' · '+duration((item.end||now)-item.start),controlStyle(item.state)))
    if (tab==='tests') out.push(line('OK indica salida del comando'),line('Foco y bloqueo sin confirmar'))
  } else if (tab==='usage') {
    out.push(line('Peticiones desde la carga',{bold:true}))
    if (context!=null) out.push(line('Contexto · '+context+' %'))
    if (!samples.size) out.push(line('Sin consumo observado'))
    for (const [key,x] of samples) {
      out.push(line(key==='main'?'Coordinador':idMap.get(key)||'Subagente',{bold:true}),
        line('Entrada '+number(x.input)+' · salida '+number(x.output)),line('Lectura caché '+number(x.cache)),line('Escritura caché '+number(x.written)))
    }
  } else if (tab==='sessions') {
    out.push(line('Esta sesión · '+duration(now-started)),line('Perfil · '+(profile||'sin CCAM')))
    if (prefs.share!=='shared') out.push(line('Privada · activar en Ajustes'))
    else {
      out.push(line('Otras señales recientes · '+peers.length))
      for (const p of peers) out.push(line(p.project+' · '+(p.profile||'local')),line(p.state+' · agentes '+p.agents))
    }
  } else if (tab==='alerts') {
    const failed=checks.filter(c=>c.state==='error')
    if (!failed.length&&!warning&&!alertText()) out.push(line('Sin alertas observadas'))
    for(const c of failed) out.push(line(stat(c),controlStyle(c.state)))
  } else if (tab==='config') {
    for(const [key,title,def] of [['team','Equipo',true],['progress','Progreso',true],['tests','Controles',true],['compact','Vista compacta',false],['band','Banda de actividad',true],['remember','Recordar pestaña',false]]) {
      const val=prefs[key]??def
      out.push(button('pref-'+key,(val?'[x] ':'[ ] ')+title,async()=>{prefs[key]=!val;await save()}))
    }
    const pins=['agents','specs','tests','sessions','usage','live','alerts']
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
    for(const k of Object.keys(titles).filter(k=>k!=='more'&&!main.includes(k))) out.push(nav(k))
  }
  return Box({flexDirection:'column',children:out})
}

export function register(on) {
  on('session.start',async ($,e,next)=>{
    if (e.isInteractive && e.surface==='terminal') {
      await stopMonitor($); timer?.cancel(); timer=undefined; generation++; loading=false
      root=''; projectKey=''; enabled=false; live.clear(); specs=[]; checks=[]
      branch=''; warning=''; tab='home'; page=0
      try {
        await $.command.register({name:id,description:'Abrir el panel de AgentForge',argumentHint:optionHint})
        root=await locate($,e.cwd)
        projectKey='project:'+root
        const pref=await $.store.get(projectKey)
        if (pref!==false) {
          auto=await $.fs.exists(root+'/.specify') || await $.fs.exists(root+'/specs')
          enabled=auto || pref===true
          if (enabled) {
            await $.ui.open({id,title:'AgentForge 0.3.2',columns:46,closeOnEscape:true})
            prefs=await $.store.get('view:'+projectKey)||{}
            if (prefs.remember && titles[prefs.open]) tab=prefs.open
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
    if (arg==='off') {
      await $.store.set(projectKey,false)
      timer?.cancel(); timer=undefined; loading=false; enabled=false; await stopMonitor($);generation++; live.clear(); specs=[]; checks=[]
      await $.ui.close({id})
      return {text:'AgentForge desactivado aquí. Para volver: /agentforge on'}
    }
    if (arg==='on') await $.store.set(projectKey,true)
    else if (arg && arg!=='refresh' && arg!=='config') return {text:'/agentforge · refresh · config · off · on'}
    else if (!enabled && await $.store.get(projectKey)===false) return {text:'Desactivado. Usa /agentforge on'}
    if (!enabled) {
      enabled=true
      prefs=await $.store.get('view:'+projectKey)||{}
      await startMonitor($)
    } else await sample($)
    if (arg==='config') tab='config'
    else if (!arg) tab='home'
    try { await refresh($) } catch { warning='Lectura incompleta' }
    const placed=await $.ui.open({id,title:'AgentForge 0.3.2',columns:46,focus:true,closeOnEscape:true})
    return placed?.isPlaced?{}:{text:totals().label}
  })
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
    const result=yield* next(e)
    if (enabled && token===epoch && result?.usage) {
      const k=e.agentId||'main', u=result.usage
      const x=samples.get(k)||{input:0,output:0,cache:0,written:0}
      x.input+=u.input_tokens||0;x.output+=u.output_tokens||0;x.cache+=u.cache_read_input_tokens||0;x.written+=u.cache_creation_input_tokens||0
      samples.set(k,x)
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
      question:name==='AskUserQuestion',delegation:name==='Agent'||name==='Task'}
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
          records.unshift(item);records=records.slice(0,20)
          checks=checks.filter((x,i)=>!x.end||i<15)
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
    return draw($,e)
  })
}
