const path=require('node:path')

// Conservative heuristic for literal filename stems. Never reinterpret arbitrary CLI regexes.
module.exports=function inspect(argv,tests){
  const flags=/^--(?:workers|project|reporter|timeout|retries|repeat-each|shard|output|config|grep|grep-invert|max-failures)$/
  const filters=[]
  if(argv[2]!=='test')return new Set()
  for(let i=3;i<argv.length;i++){
    const arg=argv[i]
    if(flags.test(arg)){i++;continue}
    if(/^--[\w-]+=/.test(arg)||['--headed','--quiet','--fully-parallel','--forbid-only','--no-deps','--list'].includes(arg))continue
    if(!/^[\w.-]+$/.test(arg)||arg.startsWith('-'))return new Set()
    filters.push(arg.toLowerCase())
  }
  if(!filters.length)return new Set()
  const names=tests.map(t=>path.basename(t.location.file).toLowerCase())
  const direct=new Set(names.filter(n=>filters.some(f=>n===f||n.replace(/\.(spec|test)\.[cm]?[jt]sx?$/,'')===f)))
  if(!direct.size)return new Set()
  return new Set(tests.filter((_,i)=>!direct.has(names[i])).map(t=>t.id))
}
