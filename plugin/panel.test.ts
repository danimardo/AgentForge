import {test, expect, mock} from 'claude-code/testing'
const pane = {plugin:'agentforge',component:'Pane',requestId:'agentforge',surface:'terminal',
 viewport:{columns:165,rows:42,isFullscreen:true},props:{title:'AgentForge',isFocused:true,bodyColumns:42,
 placement:'inline',scroll:{offset:0,bodyRows:24},view:{}}} as const

function setup(on, saved = new Map(), project=true, tool=()=>({result:'ok'}), agents=[], runner=null, files={}) {
 const clock=mock.clock(on)
 const opened = []
 on('settings.read',()=>({value:{effortLevel:'medium'}}))
 on('session.model',()=>({value:'claude-sonnet'}))
 on('session.id',()=>({value:'my-session'}))
 on('env.get',()=>({value:'demo'}))
 on('agent.list',()=>({value:agents}))
 on('store.delete',($,e)=>{saved.delete(e.key);return {value:undefined}})
 on('store.keys',()=>({value:[...saved.keys()]}))
 on('session.start',()=>({cwd:'/demo'}))
 on('command.register',()=>({value:undefined}))
 on('store.get',($,e)=>({value:saved.get(e.key)}))
 on('store.set',($,e)=>{saved.set(e.key,e.value);return {value:undefined}})
 on('fs.exists',($,e)=>({value:files.exists?.(e.path)??(project && /[\\/](specs|\.specify|\.git)$/.test(e.path))}))
 on('fs.list',($,e)=>({value:e.path.endsWith('specs') ?
  ['001-prueba',...(files.empty||[])].map(name=>({name,kind:'directory',isLink:false})) :
  e.path.endsWith('001-prueba') ? [{name:'tasks.md',kind:'file',isLink:false}] : []}))
 on('fs.read',($,e)=>({value:files.read?files.read(e.path):'- [X] T001\n~~~\n- [ ] ejemplo\n~~~\n- [ ] T002'}))
 on('process.run',runner||(()=>({value:{exitCode:0,stdout:'rama-demo\n/demo/.git\n/demo/.git\n',stderr:''}})))
 on('ui.open',($,e)=>{opened.push(e);return {value:{isPlaced:true}}})
 on('ui.close',()=>({value:undefined}))
 on('tool.call',tool)
 return {opened, clock}
}
const boxes=(done,total)=>Array.from({length:total},(_,i)=>'- ['+(i<done?'x':' ')+'] T'+String(i+1).padStart(3,'0')).join('\n')
const extras=(daily,copies,git='rama-demo\n/demo/.git\n/demo/.git\n')=>($,e)=>({value:{exitCode:0,stderr:'',
 stdout:e.argv[0]==='git'?git:JSON.stringify({daily,copies})}})
