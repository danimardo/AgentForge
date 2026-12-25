"""Read Spec Kit task metadata only. Never import or execute project scripts."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

LIMIT=2*1024*1024
FENCE=re.compile(r'`{3,}|~{3,}')
BOX=re.compile(r'[-*+]\s+\[([ xX])\](?:\s+(.*))?$')
ID=re.compile(r'[*_`]*(T\d{2,4}[a-z]?)\b',re.I)


def git(root,*args,stdin=None):
    return subprocess.run(['git','--no-optional-locks','--no-lazy-fetch','-C',str(root),*args],
                          input=stdin,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          check=True,timeout=8).stdout


def tasks(text):
    """Map each checkbox to its state. Same rules as count() in register.mjs."""
    result={}
    seen=Counter()
    fence=''
    for raw in re.split(r'\r?\n',text):
        line=raw.strip()
        if fence:
            if len(line)>=len(fence) and set(line)=={fence[0]}:
                fence=''
            continue
        opening=FENCE.match(line)
        if opening:
            fence=opening[0]
            continue
        box=BOX.match(line)
        if not box:
            continue
        label=' '.join((box[2] or '').split())
        known=ID.match(label)
        if known:
            key=known[1].upper()
        else:
            seen[label]+=1
            key=f'{label}#{seen[label]}'
        result[key]=box[1]!=' ' or result.get(key,False)
    return result


def read_specs(root,base):
    """Read base/specs/*/tasks.md without following links out of root."""
    folder=base/'specs'
    if not folder.is_dir() or not folder.resolve().is_relative_to(root):
        return {}
    result={}
    for spec in sorted(folder.iterdir()):
        file=spec/'tasks.md'
        if spec.name.startswith('.') or not file.is_file():
            continue
        if not file.resolve().is_relative_to(root):
            continue
        if file.stat().st_size>LIMIT:
            raise ValueError('tasks.md supera el límite')
        result[spec.name]=tasks(file.read_text('utf-8-sig'))
    return result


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


def read_ref(root,ref):
    """Read the same files from an already downloaded commit."""
    prefix=git(root,'rev-parse','--show-prefix').decode().strip()
    files=git(root,'ls-tree','-r','-z','--name-only',ref,'specs/').decode().split('\0')
    names={f'{ref}:{prefix}{file}':match[1] for file in files
           if (match:=re.fullmatch(r'specs/([^/.][^/]*)/tasks\.md',file))}
    return {names[path]:tasks(body) for path,body in blobs(root,names)}


def marked(items):
    return {key for key,done in items.items() if done}


def copies(main,current,ref='HEAD'):
    """Count tasks marked in other worktrees that are not integrated yet."""
    where=git(main,'rev-parse','--path-format=absolute','--show-toplevel','--show-prefix').decode().splitlines()
    top=Path(where[0]).resolve()
    prefix=where[1] if len(where)>1 else ''
    found={}
    for record in git(main,'worktree','list','--porcelain').decode().split('\n\n'):
        fields=dict(line.partition(' ')[::2] for line in record.splitlines())
        if 'worktree' not in fields or 'bare' in fields or not Path(fields['worktree']).is_dir():
            continue
        tree=Path(fields['worktree']).resolve()
        if tree==top:
            continue
        ahead={}
        for name,items in read_specs(tree,tree/prefix).items():
            extra=marked(items)-marked(current.get(name,{}))
            if extra:
                ahead[name]=extra
        if not ahead:
            continue
        try:
            base=git(main,'merge-base',ref,fields['HEAD']).decode().strip()
        except subprocess.CalledProcessError:
            base=''  # Unrelated histories have no earlier state to discount.
        if base:
            # Already marked when the copy started: main reopened it, the copy is just older.
            paths={f'{base}:{prefix}specs/{name}/tasks.md':name for name in ahead}
            for path,body in blobs(main,paths):
                ahead[paths[path]]-=marked(tasks(body))
        for name,extra in ahead.items():
            found.setdefault(name,set()).update(extra)
    return {name:len(extra) for name,extra in sorted(found.items()) if extra}


def report(main,ref=None,local=()):
    data=dict(copies=None,daily=None)
    main=Path(main).resolve()
    current=read_specs(main,main)
    if ref:
        if not re.fullmatch(r'[0-9a-f]{40,64}',ref):
            raise ValueError('Referencia no válida')
        current=read_ref(main,ref)|{name:current[name] for name in local if name in current}
    try:
        data['copies']=copies(main,current,ref or 'HEAD')
    except (OSError,ValueError,IndexError,KeyError,subprocess.SubprocessError):
        pass
    try:
        from daily import measure
        data['daily']=measure(main,current)
    except Exception:
        pass
    return data


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    request=json.loads(sys.stdin.buffer.read())
    # Sessions still running panel 2.5 send 'root'. They fall back to their own count.
    data=report(request['main'],request.get('ref'),request.get('local') or ()) if 'main' in request else {'unsupported':True}
    print(json.dumps(data,separators=(',',':')))
