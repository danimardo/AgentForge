"""On-demand release inventory. No installation or changes to local tools."""
import argparse
import json
import subprocess
from plugin.monitor import folder

REPOS={
    "spec-kit":"github/spec-kit", "playwright":"microsoft/playwright",
    "tauri":"tauri-apps/tauri", "sveltekit":"sveltejs/kit", "wails":"wailsapp/wails",
    "ccam":"jhyunwoo/ccam", "claude-code":"anthropics/claude-code", "codex":"openai/codex"
}


def release(key):
    repo=REPOS[key]
    out=subprocess.run(['gh','api','repos/'+repo+'/releases/latest','--jq',
                        '{tag: .tag_name, date: .published_at, url: .html_url}'],
                       capture_output=True,timeout=12,check=True)
    data=json.loads(out.stdout)
    if not data['url'].startswith('https://github.com/'+repo+'/releases/tag/'):
        raise ValueError('URL del repositorio inesperada')
    return data


def inventory(keys,ack=False):
    for key in keys:
        marker=folder()/('seen-'+key+'.txt')
        try:
            item=release(key)
            old=marker.read_text('utf8') if marker.exists() else ''
            state='primera consulta' if not old else 'revisar' if old!=item['tag'] else 'sin cambio'
            if ack:
                marker.write_text(item['tag'],encoding='utf8')
            yield dict(tool=key,state=state,previous=old,**item)
        except (OSError,ValueError,TypeError,KeyError,AttributeError,subprocess.SubprocessError):
            yield dict(tool=key,state='sin datos')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('tools',nargs='+',choices=list(REPOS))
    parser.add_argument('--ack',action='store_true')
    args=parser.parse_args()
    print(json.dumps(list(inventory(args.tools,args.ack)),indent=2,ensure_ascii=True))


if __name__=='__main__':
    main()