const start = {surface:'terminal',isInteractive:true,cwd:'/demo'} as const
test('Apertura automática y navegación',async ($,on)=>{
 const {opened,clock}=setup(on)
 await $.session.start(start)
 expect(opened.length).toBe(1)
 await clock.advance(101)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/1\/2/})).toBeDefined()
 await ui.press({key:'specs'})
 expect(await ui.find({key:'pick-0'})).toBeDefined()
 await ui.unmount()
})
test('Desactivar y reactivar explícitamente',async ($,on)=>{
 const store=new Map()
 setup(on,store)
 await $.session.start(start)
 await $.command.run({command:'agentforge',args:'off'})
 expect([...store.values()].includes(false)).toBe(true)
 await $.command.run({command:'agentforge',args:'on'})
 expect([...store.values()].includes(true)).toBe(true)
})
test('Un proyecto sin Spec Kit no abre panel automáticamente',async ($,on)=>{
 const {opened,clock}=setup(on,new Map(),false)
 await $.session.start(start)
 expect(opened.length).toBe(0)
})
test('La herramienta conserva su resultado y el panel muestra el control observado',async ($,on)=>{
 setup(on)
 await $.session.start(start)
 const answer=await $.tool.call({tool:'Bash',command:'cargo test'})
 expect(answer.result).toBe('ok')
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/Rust.*OK/})).toBeDefined()
 await ui.unmount()
})
test('La preferencia apagada impide la apertura',async ($,on)=>{
 const {opened}=setup(on,new Map([['project:/demo',false]]))
 await $.session.start(start)
 expect(opened.length).toBe(0)
})
test('Actividad y pregunta se muestran mientras la llamada espera',async ($,on)=>{
 let release
 let signal
 const ready=new Promise(r=>signal=r)
 const waiting=new Promise(r=>release=r)
 setup(on,new Map(),true,async ()=>{signal();await waiting;return {result:'ok'}})
 await $.session.start(start)
 const task=$.tool.call({tool:'AskUserQuestion',questions:[]})
 await ready
 try{
  const ui=await $.ui.mount(pane)
  expect(await ui.find({type:'Text',text:/Aclaración pendiente/})).toBeDefined()
  await ui.unmount()
 } finally {release();await task}
})
test('Una sesión sin interfaz evita la monitorización',async ($,on)=>{
 const {opened}=setup(on)
 await $.session.start({...start,isInteractive:false})
 expect(opened.length).toBe(0)
})
test('La llamada de subagente es visible y conserva su respuesta',async ($,on)=>{
 let release
 let signal
 const ready=new Promise(r=>signal=r)
 const waiting=new Promise(r=>release=r)
 setup(on,new Map(),true,async ()=>{signal();await waiting;return {result:'fin'}})
 await $.session.start(start)
 const task=$.tool.call({tool:'Agent',description:'demo',prompt:'test'})
 await ready
 try{
  const ui=await $.ui.mount(pane)
  expect(await ui.find({type:'Text',text:/Agente · solicitado/})).toBeDefined()
  await ui.unmount()
 } finally {release();expect((await task).result).toBe('fin')}
})
test('Errores de verificación en pantalla compacta',async ($,on)=>{
 setup(on,new Map(),true,()=>({result:'fallo',isError:true}))
 await $.session.start(start)
 await $.tool.call({tool:'Bash',command:'pnpm playwright test'})
 const ui=await $.ui.mount({...pane,props:{...pane.props,bodyColumns:26}})
 expect(await ui.find({type:'Text',text:/E2E · error/})).toBeDefined()
 await ui.unmount()
})
test('Agentes reales por id, modelo de la última petición y esfuerzo numérico',async ($,on)=>{
 const agent={id:'ab',type:'implementador',status:'running',model:'sonnet',effort:'low',
   description:'T074 tarea privada',startTime:0,lastRequest:{model:'claude-opus',effort:'high'}}
 const child={id:'cd',parentId:'ab',type:'revisor',status:'waiting',model:'haiku',effort:2,startTime:0}
 const {clock}=setup(on,new Map(),true,undefined,[agent,child])
 await $.session.start(start)
 await clock.advance(101)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/Opus · high/})).toBeDefined()
 await ui.press({key:'agents'})
 expect(await ui.find({type:'Text',text:/Haiku · 2/})).toBeDefined()
 await ui.press({key:'agent-A1'})
 expect(await ui.find({type:'Text',text:/Más detalles/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/tarea privada/})).toBeUndefined()
 await ui.unmount()
})
test('El flujo se devuelve intacto y suma salida una vez',async ($,on)=>{
 setup(on)
 on('turn.step',async function* ($,e){
  yield {kind:'text',index:0,text:'ok'}
  return {turnId:e.turnId,index:0,answer:'ok',toolUses:[],stopReason:'end_turn',
   usage:{model:'claude-sonnet',input_tokens:2,output_tokens:33,cache_read_input_tokens:100,cache_creation_input_tokens:40}}
 })
 await $.session.start(start)
 const stream=$.turn.step({turnId:'t',index:0,model:'claude-sonnet',effort:'high',messageCount:1})
 expect((await stream.next()).value.text).toBe('ok')
 expect((await stream.next()).value.answer).toBe('ok')
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/Sonnet · high/})).toBeDefined()
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.press({key:'usage'})
 expect(await ui.find({type:'Text',text:/salida 33/})).toBeDefined()
 await ui.unmount()
})
test('Configuración y privacidad por defecto',async ($,on)=>{
 const store=new Map()
 const {clock}=setup(on,store)
 await $.session.start(start)
 await clock.advance(5100)
 expect(store.has('af3:my-session')).toBe(false)
 await $.command.run({command:'agentforge',args:'config'})
 const ui=await $.ui.mount(pane)
 await ui.press({key:'pref-progress'})
 expect(store.get('view:project:/demo').progress).toBe(false)
 await ui.press({key:'privacy'})
 await clock.advance(5100)
 expect(store.has('af3:my-session')).toBe(true)
 await ui.press({key:'privacy'})
 expect(store.has('af3:my-session')).toBe(false)
 await ui.unmount()
})
test('La especificación elegida aparece en General',async ($,on)=>{
 const {clock}=setup(on)
 await $.session.start(start)
 await clock.advance(101)
 const ui=await $.ui.mount(pane)
 await ui.press({key:'specs'})
 await ui.press({key:'pick-0'})
 await ui.press({key:'part-0-0'})
 expect(await ui.find({type:'Text',text:/T002/})).toBeDefined()
 await ui.press({key:'choose-0'})
 expect(await ui.find({type:'Text',text:/Elegida · 001-prueba/})).toBeDefined()
 await ui.unmount()
})
test('Menú estrecho, acceso elegido y vuelta a la última pestaña',async ($,on)=>{
 const prefs=new Map([['view:project:/demo',{remember:true,open:'tests',pin:'tests'}]])
 setup(on,prefs)
 await $.session.start(start)
 const ui=await $.ui.mount({...pane,props:{...pane.props,bodyColumns:25}})
 expect(await ui.find({key:'tests'})).toBeDefined()
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.press({key:'alerts'})
 expect(prefs.get('view:project:/demo').open).toBe('alerts')
 await ui.unmount()
})
test('Sesiones recientes sin compartir código ni contar señales caducadas',async ($,on)=>{
 const prefs=new Map<string,any>([['view:project:/demo',{share:'shared'}],
  ['af3:other',{at:50,project:'Otra',profile:'beta',agents:1,state:'activo'}],
  ['af3:old',{at:-30000,project:'Caducada',agents:9}]])
 const {clock}=setup(on,prefs)
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.press({key:'sessions'})
 expect(await ui.find({type:'Text',text:/Otra · beta/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Caducada/})).toBeUndefined()
 expect(Object.keys(prefs.get('af3:my-session')).sort().join(',')).toBe('agents,at,profile,project,state')
 await ui.unmount()
})
test('Sugerencias de AgentForge sin ejecutar acciones',async ($,on)=>{
 on('prompt.autocomplete',()=>({suggestions:[]}))
 const complete=async (text:string)=>{
   const start=text.lastIndexOf(' ')+1
   const result=await $.prompt.autocomplete({text,cursor:text.length,start,token:text.slice(start)})
   return result.suggestions.map(x=>x.text)
 }
 expect(await complete('/agentforge')).toEqual(['/agentforge stats','/agentforge report','/agentforge quotas','/agentforge refresh','/agentforge config','/agentforge on','/agentforge off'])
 expect(await complete('/agentforge o')).toEqual(['on','off'])
 expect(await complete('/agentforge con')).toEqual(['config'])
 expect(await complete('/agentforge r')).toEqual(['report','refresh'])
 expect(await complete('/agentforge off')).toEqual([])
 expect(await complete('explica /agentforge')).toEqual([])
 expect(await complete('/otro o')).toEqual([])
})
test('El autocompletado respeta otras sugerencias y el texto tras el cursor',async ($,on)=>{
 on('prompt.autocomplete',()=>({suggestions:[{text:'original'}]}))
 const result=await $.prompt.autocomplete({text:'/agentforge config',cursor:13,start:12,token:'c'})
 expect(result.suggestions).toEqual([{text:'original'}])
 const combined=await $.prompt.autocomplete({text:'/agentforge c',cursor:13,start:12,token:'c'})
 expect(combined.suggestions.map(x=>x.text)).toEqual(['original','config'])
})
test('Cuotas despliega cuentas y exige confirmación global',async ($,on)=>{
 const calls:string[]=[]
 const {clock}=setup(on,undefined,true,undefined,[],($,e)=>{
  if(e.argv[0]!=='python')return {value:{exitCode:0,stdout:'demo',stderr:''}}
  calls.push(e.argv[3])
  const w={p:45,reset:3600,local:'01/01 01:00'}
  const accounts=[{name:'otra',status:'logged_out',five:w,week:w,models:[]},
    {name:'demo',status:'ok',five:w,week:w,models:[{...w,name:'Modelo'}]}]
  return {value:{exitCode:0,stdout:JSON.stringify({accounts}),stderr:''}}
 })
 await $.session.start(start)
 await clock.advance(101)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.press({key:'quotas'})
 await clock.advance(100)
 expect(await ui.find({type:'Text',text:/Modelo/})).toBeDefined()
 await ui.press({key:'account-1'})
 expect(await ui.find({type:'Text',text:/Modelo/})).toBeUndefined()
 await ui.press({key:'renew'})
 await ui.press({key:'cancel-renew'})
 expect(calls.includes('renew')).toBe(false)
 await ui.press({key:'renew'})
 await ui.press({key:'confirm-renew'})
 await clock.advance(100)
 expect(calls.filter(x=>x==='renew').length).toBe(1)
 await ui.unmount()
})
test('Cuotas muestra barras de ambas ventanas en cuentas plegadas',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],()=>({value:{exitCode:0,stderr:'',
   stdout:JSON.stringify({accounts:[
    {name:'demo',status:'ok',five:{p:38},week:{p:12},models:[]},
    {name:'otra-cuenta-con-nombre-largo',status:'ok',five:{p:0},week:{p:100},models:[]},
    {name:'tercera',status:'ok',five:{p:null},week:{p:92},models:[]}
   ]})}}))
 await $.session.start(start)
 await clock.advance(101)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.press({key:'quotas'})
 await clock.advance(100)
 expect(await ui.find({type:'Text',text:/░{11}/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/█{11}/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/100%/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/5h —/})).toBeDefined()
 await ui.press({key:'account-0'})
 expect(await ui.find({type:'Text',text:/38%/})).toBeDefined()
 await ui.unmount()
})
test('Navegación estrecha y lectura de estadísticas sin porcentaje inventado',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],()=>({value:{exitCode:0,stderr:'',
   stdout:JSON.stringify({trends:[{name:'perfil',samples:1,used:35,at:0,series:[35],resets:0,rate:null,reason:'Reinicio sin fecha'}]})}}))
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount({...pane,props:{...pane.props,bodyColumns:25}})
 for(const key of ['usage','stats','knowledge','config','tests','live','alerts','specs']){
   expect(await ui.find({key})).toBeDefined()
 }
 await ui.press({key:'stats'})
 expect(await ui.find({type:'Text',text:/35 %/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Reinicio sin fecha/})).toBeDefined()
 await ui.press({key:'tip'})
 await ui.press({key:'config'})
 await ui.press({key:'save-view'})
 await ui.press({key:'look-singleRow'})
 expect(await ui.find({key:'more'})).toBeDefined()
 await ui.press({key:'apply-view'})
 expect(await ui.find({key:'more'})).toBeUndefined()
 await ui.unmount()
})
test('Recursos diferencia Cargo y rustc y muestra carga global',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],()=>({value:{exitCode:0,stderr:'',
 stdout:JSON.stringify({at:0,cpu:98,ram:55,cargo:3,rust:6,io:null,mb:24,own:0})}}))
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 await ui.press({key:'resources'})
 expect(await ui.find({type:'Text',text:/Cargo 3 · rustc 6/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/98 %/})).toBeDefined()
 await ui.unmount()
})
test('Actualizar relee el progreso, indica si cambió y muestra las copias aparte',async ($,on)=>{
 let done=3
 const {clock}=setup(on,undefined,true,undefined,[],
  extras({done:2,estimated:true,source:'AgentForge',anchor:'23:55',reopened:0},{'001-prueba':2,'002-solo-copia':1}),
  {read:()=>boxes(done,5)})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/3\/5/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Hoy ≈\+2/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/\+3 en copias/})).toBeDefined()
 done=4
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/4\/5/})).toBeDefined()
 await ui.press({key:'specs'})
 expect(await ui.find({type:'Text',text:/002-solo-copia · \+1/})).toBeDefined()
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/Mismas cifras/})).toBeDefined()
 done=2
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/2\/5/})).toBeDefined()
 await ui.unmount()
})
test('Un proyecto candidato requiere pulsar Registrar y uno excluido no abre',async ($,on)=>{
 let state='candidate'
 const {clock,opened}=setup(on,undefined,true,undefined,[],($,e)=>{
  if(e.argv.includes('projects.py')){
    if(e.argv.at(-1)==='init')state='active'
    return {value:{exitCode:0,stderr:'',stdout:JSON.stringify({state,label:'demo',tech:['Tauri'],harness:[],events:true})}}
  }
  return {value:{exitCode:0,stderr:'',stdout:'null'}}
 })
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 await ui.press({key:'resources'})
 expect(state).toBe('candidate')
 await ui.press({key:'register-project'})
 expect(state).toBe('active')
 await ui.unmount()
 state='excluded'
 await $.session.start(start)
 expect(opened.length).toBe(1)
})
test('El resumen estrecho conserva pendientes y avance de hoy',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],extras({done:94,estimated:true},{}),{read:()=>boxes(1354,1742)})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount({...pane,props:{...pane.props,bodyColumns:25}})
 expect(await ui.find({type:'Text',text:/1354\/1742/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/−388/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Hoy ≈\+94/})).toBeDefined()
 await ui.unmount()
})

