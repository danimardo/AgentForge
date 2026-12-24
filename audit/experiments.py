"""Bounded experiment planning. Reservations cover the entire attempt including retries."""
from datetime import date

from audit import policy


def ready(load, processes, guarded, compiling, night=False):
    if not load or guarded or compiling or any(x is None or x < 0 for x in load):
        return False
    cpu, ram, disk = load
    if any(p.get('cpu') is None or p['cpu'] >= 5 for p in processes):
        return False
    return cpu < (45 if night else 30) and ram < 75 and disk < 40


def allowance(budget, *, healthy_days=0, quota=None, surplus=False, risk=True,
              busy=True, bounded=False):
    """Known quota uses units of the provider's window. Unknown uses tokens per day."""
    if risk is not False or busy is not False or bounded is not True:
        return 0, 0
    if quota is not None:
        if type(quota) is not int or quota <= 0:
            return 0, 0
        pct = budget['surplus' if surplus else 'normal']
        return None, quota*pct//100
    step = min(4, max(0, healthy_days//7))
    return (min(budget['maxRuns'], budget['initialRuns']+step),
            min(budget['maxTokens'], budget['initialTokens'] * (1,2,4,7,10)[step]))


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS reservations(
        id TEXT PRIMARY KEY, provider TEXT, window TEXT, units INTEGER,
        used INTEGER, day TEXT, UNIQUE(provider,window,id))""")


def reserve(db, key, provider, units, *, window=None, **signals):
    """Use a dedicated connection. Unsettled reservations remain fully charged."""
    p = policy.load()
    if provider not in p['sources'] or type(units) is not int or units <= 0:
        raise ValueError('Reserva inválida')
    day = date.today().isoformat()
    if signals.get('quota') is None:
        window = 'tokens/'+day
    elif not window:
        return False
    else:
        window = 'quota/'+window
    count, maximum = allowance(p['budget'], **signals)
    with db:
        db.execute('BEGIN IMMEDIATE')
        n, spent = db.execute("""SELECT count(*),coalesce(sum(coalesce(used,units)),0)
            FROM reservations WHERE provider=? AND window=?""",(provider,window)).fetchone()
        if (count is not None and n >= count) or spent + units > maximum:
            return False
        # Do not switch accounting units in the middle of a day or outstanding trial.
        if db.execute("""SELECT 1 FROM reservations WHERE provider=? AND
                (used IS NULL OR (day=? AND window!=?))""",(provider,day,window)).fetchone():
            return False
        db.execute('INSERT INTO reservations VALUES(?,?,?,?,NULL,?)',
                   (key,provider,window,units,day))
    return True


def settle(db, key, used):
    if type(used) is not int or used < 0:
        raise ValueError('Consumo inválido')
    with db:
        if db.execute('UPDATE reservations SET used=? WHERE id=? AND used IS NULL AND units>=?',
                      (used,key,used)).rowcount != 1:
            raise ValueError('Reserva no conciliada. Suspender proveedor.')


# Synthetic, closed-form probes. No execution of generated code.
PROBES = {
    'E1': [('El contexto Go ya está cancelado antes de iniciar. ¿Lanzar o cancelar?', 'cancelar'),
           ('El proceso devolvió un error sin cancelación. ¿Éxito o error?', 'error')],
    'E2': [('Desde Configuración se pulsa Diagramas. ¿Qué pestaña queda activa?', 'diagramas'),
           ('CPU 0.125 a las 10:30:02. Devuelve porcentaje con coma y hora HH:MM:SS.', '12,5 % 10:30:02')],
    'E3': [('Dos hilos hacen load(0) antes de ambos store(valor+1). ¿Valor final?', '1'),
           ('¿Qué operación atómica suma sin perder incrementos en Rust?', 'fetch_add')],
    'E4': [('Se guarda el token de sesión en un log. ¿Defecto o correcto?', 'defecto'),
           ('Se oculta el token antes de registrar el evento. ¿Defecto o correcto?', 'correcto')]
}


def grade(key, answers):
    cases = PROBES[key]
    return (isinstance(answers,list) and len(answers)==len(cases)
            and all(isinstance(a,str) and a.strip().casefold()==expected
                    for a,(_,expected) in zip(answers,cases)))


def preflight(p):
    for item in p['experiments']:
        key = item['id']
        reference = [answer for _,answer in PROBES[key]]
        if not grade(key,reference) or grade(key,['?']+reference[1:]):
            raise ValueError('Control de referencia fallido')
        yield dict(id=key, checks=len(reference), status='Preprueba local correcta · sin respuesta de modelo')


# Only recognized families are used. No repository text, command lines or logs.
RECIPES = {
    'benchmark': ('Rendimiento', 'Repetir con igual carga y contrastar la mediana con la referencia.'),
    'build': ('Compilación', 'Compilar en una copia limpia y validar el artefacto esperado.'),
    'check': ('Tipos', 'Corregir el contrato sin desactivar las comprobaciones.'),
    'clippy': ('Análisis Rust', 'Eliminar la advertencia y verificar que no se añadieron exclusiones.'),
    'fmt': ('Formato', 'Normalizar formato y comprobar que la segunda ejecución no produce diferencias.'),
    'nextest': ('Aislamiento Rust', 'Ejecutar en serie y en paralelo con datos separados y comparar resultados.'),
    'playwright': ('Interacción web', 'Repetir con teclado y ratón sin tiempos de espera fijos.'),
    'test': ('Regresión', 'Reproducir primero el fallo, validar el arreglo y repetir la suite.')
}
