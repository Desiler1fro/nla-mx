// M1: lectura de la lista (primera linea y cola) y paginas por streaming con filtro de parciales.
import { promises as fs } from 'fs';
import os from 'os';
import path from 'path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { BLOQUE_CABEZA, estadoCorrida, VENTANA_COLA } from './corrida';
import { comoJsonl, eventosV3 } from './__fixtures__/eventos-v3';
import { infoCarpeta, leerCabeza, leerCola, leerDesde, leerPagina, listarCorridas, resumirEventos } from './progreso';
import type { Evento } from './tipos';

let tmp: string;

beforeEach(async () => {
  tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'nla-mx-lectura-'));
});

afterEach(async () => {
  await fs.rm(tmp, { recursive: true, force: true });
});

const T = '2026-11-24T10:00:00.000-06:00';

/** Lineas parcial de relleno, con seq a partir de desde, hasta pasar los bytes pedidos. */
function relleno(desde: number, bytes: number, t = T): { texto: string; n: number } {
  const lineas: string[] = [];
  let total = 0;
  let seq = desde;
  while (total < bytes) {
    const l = JSON.stringify({ formato: 1, seq: seq++, t, evento: 'parcial', par: 'p', brazo: 'cue', muestra: 0, posicion: 1, texto: 'r'.repeat(400), definitivo: false }) + '\n';
    lineas.push(l);
    total += Buffer.byteLength(l);
  }
  return { texto: lineas.join(''), n: lineas.length };
}

const linea = (o: object) => JSON.stringify(o) + '\n';
const inicio = (seq = 0, t = T) => linea({ formato: 1, seq, t, evento: 'inicio', corrida: 'x', criterio_version: 'v3-2026-10-30', pares_incluidos: ['a', 'b'], filtro_only: null, llamadas_explain_esperadas: 2 });

async function escribir(nombre: string, contenido: string): Promise<string> {
  const ruta = path.join(tmp, nombre);
  await fs.writeFile(ruta, contenido);
  return ruta;
}

describe('leerCabeza', () => {
  it('lee solo la primera linea aunque el archivo pase de 1 MiB', async () => {
    const r = relleno(1, 2 * 1024 * 1024);
    const ruta = await escribir('p.jsonl', inicio() + r.texto);
    const tam = (await fs.stat(ruta)).size;
    const c = await leerCabeza(ruta);
    expect(c.evento?.evento).toBe('inicio');
    expect(c.finLinea).toBe(Buffer.byteLength(inicio()));
    expect(c.bytesLeidos).toBe(BLOQUE_CABEZA);
    expect(c.bytesLeidos).toBeLessThan(tam);
  });

  it('primera linea mas larga que un bloque y archivo sin linea completa', async () => {
    const larga = linea({ formato: 1, seq: 0, t: T, evento: 'inicio', relleno: 'x'.repeat(100_000), pares_incluidos: ['a'] });
    const c = await leerCabeza(await escribir('a.jsonl', larga + inicio(1)));
    expect(c.evento?.evento).toBe('inicio');
    expect(c.finLinea).toBe(Buffer.byteLength(larga));
    const media = await leerCabeza(await escribir('b.jsonl', '{"formato": 1, "seq": 0'));
    expect(media).toMatchObject({ evento: null, finLinea: null, errores: [] });
    const ilegible = await leerCabeza(await escribir('c.jsonl', 'no es json\n'));
    expect(ilegible.evento).toBeNull();
    expect(ilegible.errores).toHaveLength(1);
  });
});