test('Contexto documental conserva alias y tamaño sin ruta ni contenido',async ($,on)=>{
 const rows=[]
 setup(on,undefined,true,()=>({result:'texto secreto'}),[],($,e)=>{
  if(e.argv.includes('events'))rows.push(...JSON.parse(e.init.stdin).events)
  return {value:{exitCode:0,stderr:'',stdout:'{}'}}
 })
 await $.session.start(start)
 for(const extra of [{},{limit:4},{}])await $.tool.call({tool:'Read',file_path:'/demo/privado.md',...extra})
 await $.command.run({command:'agentforge',args:'report week'})
 const docs=rows.filter(r=>r.kind==='context')
 expect(docs.length).toBe(3)
 expect(docs[1].partial).toBe(true)
 expect(docs[0].document).toBe(docs[2].document)
 expect(docs[0].size).toBe(13)
 expect(JSON.stringify(rows).includes('privado')).toBe(false)
 expect(JSON.stringify(rows).includes('secreto')).toBe(false)
})

for(const script of [false,true]) test('Un fallo de Python o Git no oculta las tareas '+(script?'con':'sin')+' progreso.ps1',async ($,on)=>{
 const seen=[]
 const {clock}=setup(on,new Map(),true,undefined,[],()=>({value:{exitCode:1,stdout:'',stderr:''}}),
  {exists:path=>{seen.push(path);return script&&path.endsWith('progreso.ps1')||/[\\/](specs|\.git)$/.test(path)}})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/1\/2/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Hoy —/})).toBeDefined()
 expect(await ui.find({key:'task-scope'})).toBeUndefined()
 await ui.press({key:'specs'})
 expect(await ui.find({type:'Text',text:/Copias · sin confirmar/})).toBeDefined()
 expect(seen.some(path=>path.includes('progreso'))).toBe(false)
 await ui.unmount()
})
test('Un tasks.md ilegible conserva su cifra anterior con aviso',async ($,on)=>{
 let broken=false
 const {clock}=setup(on,undefined,true,undefined,[],extras(null,{}),
  {read:()=>{if(broken)throw Error('ocupado');return boxes(3,5)}})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 broken=true
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/3\/5/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Recuento parcial/})).toBeDefined()
 broken=false
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/Recuento parcial/})).toBeUndefined()
 await ui.unmount()
})
test('Una especificación sin tasks.md se ve sin alterar el total ni avisar',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],extras(null,{}),{empty:['002-nueva']})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/1\/2/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Recuento parcial/})).toBeUndefined()
 await ui.press({key:'specs'})
 expect(await ui.find({type:'Text',text:/Sin tareas todavía/})).toBeDefined()
 await ui.unmount()
})
test('Desde un worktree se cuentan las tareas de la carpeta principal',async ($,on)=>{
 const {clock}=setup(on,undefined,true,undefined,[],
  extras(null,{},'rev/a\n/principal/.git/worktrees/a\n/principal/.git\n'),
  {read:path=>/[\\/]principal[\\/]/.test(path)?boxes(4,5):boxes(1,5)})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/4\/5/})).toBeDefined()
 await ui.press({key:'specs'})
 expect(await ui.find({type:'Text',text:/Cifras de la carpeta principal/})).toBeDefined()
 await ui.unmount()
})
test('Si la carpeta principal solo va por detrás se cuenta su rama remota sin alternar cifras',async ($,on)=>{
 const sha='a'.repeat(40)
 let counts='0\t1196', broken=false, changed='', sent=null
 const {clock}=setup(on,undefined,true,undefined,[],($,e)=>{
  const args=e.argv.join(' '), out=stdout=>({value:{exitCode:0,stderr:'',stdout}})
  if(e.argv[0]!=='git'){if(args.includes('progress.py'))sent=JSON.parse(e.init.stdin);return out('{"daily":null,"copies":{}}')}
  if(args.includes('--git-common-dir'))return out('main\n/demo/.git\n/demo/.git\n')
  if(args.includes('@{upstream}')){if(broken)throw Error('timeout');return out(sha+'\norigin/main\n')}
  if(args.includes('rev-list'))return out(counts+'\n')
  if(args.includes('status'))return out(changed)
  if(args.includes('ls-tree'))return out('specs/001-prueba/tasks.md\0specs/002-remota/tasks.md\0specs/002-remota/spec.md\0')
  return out(args.includes('002-remota')?boxes(5,6):boxes(4,5))
 },{read:()=>boxes(2,5),empty:['002-remota','003-nueva']})
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/9\/11/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Según origin\/main/})).toBeDefined()
 expect(sent.ref).toBe(sha)
 broken=true
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/9\/11/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/datos anteriores/})).toBeDefined()
 broken=false
 changed=' M specs/001-prueba/tasks.md\0'
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/7\/11/})).toBeDefined()
 expect(sent.local.join()).toBe('001-prueba')
 counts='3\t1196'
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/2\/5/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Según origin/})).toBeUndefined()
 await ui.unmount()
})
