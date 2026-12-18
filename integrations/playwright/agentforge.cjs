// Optional secondary reporter. Never read traces or attachments, never change the suite status.
const {createHash,randomUUID}=require('node:crypto')
const {spawnSync}=require('node:child_process')
const path=require('node:path')
const digest=s=>createHash('sha256').update(s).digest('hex')

function git(...args){
  const r=spawnSync('git',['--no-optional-locks',...args],{encoding:'utf8',timeout:3000,windowsHide:true})
  return r.status===0?r.stdout.trim():null
}
function revision(){
  const rev=git('rev-parse','HEAD')
  return {rev,clean:!!rev&&git('status','--porcelain')===''}
}
class AgentForge {
  onBegin(config,suite){
    this.initial=revision()
    this.id=randomUUID()
    const tests=suite.allTests()
    this.total=tests.length
    this.review=new Set()
    try{
      this.review=require('./selection.cjs')(process.argv,tests)
      if(this.review.size)console.warn('AgentForge · '+this.review.size+' de '+this.total+' casos fuera de los nombres directos. Pueden ser dependencias. Revisar con --list y nombres completos. Se mantiene la selección.')
    }catch{}
    this.entries=[]
  }
  onTestEnd(test,result){
    const text=String(result.error?.message||'').slice(0,4096)
    const category=result.status==='timedOut'?'timeout':/button-name/.test(text)?'button-name':
      /EADDRINUSE/.test(text)?'port':/Timeout|timed out/i.test(text)?'timeout':
      /expect\(/.test(text)?'assertion':result.status==='failed'?'unknown':'none'
    this.entries.push([digest(test.id),result.retry,result.status,test.expectedStatus,
      result.startTime.getTime(),result.duration,category])
  }
  onEnd(){
    if(!this.initial || !this.entries.length)return
    const after=revision()
    const payload={id:this.id,total:this.total,revision:this.initial.rev,
      review:[...this.review].map(digest),clean:this.initial.clean&&after.clean&&this.initial.rev===after.rev,entries:this.entries}
    const file=path.resolve(__dirname,'..','..','agentforge.py')
    const r=spawnSync(process.env.AGENTFORGE_PYTHON||'python',['-I',file,'resources','attempts'],
      {input:JSON.stringify(payload),timeout:8000,windowsHide:true})
    if(r.status!==0)console.warn('AgentForge · no se registraron los intentos locales')
  }
}
module.exports=AgentForge
