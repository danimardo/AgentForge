// Executed only in a temporary directory with copied harness modules.
import { abrir, migrar } from './telemetria/esquema.mjs'
import * as proyecto from './telemetria/proyecto.mjs'
import * as tarea from './telemetria/tarea.mjs'
import { ingestar } from './registrar-modelos.mjs'
import { registrar } from './registrar-resultado.mjs'
import { writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'

const db = abrir('synthetic.sqlite')
try {
  migrar(db)
  const timestamp = new Date(2000).toISOString()
  const rutaAgente = 'synthetic.jsonl'
  writeFileSync(rutaAgente, [2000,5000].map(t=>JSON.stringify({timestamp:new Date(t).toISOString()})).join('\n'))
  const request = {id:'m1',timestamp,modelo:'claude-demo',
    presentes:{entrada:true,lectura:true,escritura:true,desglose:true,salida:true},
    tokens:{entrada:10,lectura:90,cache5m:15,cache1h:0,salida:5}}
  const medir = {UMBRAL_PROMPT_LARGO:10000,analizarTranscripcion:()=>[{inicio:timestamp,peticiones:[request]}]}
  const datos = {agent_id:'agent',session_id:'session',agent_type:'implementador',description:'[T001] demo'}
  const result = {proyecto:proyecto.PROYECTO_ID,tarea:'T001',intento:1,rol:'implementador',
    modelo:'claude-demo',esfuerzo:'medium',veredicto:'aceptado',run_id:'session:agent'}
  for(let i=0;i<2;i++){
    ingestar(db,{datos,rutaAgente,medir,proyecto,tarea})
    assert.equal(db.prepare('SELECT task_id FROM run').get().task_id,'T001')
    registrar(db,result,{ahora:()=>new Date(9000).toISOString()})
  }
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM run').get().n,1)
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM quality').get().n,1)
  assert.equal(db.prepare('SELECT COUNT(*) AS n FROM request').get().n,1)
} finally { db.close() }
