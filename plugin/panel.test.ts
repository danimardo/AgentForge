import {test, expect, mock} from 'claude-code/testing'
const pane = {plugin:'agentforge',component:'Pane',requestId:'agentforge',surface:'terminal',
 viewport:{columns:165,rows:42,isFullscreen:true},props:{title:'AgentForge',isFocused:true,bodyColumns:42,
 placement:'inline',scroll:{offset:0,bodyRows:24},view:{}}} as const

function setup(on, saved = new Map(), project=true, tool=()=>({result:'ok'})) {
 const clock=mock.clock(on)
 const opened = []
 on('session.start',()=>({cwd:'/demo'}))
 on('command.register',()=>({value:undefined}))
 on('store.get',($,e)=>({value:saved.get(e.key)}))
 on('store.set',($,e)=>{saved.set(e.key,e.value);return {value:undefined}})
 on('fs.exists',($,e)=>({value:project && /[\\/](specs|\.specify|\.git)$/.test(e.path)}))
 on('fs.list',($,e)=>({value:e.path.endsWith('specs') ? [{name:'001-prueba',kind:'directory',isLink:false}] :
 e.path.endsWith('001-prueba') ? [{name:'tasks.md',kind:'file',isLink:false}] : []}))
 on('fs.read',()=>({value:'- [X] T001\n~~~\n- [ ] ejemplo\n~~~\n- [ ] T002'}))
 on('process.run',()=>({value:{exitCode:0,stdout:'rama-demo\n/demo/.git\n/demo/.git\n',stderr:''}}))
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
 expect(await ui.find({type:'Text',text:/1\/2 marcadas/})).toBeDefined()
 await ui.press({key:'specs'})
 expect(await ui.find({type:'Text',text:/001-prueba/})).toBeDefined()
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
  expect(await ui.find({type:'Text',text:/Agent activas · 1/})).toBeDefined()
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
