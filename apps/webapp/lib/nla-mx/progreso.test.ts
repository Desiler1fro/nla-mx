import { promises as fs } from 'fs';
import os from 'os';
import path from 'path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { estadoCorrida, validarCorrida } from './corrida';
import { leerDesde, listarCorridas, parsearLineas, rutaCorrida } from './progreso';
import { estadoInicial, muestraEnCurso, reducirTodos } from './reducir';
import { eventosSinteticos } from './__fixtures__/eventos';

let tmp: string;

beforeEach(async () => {
  tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'nla-mx-'));
});

afterEach(async () => {
  await fs.rm(tmp, { recursive: true, force: true });
});

describe('validarCorrida', () => {
  it('acepta ids validos', () => {
    for (const id of ['2026-10-05_tramo', 'a', 'A'.repeat(64), 'x-y_z']) expect(validarCorrida(id)).toBe(true);
  });
  it('rechaza vacios, rutas y caracteres fuera de la regla', () => {
    for (const id of ['', 'A'.repeat(65), '../x', 'a/b', '..', '.', 'a b', 'ñ', 'a.b', 'x%2F..']) {
      expect(validarCorrida(id)).toBe(false);
    }
    expect(validarCorrida(undefined)).toBe(false);
    expect(validarCorrida(12)).toBe(false);
  });
  it('rutaCorrida no sale de la carpeta base', () => {
    expect(rutaCorrida('ok', tmp)).toBe(path.join(tmp, 'ok'));
    expect(() => rutaCorrida('../x', tmp)).toThrow();
  });
});

describe('leerDesde', () => {
  it('devuelve solo lineas completas, excluye la incompleta y avanza el byte', async () => {
    const ruta = path.join(tmp, 'progreso.jsonl');
    const l1 = JSON.stringify({ formato: 1, seq: 0, t: 'x', evento: 'inicio' }) + '\n';
    const l2 = JSON.stringify({ formato: 1, seq: 1, t: 'x', evento: 'parcial', texto: 'México ñ' }) + '\n';
    const media = '{"formato": 1, "seq": 2, "t"';
    await fs.writeFile(ruta, l1 + l2 + media);

    const a = await leerDesde(ruta, 0);
    expect(a.eventos.map((e) => e.seq)).toEqual([0, 1]);
    expect(a.errores).toEqual([]);
    expect(a.siguiente).toBe(Buffer.byteLength(l1 + l2));
    expect(a.tamano).toBe(Buffer.byteLength(l1 + l2 + media));

    // Se completa la linea: la siguiente lectura la devuelve, desde el byte anterior.
    await fs.appendFile(ruta, ': "x", "evento": "fin"}\n');
    const b = await leerDesde(ruta, a.siguiente);
    expect(b.eventos.map((e) => e.seq)).toEqual([2]);
    const c = await leerDesde(ruta, b.siguiente);
    expect(c.eventos).toEqual([]);
    expect(c.siguiente).toBe(b.siguiente);
  });

  it('reporta una linea invalida sin lanzar excepcion', async () => {
    const ruta = path.join(tmp, 'progreso.jsonl');
    const buena = JSON.stringify({ formato: 1, seq: 0, t: 'x', evento: 'inicio' }) + '\n';
    await fs.writeFile(ruta, buena + 'no es json\n' + '{"sin": "evento"}\n');
    const r = await leerDesde(ruta, 0);
    expect(r.eventos).toHaveLength(1);
    expect(r.errores).toHaveLength(2);
    expect(r.errores[0].byte).toBe(Buffer.byteLength(buena));
    expect(parsearLineas(Buffer.from('}\n'), 10).errores[0].byte).toBe(10);
  });

  it('rechaza un byte fuera de rango', async () => {
    const ruta = path.join(tmp, 'progreso.jsonl');
    await fs.writeFile(ruta, '');
    await expect(leerDesde(ruta, 5)).rejects.toThrow(RangeError);
  });
});