describe('leerCola', () => {
  it('encuentra fin despues de mas de 64 KiB de relleno, sin leer el archivo entero', async () => {
    const r = relleno(1, 3 * VENTANA_COLA);
    const fin = linea({ formato: 1, seq: r.n + 1, t: T, evento: 'fin', duracion_s: 1, resultados: '/x' });
    const ruta = await escribir('p.jsonl', inicio() + r.texto + fin);
    const tam = (await fs.stat(ruta)).size;
    const c = await leerCola(ruta, tam);
    expect(c.eventos[c.eventos.length - 1].evento).toBe('fin');
    expect(c.bytesLeidos).toBe(VENTANA_COLA);
    expect(resumirEventos(c.eventos).cierre).toBe('fin');
  });

  it('encuentra error y ignora una ultima linea sin \\n', async () => {
    const r = relleno(1, 2 * VENTANA_COLA);
    const err = linea({ formato: 1, seq: r.n + 1, t: T, evento: 'error', tipo: 'X', mensaje: 'y' });
    const ruta = await escribir('p.jsonl', inicio() + r.texto + err + '{"formato": 1, "seq"');
    const c = await leerCola(ruta, (await fs.stat(ruta)).size);
    expect(c.eventos[c.eventos.length - 1].evento).toBe('error');
    expect(c.errores).toEqual([]);
  });

  it('archivo mas chico que la ventana: lo lee desde el byte 0', async () => {
    const ruta = await escribir('p.jsonl', inicio() + linea({ formato: 1, seq: 1, t: T, evento: 'fin', duracion_s: 1, resultados: '/x' }));
    const c = await leerCola(ruta, (await fs.stat(ruta)).size);
    expect(c.primerByte).toBe(0);
    expect(c.eventos.map((e) => e.evento)).toEqual(['inicio', 'fin']);
  });

  it('duplica la ventana si la ultima linea es mas larga que la ventana', async () => {
    const r = relleno(1, 300 * 1024);
    const grande = linea({ formato: 1, seq: r.n + 1, t: T, evento: 'muestra', relleno: 'g'.repeat(200 * 1024) });
    const ruta = await escribir('p.jsonl', inicio() + r.texto + grande);
    const c = await leerCola(ruta, (await fs.stat(ruta)).size);
    expect(c.eventos[c.eventos.length - 1].seq).toBe(r.n + 1);
    expect(c.bytesLeidos).toBe(VENTANA_COLA + 2 * VENTANA_COLA + 4 * VENTANA_COLA);
  });
});

describe('infoCarpeta y listarCorridas con primera linea y cola', () => {
  it('dan el mismo estado que la lectura completa en los cuatro estados con progreso', async () => {
    const ahora = new Date('2026-11-24T11:00:00.000-06:00');
    const reciente = '2026-11-24T10:58:00.000-06:00';
    const viejo = '2026-11-24T10:00:00.000-06:00';
    const casos: Record<string, string> = {};
    const r = relleno(1, 2 * VENTANA_COLA);
    casos.terminada = inicio() + r.texto + linea({ formato: 1, seq: r.n + 1, t: viejo, evento: 'fin', duracion_s: 1, resultados: '/x' });
    casos.conerror = inicio() + r.texto + linea({ formato: 1, seq: r.n + 1, t: viejo, evento: 'error', tipo: 'X', mensaje: 'y' });
    casos.corriendo = inicio(0, reciente) + relleno(1, 2 * VENTANA_COLA, reciente).texto;
    casos.detenida = inicio(0, viejo) + relleno(1, 2 * VENTANA_COLA, viejo).texto;
    for (const [id, contenido] of Object.entries(casos)) {
      await fs.mkdir(path.join(tmp, id));
      await fs.writeFile(path.join(tmp, id, 'progreso.jsonl'), contenido);
    }
    const lista = await listarCorridas(tmp, ahora);
    const porId = Object.fromEntries(lista.map((c) => [c.id, c]));
    for (const id of Object.keys(casos)) {
      const completo = await leerDesde(path.join(tmp, id, 'progreso.jsonl'), 0);
      const esperado = estadoCorrida({ hayProgreso: true, hayResultados: false, ...resumirEventos(completo.eventos) }, ahora);
      expect(porId[id].estado).toBe(esperado);
      expect(porId[id].pares).toEqual(['a', 'b']);
    }
    expect(porId.terminada.estado).toBe('terminada');
    expect(porId.conerror.estado).toBe('error');
    expect(porId.corriendo.estado).toBe('corriendo');
    expect(porId.detenida.estado).toBe('detenida_sin_cierre');
  });

  it('no cuenta dos veces una primera linea ilegible si la cola la incluye', async () => {
    await fs.mkdir(path.join(tmp, 'x'));
    await fs.writeFile(path.join(tmp, 'x', 'progreso.jsonl'), 'no es json\n' + linea({ formato: 1, seq: 1, t: T, evento: 'fin', duracion_s: 1, resultados: '/x' }));
    const info = await infoCarpeta(path.join(tmp, 'x'), new Date());
    expect(info.errores_lectura).toBe(1);
    expect(info.estado).toBe('terminada');
    expect(info.inicio).toBeNull();
  });

  it('una subcarpeta real con progreso.jsonl enlazado se lista; una subcarpeta enlace no', async () => {
    const fuera = await fs.mkdtemp(path.join(os.tmpdir(), 'nla-mx-evidencia-'));
    try {
      const evid = path.join(fuera, 'progreso.jsonl');
      await fs.writeFile(evid, comoJsonl(eventosV3()));
      const base = path.join(tmp, 'vista');
      await fs.mkdir(path.join(base, 'real'), { recursive: true });
      await fs.symlink(evid, path.join(base, 'real', 'progreso.jsonl'));
      await fs.symlink(fuera, path.join(base, 'enlace'));
      const lista = await listarCorridas(base, new Date());
      expect(lista.map((c) => [c.id, c.estado])).toEqual([['real', 'terminada']]);
    } finally {
      await fs.rm(fuera, { recursive: true, force: true });
    }
  });
});

