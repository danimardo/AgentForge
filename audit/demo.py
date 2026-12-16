"""Crea datos ficticios en un directorio temporal y ejecuta la auditoría real."""
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def fixture(root):
    local=root/"demo/.local"
    for folder in ("telemetria","verification","arnes"):
        (local/folder).mkdir(parents=True)
    for folder in ("Capacitor-Tauri/Prompts","SvelteKit/Prompts","Wails/prompts","_comun"):
        p=root/"library"/folder
        p.mkdir(parents=True)
        (p/"ejemplo.md").write_text("Referencia de prueba a 3 entregas.\n",encoding="utf-8")
    con=sqlite3.connect(local/"telemetria/modelos.sqlite")
    try:
        con.executescript("""
        create table run(run_id,role,task_id,base_commit,duration_ms,outcome,parent_run_id,
                         session_id,started_at,ended_at);
        create table request(run_id,request_key,input_new,cache_read,cache_write_5m,
            cache_write_1h,output_billed,reasoning_info,actual_usd_nano,equivalent_usd_nano,at_utc);
        insert into run values(1,'implementador','T001','demo',2000,'ok',null,'s',
          '2026-01-01T10:00:00Z','2026-01-01T10:00:02Z');
        insert into request values(1,'a',20,10,0,0,25,null,null,null,'2026-01-01T10:00:00Z');
        insert into request values(1,'b',10,20,0,0,10,null,null,null,'2026-01-01T10:00:02Z');
        """)
    finally:
        con.close()
    for name in ('errores','sombra'):
        (local/f'telemetria/{name}.jsonl').touch()
    (local/'verification/modelos.jsonl').write_text(
        '{"ts":"01","sesion":"s","agente":"a","por_modelo_agente":{"m":{"peticiones":1}}}\n'
        '{"ts":"02","sesion":"s","agente":"a","por_modelo_agente":{"m":{"peticiones":2}}}\n',
        encoding='utf-8')
    (local/'arnes/ejecuciones.csv').write_text(
        'inicio,orden,espera_s,duracion_s,codigo\n2026-01-01,cargo fmt,0,3,0\n',encoding='utf-8')
    (local/'arnes/ejecuciones-v2.csv').write_text(
        'inicio,fase,orden,espera_s,duracion_s,compilacion_s,bloqueos,codigo\n'
        '2026-01-02,bucle,cargo --version,0,1,,0,0\n'
        '2026-01-02,verificacion,cargo nextest run,90,30,20,0,0\n'
        '2026-01-02,rojo,cargo test,0,5,,0,1\n',encoding='utf-8')


def run(out):
    with TemporaryDirectory() as temp:
        root=Path(temp)
        fixture(root)
        subprocess.run([sys.executable,'-m','audit.baseline','--lexvox',str(root/'demo'),
                        '--library',str(root/'library'),'--out',str(out)],check=True)


if __name__=='__main__':
    run(Path('.local/demo'))