describe('reducir', () => {
  it('organiza pares, brazos, muestras y el ultimo parcial no vacio', () => {
    const v = reducirTodos(estadoInicial(), eventosSinteticos());
    expect(v.inicio?.llamadas_explain_esperadas).toBe(4);
    expect(v.ordenPares).toEqual(['p-1']);
    expect(v.muestrasRecibidas).toBe(4);
    const par = v.pares['p-1'];
    expect(par.fin).toMatchObject({ D_estricto: 1, D_amplio: 1 });
    for (const b of ['cue', 'neutro'] as const) {
      expect(Object.keys(par.brazos[b].muestras)).toEqual(['0', '1']);
      expect(par.brazos[b].parciales[1][3]).toBe('País');
      expect(par.brazos[b].inicio?.tramo_usuario).toEqual([1, 2, 3, 4]);
    }
    // s_t y Delta tal como llegan en brazo_fin; no se recalculan.
    expect(par.brazos.cue.fin?.s_estricto['3']).toBe(1);
    expect(par.brazos.cue.fin?.delta_estricto).toBe(1);
    expect(v.fin?.duracion_s).toBe(10);
    expect(muestraEnCurso(par.brazos.cue)).toBeNull();
  });

  it('ignora parciales vacios, eventos repetidos y conserva la muestra en curso', () => {
    const ev = eventosSinteticos();
    // Hasta el segundo parcial de la muestra 0 del brazo cue.
    const parcial = reducirTodos(estadoInicial(), ev.slice(0, 4));
    expect(parcial.pares['p-1'].brazos.cue.parciales[0][3]).toBe('Pa');
    expect(muestraEnCurso(parcial.pares['p-1'].brazos.cue)).toBe(0);
    const vacio = reducirTodos(estadoInicial(), ev.slice(0, 3));
    expect(vacio.pares['p-1'].brazos.cue.parciales[0]).toBeUndefined();
    const doble = reducirTodos(reducirTodos(estadoInicial(), ev), ev);
    expect(doble.muestrasRecibidas).toBe(4);
  });
});

describe('estadoCorrida', () => {
  const ahora = new Date('2026-10-05T17:00:00.000-06:00');
  const hace = (min: number) => new Date(ahora.getTime() - min * 60_000);
  const base = { hayProgreso: true, hayResultados: false, cierre: null, ultimaActividad: hace(1) } as const;

  it('corriendo', () => expect(estadoCorrida(base, ahora)).toBe('corriendo'));
  it('terminada', () => expect(estadoCorrida({ ...base, cierre: 'fin', ultimaActividad: hace(60) }, ahora)).toBe('terminada'));
  it('error', () => expect(estadoCorrida({ ...base, cierre: 'error' }, ahora)).toBe('error'));
  it('detenida_sin_cierre', () => {
    expect(estadoCorrida({ ...base, ultimaActividad: hace(11) }, ahora)).toBe('detenida_sin_cierre');
    expect(estadoCorrida({ ...base, ultimaActividad: hace(9) }, ahora)).toBe('corriendo');
  });
  it('formato_anterior', () =>
    expect(estadoCorrida({ ...base, hayProgreso: false, hayResultados: true }, ahora)).toBe('formato_anterior'));
  it('sin_datos', () =>
    expect(estadoCorrida({ ...base, hayProgreso: false, hayResultados: false }, ahora)).toBe('sin_datos'));
});

describe('listarCorridas', () => {
  it('lista carpetas con id valido, con estado y pares, de la mas reciente a la mas antigua', async () => {
    const escribir = async (id: string, archivos: Record<string, string>, mtime: Date) => {
      await fs.mkdir(path.join(tmp, id));
      for (const [nombre, contenido] of Object.entries(archivos)) {
        const ruta = path.join(tmp, id, nombre);
        await fs.writeFile(ruta, contenido);
        await fs.utimes(ruta, mtime, mtime);
      }
      await fs.utimes(path.join(tmp, id), mtime, mtime);
    };
    const jsonl = eventosSinteticos().map((e) => JSON.stringify(e)).join('\n') + '\n';
    await escribir('nueva', { 'progreso.jsonl': jsonl, 'resultados.json': '{}' }, new Date('2026-10-05T12:00:00Z'));
    await escribir('vieja', { 'resultados.json': JSON.stringify({ pares: [{ id: 'a' }, { id: 'b' }] }) }, new Date('2026-10-02T12:00:00Z'));
    await escribir('vacia', {}, new Date('2026-10-01T12:00:00Z'));
    await fs.mkdir(path.join(tmp, 'id invalido'));
    await fs.writeFile(path.join(tmp, 'consola-x.txt'), '');

    const lista = await listarCorridas(tmp, new Date('2026-10-06T00:00:00Z'));
    expect(lista.map((c) => [c.id, c.estado])).toEqual([
      ['nueva', 'terminada'],
      ['vieja', 'formato_anterior'],
      ['vacia', 'sin_datos'],
    ]);
    expect(lista[0].pares).toEqual(['p-1']);
    expect(lista[1].pares).toEqual(['a', 'b']);
  });
});
