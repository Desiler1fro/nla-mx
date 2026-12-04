import { GET as listar } from '@/app/api/nla-mx/corridas/route';
import { GET as progreso } from '@/app/api/nla-mx/corridas/[corrida]/progreso/route';
import { promises as fs } from 'fs';
import os from 'os';
import path from 'path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { eventosSinteticos } from './__fixtures__/eventos';
import { comoJsonl, eventosV3 } from './__fixtures__/eventos-v3';

let tmp: string;
const previo = process.env.NLA_MX_EXPERIMENTOS_DIR;

beforeEach(async () => {
  tmp = await fs.mkdtemp(path.join(os.tmpdir(), 'nla-mx-api-'));
  process.env.NLA_MX_EXPERIMENTOS_DIR = tmp;
  const jsonl = eventosSinteticos().map((e) => JSON.stringify(e)).join('\n') + '\n';
  await fs.mkdir(path.join(tmp, 'ok'));
  await fs.writeFile(path.join(tmp, 'ok', 'progreso.jsonl'), jsonl);
  await fs.mkdir(path.join(tmp, 'vieja'));
  await fs.writeFile(path.join(tmp, 'vieja', 'resultados.json'), '{"pares": []}');
  // Un archivo fuera de la carpeta base que un id con ../ intentaria alcanzar.
  await fs.writeFile(path.join(tmp, '..', `secreto-${path.basename(tmp)}.jsonl`), 'x\n');
});

afterEach(async () => {
  await fs.rm(path.join(tmp, '..', `secreto-${path.basename(tmp)}.jsonl`), { force: true });
  await fs.rm(tmp, { recursive: true, force: true });
  if (previo === undefined) delete process.env.NLA_MX_EXPERIMENTOS_DIR;
  else process.env.NLA_MX_EXPERIMENTOS_DIR = previo;
});

const pedirCon = (corrida: string, consulta: string) =>
  progreso(new Request(`http://localhost/api/nla-mx/corridas/${corrida}/progreso?${consulta}`), {
    params: Promise.resolve({ corrida }),
  });

const pedir = (corrida: string, desde?: string) =>
  progreso(
    new Request(`http://localhost/api/nla-mx/corridas/${encodeURIComponent(corrida)}/progreso${desde !== undefined ? `?desde=${desde}` : ''}`),
    { params: Promise.resolve({ corrida }) },
  );

describe('GET /api/nla-mx/corridas/[corrida]/progreso', () => {
  it('200 con eventos, siguiente, tamano, errores y estado', async () => {
    const res = await pedir('ok');
    expect(res.status).toBe(200);
    const cuerpo = await res.json();
    expect(cuerpo.eventos).toHaveLength(eventosSinteticos().length);
    expect(cuerpo.siguiente).toBe(cuerpo.tamano);
    expect(cuerpo.errores).toEqual([]);
    expect(cuerpo.estado).toBe('terminada');
    const despues = await (await pedir('ok', String(cuerpo.siguiente))).json();
    expect(despues.eventos).toEqual([]);
  });

  it('400 con id invalido, incluido un id con ../', async () => {
    for (const id of ['../x', '..', 'a/b', '', `../secreto-${path.basename(tmp)}`]) {
      expect((await pedir(id)).status).toBe(400);
    }
  });

  it('400 con desde invalido o mayor que el tamano', async () => {
    for (const d of ['-1', 'abc', '1.5', '', '99999999']) {
      expect((await pedir('ok', d)).status).toBe(400);
    }
  });

  it('404 si la corrida no existe o es de formato anterior', async () => {
    expect((await pedir('no-existe')).status).toBe(404);
    const vieja = await pedir('vieja');
    expect(vieja.status).toBe(404);
    expect(await vieja.json()).toEqual({ motivo: 'formato_anterior' });
  });
});

describe('GET /api/nla-mx/corridas', () => {
  it('lista las corridas con su estado', async () => {
    const res = await listar();
    expect(res.status).toBe(200);
    const { corridas } = await res.json();
    expect(corridas.map((c: { id: string; estado: string }) => [c.id, c.estado]).sort()).toEqual([
      ['ok', 'terminada'],
      ['vieja', 'formato_anterior'],
    ]);
  });
});

