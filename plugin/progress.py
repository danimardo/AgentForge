"""Read task metadata only. Never import or execute a project's progreso.ps1."""
import json
from pathlib import Path
import re
import subprocess
import sys
import time

LIMIT=2*1024*1024
SPEC=re.compile(r'[0-9]{3}-[a-zA-Z0-9-]+')
TASK=re.compile(r'^\s*-\s*\[([x ])\]\s*(T\d{2,4}[a-z]?\b.*)$',re.I)


def git(root,*args,stdin=None):
    return subprocess.run(['git','--no-optional-locks','--no-lazy-fetch','-C',str(root),*args],
                          input=stdin,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          check=True,timeout=8).stdout


def plain(path,base):
    return path.is_file() and path.resolve().is_relative_to(base) and path.stat().st_size<=LIMIT


def summarize(text):
    phases=[]
    title=''
    total=done=0
    for line in text.splitlines():
        heading=re.match(r'^##\s+(Fase\s+\d+.*)$',line,re.I)
        if heading:
            title=heading[1].strip()[:120]
        m=TASK.match(line)
        if not m:
            continue
        if not phases or phases[-1]['name']!=title:
            phases.append(dict(name=title,total=0,done=0,items=[]))
        phase=phases[-1]
        checked=m[1]!=' '
        phase['items'].append(dict(done=checked,text=m[2][:120]))
        phase['total']+=1
        phase['done']+=checked
        total+=1
        done+=checked
    return dict(total=total,done=done,phases=phases)


def blobs(root,paths):
    if not paths:
        return
    data=git(root,'cat-file','--batch',stdin=('\n'.join(paths)+'\n').encode())
    pos=0
    for name in paths:
        stop=data.index(b'\n',pos)
        meta=data[pos:stop].split()
        pos=stop+1
        if meta[-1]==b'missing':
            continue
        size=int(meta[-1])
        if size>LIMIT:
            raise ValueError('tasks.md supera el límite')
        if meta[1]==b'blob':
            yield name,data[pos:pos+size].decode('utf-8-sig')
        pos+=size+1


def scan(cwd):
    common=Path(git(cwd,'rev-parse','--path-format=absolute','--git-common-dir').decode().strip())
    if common.name!='.git':
        return {}
    root=common.parent.resolve()
    script=root/'progreso.ps1'
    if not plain(script,root):
        return {}
    source=script.read_text('utf-8-sig')
    if not all(key in source for key in ('Get-TaskLines','bestDone','worktrees')):
        return {}
    names={f.name for f in (root/'specs').iterdir() if f.is_dir() and re.fullmatch(r'[\w.-]+',f.name)}
    refs=set(git(root,'for-each-ref','--format=%(refname)','refs/heads','refs/remotes/origin').decode().splitlines())
    for ref in refs:
        n=ref.removeprefix('refs/heads/').removeprefix('refs/remotes/origin/')
        if SPEC.fullmatch(n):
            names.add(n)
    if len(names)>200:
        raise ValueError('Demasiadas especificaciones')
    tree=root/'.claude/worktrees'
    locations=[(root,'Raíz principal')]
    if tree.is_dir() and tree.resolve().is_relative_to(root):
        locations.extend((wt,'Worktree '+wt.name) for wt in sorted(tree.iterdir(),key=lambda x:x.name.lower())
                         if wt.is_dir() and wt.resolve().is_relative_to(root))
    result={}
    def add(name,label,body,mtime=0):
        s=summarize(body)
        if name not in result or s['done']>result[name]['done']:
            result[name]=dict(name=name,source=label,modified=mtime,**s)
    requests={}
    for name in sorted(names):
        for folder,label in locations:
            file=folder/'specs'/name/'tasks.md'
            if plain(file,folder.resolve()):
                add(name,label,file.read_text('utf-8-sig'),file.stat().st_mtime*1000)
        for prefix in ['refs/heads/','refs/remotes/origin/']:
            ref=prefix+name
            if ref in refs:
                requests[ref+':specs/'+name+'/tasks.md']=(name,'Rama '+('origin/' if 'remotes/' in prefix else '')+name)
    for path,body in blobs(root,requests):
        add(*requests[path],body)
    main=None
    ref='refs/remotes/origin/main'
    if ref in refs:
        try:
            files=git(root,'ls-tree','-r','--name-only',ref,'specs').decode().splitlines()
            requested=[ref+':'+f for f in files if re.fullmatch(r'specs/[\w.-]+/tasks\.md',f)]
            if 0<len(requested)<=200:
                values=[summarize(body) for _,body in blobs(root,requested)]
                if len(values)==len(requested):
                    main={k:sum(v[k] for v in values) for k in ('done','total')}
        except (ValueError,subprocess.SubprocessError):
            pass
    return dict(specs=[result[k] for k in sorted(result)],main=main,clock=time.strftime('%H:%M:%S'))


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    request=json.load(sys.stdin)
    root=Path(request['root'])
    local='local' in request
    data={} if local else scan(root)
    if not local and not data:
        data={'unsupported':True}
    if local or 'specs' in data:
        try:
            from daily import measure
            if local:
                specs=[dict(name=name,phases=[dict(items=[dict(text=k,done=v) for k,v in tasks])])
                       for name,tasks in request['local']]
            else:
                root=Path(git(root,'rev-parse','--path-format=absolute','--git-common-dir').decode().strip()).parent
                specs=data['specs']
            data['daily']=measure(root,specs,not local)
        except Exception:
            data['daily']=None
    print(json.dumps(data,separators=(',',':')))
