// Solo observación. Nunca guardar argumentos, mensajes, rutas de herramientas o salidas.
const id = 'agentforge'
let root = '', projectKey = '', enabled = false, auto = false
let branch = '', specs = [], warning = '', page = 0, tab = 'home', generation = 0
let timer, loading = false
let checks = [], live = new Map(), serial = 0, last = 'Sin actividad observada'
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
            return {name,...count(await $.fs.read(dir+'/tasks.md'))}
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
function kind(command) {
  if (/\b(cargo|rustup)\s+(nextest|test|check|clippy|build|fmt)\b/.test(command)) return 'Rust'
  if (/\b(playwright|wdio|e2e)\b/.test(command)) return 'E2E'
  if (/\b(vitest|pytest|unittest|go test|test|lint|check|build|svelte-check)\b/.test(command)) return 'Pruebas/build'
  return ''
}

function draw($,e) {
  const {Box,Text,Button}=$.ui.resolve(e)
  const width=Math.max(8,e.props.bodyColumns || 36)
  const narrow=width<32
  const rows=e.props.bodyRows || e.props.scroll?.bodyRows || 22
  const size=Math.max(1,Math.min(15,Math.floor((rows-6)/2)))
  const pages=Math.max(1,Math.ceil(specs.length/size))
  page=Math.min(page,pages-1)
  const line=(str,props={})=>Text({...props,children:[str.length>width?str.slice(0,width-1)+'…':str]})
  const row=children=>Box({flexDirection:'row',columnGap:1,children})
  const button=(key,label,fn)=>Button({key,label,plain:true,onPress:()=>{fn();redraw($)}})
  const out=[line(root.split('/').pop() || 'AgentForge',{bold:true}),line(branch||'Sin rama Git',{dimColor:true}),
    row([button('home',narrow?'Inicio':'Resumen',()=>tab='home'),button('specs','Tareas',()=>tab='specs'),
         button('live',narrow?'Vivo':'Actividad',()=>tab='live')])]
  const t=totals()
  if (loading) out.push(line('Actualizando�',{dimColor:true}))
  if (warning) out.push(line(warning,{color:'yellow'}))
  if (tab==='home') {
    out.push(line(t.label))
    if (t.total) {
      const n=Math.max(4,Math.min(width-7,30)), f=t.done/t.total, fill=Math.floor(n*f)
      out.push(line('█'.repeat(fill)+'░'.repeat(n-fill)+' '+(Math.floor(f*1000)/10).toFixed(1).replace('.',',')+' %',{color:'cyan'}))
    }
    out.push(line(specs.length+' carpetas · '+specs.filter(i=>i.total>i.done).length+' pendientes'))
  }
  if (tab==='specs') {
    out.push(row([button('prev','‹',()=>page=Math.max(0,page-1)),line((page+1)+'/'+pages),
      button('next','›',()=>page=Math.min(pages-1,page+1))]))
    for (const s of specs.slice(page*size,(page+1)*size)) {
      out.push(line(s.name),line(s.error || (s.total?s.done+'/'+s.total+' · restan '+(s.total-s.done):'Sin casillas'),{dimColor:true}))
    }
    if (!specs.length) out.push(line('Sin especificaciones'))
  } else {
    const active=[...live.values()]
    const questions=active.filter(i=>i.name==='AskUserQuestion').length
    if (questions) out.push(line('! Aclaración pendiente',{bold:true,color:'yellow'}))
    out.push(line(active.length?'En curso · '+active.at(-1).name:last),
      line('Llamadas Agent activas · '+active.filter(i=>i.name==='Agent'||i.name==='Task').length))
    if (tab==='live') for (const a of active.slice(-5)) out.push(line('› '+a.name))
    out.push(line('Controles observados',{bold:true}))
    for (const check of checks.slice(0,tab==='live'?6:2)) out.push(line(check.name+' · '+check.state))
    if (!checks.length) out.push(line('Sin señales en esta sesión',{dimColor:true}))
  }
  out.push(line('Casillas ≠ validación',{dimColor:true}),line('/agentforge refresh',{dimColor:true}))
  return Box({flexDirection:'column',children:out})
}

export function register(on) {
  on('session.start',async ($,e,next)=>{
    if (e.isInteractive && e.surface==='terminal') {
      timer?.cancel(); timer=undefined; generation++; loading=false
      root=''; projectKey=''; enabled=false; live.clear(); specs=[]; checks=[]
      last='Sin actividad observada'; branch=''; warning=''; tab='home'; page=0
      try {
        await $.command.register({name:id,description:'Panel local · refresh | off | on'})
        root=await locate($,e.cwd)
        projectKey='project:'+root
        const pref=await $.store.get(projectKey)
        if (pref!==false) {
          auto=await $.fs.exists(root+'/.specify') || await $.fs.exists(root+'/specs')
          enabled=auto || pref===true
          if (enabled) {
            await $.ui.open({id,title:'AgentForge',columns:42,closeOnEscape:true})
            schedule($)
          }
        }
      } catch { warning='Inicio parcial · /agentforge refresh' }
    }
    return next(e)
  })
  on('command.run',{command:'agentforge'},async ($,e)=>{
    const arg=(e.args||'').trim().toLowerCase()
    if (!root || !projectKey) return {text:'AgentForge no pudo identificar el proyecto.'}
    if (arg==='off') {
      await $.store.set(projectKey,false)
      timer?.cancel(); timer=undefined; loading=false; enabled=false; generation++; live.clear(); specs=[]; checks=[]; last='Sin actividad observada'
      await $.ui.close({id})
      return {text:'AgentForge desactivado aquí. Para volver: /agentforge on'}
    }
    if (arg==='on') await $.store.set(projectKey,true)
    else if (arg && arg!=='refresh') return {text:'/agentforge · refresh · off · on'}
    else if (!enabled && await $.store.get(projectKey)===false) return {text:'Desactivado. Usa /agentforge on'}
    enabled=true
    try { await refresh($) } catch { warning='Lectura incompleta' }
    const placed=await $.ui.open({id,title:'AgentForge',columns:42,focus:true,closeOnEscape:true})
    return placed?.isPlaced?{}:{text:totals().label}
  })
  on('tool.call',async ($,e,next)=>{
    if (!enabled) return next(e)
    const key=++serial
    const name=clean(e.tool), label=['Bash','PowerShell'].includes(name)?kind(String(e.command||'')):''
    const check=label?{name:label,state:'en curso'}:null
    if (check) {checks.unshift(check); checks.length=Math.min(6,checks.length)}
    live.set(key,{name})
    redraw($)
    let result
    try {
      result=await next(e)
      return result
    } finally {
      live.delete(key)
      if (enabled) {
        const state=!result?'interrumpida':result.deny?'denegada':result.isError?'error':
          e.run_in_background?'en segundo plano (sin confirmar)':'OK'
        last='Última · '+name+' · '+state
        if (check) check.state=state
        if (['Write','Edit','MultiEdit','Bash','PowerShell'].includes(name) &&
            /tasks\.md|git\s+(switch|checkout|pull|merge)/i.test(String(e.file_path||e.command||''))) {
          schedule($)
        }
        redraw($)
      }
    }
  })
  on('ui.render',{component:'Pane'},async ($,e,next)=>{
    if (e.requestId!==id || !enabled) return next(e)
    return draw($,e)
  })
}