describe('GET progreso: parciales y paginacion (M1)', () => {
  beforeEach(async () => {
    await fs.mkdir(path.join(tmp, 'v3'));
    await fs.writeFile(path.join(tmp, 'v3', 'progreso.jsonl'), comoJsonl(eventosV3()));
    // En curso: t de hace un momento y sin fin.
    const ahora = () => new Date().toISOString();
    const vivo = eventosV3(ahora).filter((e) => e.evento !== 'fin');
    await fs.mkdir(path.join(tmp, 'vivo'));
    await fs.writeFile(path.join(tmp, 'vivo', 'progreso.jsonl'), comoJsonl(vivo));
  });

  it('omitir_si_final filtra los parcial de una corrida terminada', async () => {
    const cuerpo = await (await pedirCon('v3', 'parciales=omitir_si_final')).json();
    const total = eventosV3();
    expect(cuerpo.estado).toBe('terminada');
    expect(cuerpo.filtro_parciales).toBe(true);
    expect(cuerpo.eventos.some((e: { evento: string }) => e.evento === 'parcial')).toBe(false);
    expect(cuerpo.parciales_omitidos).toBe(total.filter((e) => e.evento === 'parcial').length);
    expect(cuerpo.siguiente).toBe(cuerpo.tamano);
    expect(cuerpo.pendiente).toBe(false);
  });

  it('sin el parametro, o con incluir, no filtra (comportamiento de antes)', async () => {
    for (const consulta of ['desde=0', 'parciales=incluir']) {
      const cuerpo = await (await pedirCon('v3', consulta)).json();
      expect(cuerpo.filtro_parciales).toBe(false);
      expect(cuerpo.parciales_omitidos).toBe(0);
      expect(cuerpo.eventos).toHaveLength(eventosV3().length);
    }
  });

  it('una corrida en curso no se filtra aunque se pida omitir_si_final', async () => {
    const cuerpo = await (await pedirCon('vivo', 'parciales=omitir_si_final')).json();
    expect(cuerpo.estado).toBe('corriendo');
    expect(cuerpo.filtro_parciales).toBe(false);
    expect(cuerpo.eventos.some((e: { evento: string }) => e.evento === 'parcial')).toBe(true);
  });

  it('max pagina por bytes y las paginas encadenadas por desde cubren todo el archivo', async () => {
    const grande = comoJsonl(eventosV3());
    const relleno = Array.from({ length: 400 }, (_, i) =>
      JSON.stringify({ formato: 1, seq: 1000 + i, t: 'x', evento: 'parcial', par: 'p', brazo: 'cue', muestra: 0, posicion: 1, texto: 'r'.repeat(300), definitivo: false }),
    ).join('\n') + '\n';
    await fs.mkdir(path.join(tmp, 'grande'));
    await fs.writeFile(path.join(tmp, 'grande', 'progreso.jsonl'), relleno + grande);
    let desde = 0;
    let paginas = 0;
    let eventos = 0;
    let omitidos = 0;
    for (;;) {
      const c = await (await pedirCon('grande', `desde=${desde}&max=65536&parciales=omitir_si_final`)).json();
      paginas += 1;
      eventos += c.eventos.length;
      omitidos += c.parciales_omitidos;
      desde = c.siguiente;
      if (!c.pendiente) {
        expect(c.siguiente).toBe(c.tamano);
        break;
      }
    }
    expect(paginas).toBeGreaterThan(1);
    const total = eventosV3();
    expect(omitidos).toBe(400 + total.filter((e) => e.evento === 'parcial').length);
    expect(eventos).toBe(total.filter((e) => e.evento !== 'parcial').length);
  });

  it('400 con parciales o max invalidos', async () => {
    for (const consulta of ['parciales=todos', 'parciales=', 'max=abc', 'max=1', 'max=65535', 'max=67108865', 'max=-5']) {
      expect((await pedirCon('v3', consulta)).status).toBe(400);
    }
    expect((await pedirCon('v3', 'max=65536')).status).toBe(200);
    expect((await pedirCon('v3', 'max=67108864')).status).toBe(200);
  });
});