describe('leerPagina', () => {
  it('omite los parcial cuando se pide, con el conteo y sin tocar seq ni siguiente', async () => {
    const eventos = eventosV3();
    const ruta = await escribir('p.jsonl', comoJsonl(eventos));
    const tam = (await fs.stat(ruta)).size;
    const p = await leerPagina(ruta, 0, { omitirParciales: true });
    const parciales = eventos.filter((e) => e.evento === 'parcial');
    expect(parciales.length).toBeGreaterThan(0);
    expect(p.eventos.some((e) => e.evento === 'parcial')).toBe(false);
    expect(p.parciales_omitidos).toBe(parciales.length);
    expect(p.eventos.map((e) => e.seq)).toEqual(eventos.filter((e) => e.evento !== 'parcial').map((e) => e.seq));
    expect(p.siguiente).toBe(tam);
    expect(p.pendiente).toBe(false);
    const sin = await leerPagina(ruta, 0);
    expect(sin.eventos).toHaveLength(eventos.length);
    expect(sin.parciales_omitidos).toBe(0);
  });

  it('las paginas encadenadas por siguiente reconstruyen exactamente la lectura completa', async () => {
    const ruta = await escribir('p.jsonl', comoJsonl(eventosV3()) + relleno(100, 20_000).texto);
    const completo = await leerDesde(ruta, 0);
    const juntos: Evento[] = [];
    let desde = 0;
    let paginas = 0;
    for (;;) {
      const p = await leerPagina(ruta, desde, { max: 1500 });
      juntos.push(...p.eventos);
      paginas += 1;
      expect(p.siguiente).toBeGreaterThan(desde);
      desde = p.siguiente;
      if (!p.pendiente) break;
    }
    expect(paginas).toBeGreaterThan(3);
    expect(desde).toBe(completo.siguiente);
    expect(juntos).toEqual(completo.eventos);
  });

  it('una linea mas larga que max sale entera y la pagina avanza', async () => {
    const larga = linea({ formato: 1, seq: 0, t: T, evento: 'inicio', relleno: 'x'.repeat(5000) });
    const corta = linea({ formato: 1, seq: 1, t: T, evento: 'fin', duracion_s: 1, resultados: '/x' });
    const ruta = await escribir('p.jsonl', larga + corta);
    const a = await leerPagina(ruta, 0, { max: 100 });
    expect(a.eventos.map((e) => e.seq)).toEqual([0]);
    expect(a.siguiente).toBe(Buffer.byteLength(larga));
    expect(a.pendiente).toBe(true);
    const b = await leerPagina(ruta, a.siguiente, { max: 100 });
    expect(b.eventos.map((e) => e.seq)).toEqual([1]);
    expect(b.pendiente).toBe(false);
  });

  it('desde en medio de una linea: esa linea sale como error con su byte, como antes', async () => {
    const ruta = await escribir('p.jsonl', inicio() + linea({ formato: 1, seq: 1, t: T, evento: 'fin', duracion_s: 1, resultados: '/x' }));
    const p = await leerPagina(ruta, 5);
    expect(p.errores).toHaveLength(1);
    expect(p.errores[0].byte).toBe(5);
    expect(p.eventos.map((e) => e.seq)).toEqual([1]);
  });
});
