"""Evaluate comparable pilot evidence locally. Never mutate assignments."""
import json
import math
import sys

from audit.policy import load


def evaluate(*, risk, pairs=0, critical=False, serious=0, security=False,
             infrastructure=False, contradictory=False, sustained=False,
             consumption_pct=None, acceptance_drop_pp=None, quality_ok=False,
             independent_review=False, policy=None):
    p = policy or load()
    guard = p['guard']
    level = p['risks'].index(risk)
    minimum = p['minimumPairs'][level]
    if any(type(x) is not bool for x in (critical, security, infrastructure, contradictory,
                                          sustained, quality_ok, independent_review)):
        raise ValueError('Se requieren indicadores booleanos')
    if any(type(x) is not int or x < 0 for x in (pairs, serious)):
        raise ValueError('Recuentos inválidos')
    for value in (consumption_pct, acceptance_drop_pp):
        if value is not None and (type(value) not in (int,float) or not math.isfinite(value)
                                  or value < -100):
            raise ValueError('Variación inválida')
    if acceptance_drop_pp is not None and acceptance_drop_pp > 100:
        raise ValueError('Descenso imposible')

    def result(action, reason):
        return dict(action=action, reason=reason, minimumPairs=minimum,
                    investigateInfrastructure=infrastructure, investigateSecurity=security,
                    simulation=True)

    # Incident counts must already exclude unrelated infrastructure failures.
    if critical or serious >= guard['serious']:
        return result('revertir','Fallos atribuibles al cambio')
    if security:
        return result('suspender','Posible problema de seguridad o integridad')
    if infrastructure:
        return result('investigar','Excluir la incidencia y repetir en condiciones comparables')
    if contradictory or pairs < minimum:
        return result('congelar','Evidencia insuficiente o contradictoria')
    if acceptance_drop_pp is not None and acceptance_drop_pp > guard['acceptancePoints']:
        return result('revertir','Descenso de aceptación inicial')
    if sustained and consumption_pct is not None and consumption_pct > guard['consumption']:
        return result('suspender','Aumento sostenido de consumo')
    if acceptance_drop_pp is None or consumption_pct is None or not quality_ok:
        return result('congelar','Faltan métricas o calidad verificada')
    if risk in ('alto','crítico') and not independent_review:
        return result('congelar','Falta revisión independiente')
    target = guard['minSavings'][level]
    if target is not None and -consumption_pct >= target:
        return result('proponer','Ahorro suficiente para revisión humana')
    return result('evaluar','Revisar calidad, tiempo y coste con el propietario')


if __name__ == '__main__':
    try:
        print(json.dumps(evaluate(**json.load(sys.stdin), policy=load()), ensure_ascii=False))
    except (TypeError, ValueError) as exc:
        sys.exit(str(exc))
