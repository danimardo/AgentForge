import {test, expect, mock} from 'claude-code/testing'
const pane = {plugin:'agentforge',component:'Pane',requestId:'agentforge',surface:'terminal',
 viewport:{columns:165,rows:42,isFullscreen:true},props:{title:'AgentForge',isFocused:true,bodyColumns:42,
 placement:'inline',scroll:{offset:0,bodyRows:24},view:{}}} as const

function setup(on, saved = new Map(), project=true, tool=()=>({result:'ok'}), agents=[], runner=null, hasProgress=false) {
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
 on('fs.exists',($,e)=>({value:(hasProgress&&e.path.endsWith('progreso.ps1'))||project && /[\\/](specs|\.specify|\.git)$/.test(e.path)}))
 on('fs.list',($,e)=>({value:e.path.endsWith('specs') ? [{name:'001-prueba',kind:'directory',isLink:false}] :
 e.path.endsWith('001-prueba') ? [{name:'tasks.md',kind:'file',isLink:false}] : []}))
 on('fs.read',()=>({value:'- [X] T001\n~~~\n- [ ] ejemplo\n~~~\n- [ ] T002'}))
 on('process.run',runner||(()=>({value:{exitCode:0,stdout:'rama-demo\n/demo/.git\n/demo/.git\n',stderr:''}})))
 on('ui.open',($,e)=>{opened.push(e);return {value:{isPlaced:true}}})
 on('ui.close',()=>({value:undefined}))
 on('tool.call',tool)
 return {opened, clock}
}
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
test('Actualizar relee el progreso, indica si cambió y permite comparar carpeta',async ($,on)=>{
 let done=3
 const {clock}=setup(on,undefined,true,undefined,[],()=>({value:{exitCode:0,stderr:'',
 stdout:JSON.stringify({clock:'16:51:01',daily:{done:2,estimated:true,source:'Git',anchor:'23:55',reopened:0},main:{done:2,total:5},specs:[
 {name:'001-prueba',source:'Worktree test',done,total:5,phases:[]}
 ]})}}),true)
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 if(!await ui.find({type:'Text',text:/3\/5/}))throw Error(String(/3\/5/))
 expect(await ui.find({type:'Text',text:/Hoy ≈\+2/})).toBeDefined()
 done=4
 await ui.press({key:'update'})
 if(!await ui.find({type:'Text',text:/4\/5/}))throw Error(String(/4\/5/))
 await ui.press({key:'specs'})
 if(!await ui.find({type:'Text',text:/origin\/main · 2\/5/}))throw Error(String(/origin\/main · 2\/5/))
 await ui.press({key:'update'})
 if(!await ui.find({type:'Text',text:/Mismas cifras/}))throw Error(String(/Mismas cifras/))
 await ui.press({key:'task-scope'})
 if(!await ui.find({type:'Text',text:/1\/2/}))throw Error(String(/1\/2/))
 await ui.press({key:'task-scope'})
 if(!await ui.find({type:'Text',text:/4\/5/}))throw Error(String(/4\/5/))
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
 const {clock}=setup(on,undefined,true,undefined,[],()=>({value:{exitCode:0,stderr:'',
 stdout:JSON.stringify({clock:'18:00:00',daily:{done:94,estimated:true},specs:[
 {name:'001-prueba',source:'Raíz',done:1354,total:1742,phases:[]}
 ]})}}),true)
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

test('Una lectura fallida conserva la combinada, admite vista local y acepta reducciones reales',async ($,on)=>{
 let result={exitCode:1,stdout:'',stderr:''}
 const store=new Map()
 const {clock}=setup(on,store,true,undefined,[],()=>({value:result}),true)
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/sin lectura válida/})).toBeDefined()
 const good=total=>({exitCode:0,stderr:'',stdout:JSON.stringify({specs:[
   {name:'001-prueba',source:'Worktree test',done:3,total,phases:[]}
 ]})})
 result=good(5)
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/3\/5/})).toBeDefined()
 result={...good(4),isStdoutTruncated:true}
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/datos desactualizados/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/3\/5/})).toBeDefined()
 await ui.press({key:'task-scope'})
 expect(await ui.find({type:'Text',text:/1\/2/})).toBeDefined()
 result={exitCode:0,stdout:'{"specs":[]}',stderr:''}
 await ui.press({key:'task-scope'})
 expect(await ui.find({type:'Text',text:/3\/5/})).toBeDefined()
 result=good(4)
 await ui.press({key:'update'})
 expect(await ui.find({type:'Text',text:/3\/4/})).toBeDefined()
 expect(store.get('combined:v1:project:/demo').total).toBe(4)
 await ui.unmount()
})
test('Recupera los totales guardados por proyecto cuando falla la primera lectura',async ($,on)=>{
 const store=new Map([['combined:v1:project:/demo',{total:2232,done:1968,at:1700000000000}]])
 const {clock}=setup(on,store,true,undefined,[],()=>({value:{exitCode:1,stderr:'',stdout:''}}),true)
 await $.session.start(start)
 await clock.advance(201)
 const ui=await $.ui.mount(pane)
 expect(await ui.find({type:'Text',text:/1968\/2232/})).toBeDefined()
 expect(await ui.find({type:'Text',text:/Última lectura/})).toBeDefined()
 await ui.unmount()
})
