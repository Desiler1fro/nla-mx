// Lectura de experimentos/m1/v3/<corrida>/ en el servidor. Sin Prisma ni base de datos.
// Solo lectura: los archivos se abren en modo 'r' y nunca se escriben. La carpeta base es
// NLA_MX_EXPERIMENTOS_DIR (ver .env.example) o, sin ella, experimentos/m1/v3 del repo.
import { createReadStream, promises as fs } from 'fs';
import path from 'path';
import {
  BLOQUE_CABEZA,
  estadoCorrida,
  InfoCorrida,
  MAX_PAGINA_POR_OMISION,
  TOPE_CABEZA,
  TOPE_COLA,
  validarCorrida,
  VENTANA_COLA,
} from './corrida';
import type { ErrorLectura, EstadoCorrida, Evento, EventoInicio, Lectura, Pagina, ResumenCorrida } from './tipos';

export { estadoCorrida, validarCorrida } from './corrida';

export const ARCHIVO_PROGRESO = 'progreso.jsonl';
export const ARCHIVO_RESULTADOS = 'resultados.json';

export function carpetaBase(): string {
  return process.env.NLA_MX_EXPERIMENTOS_DIR || path.resolve(process.cwd(), '../../experimentos/m1/v3');
}

/** Carpeta de una corrida. Solo acepta ids; nunca sale de la carpeta base. */
export function rutaCorrida(id: string, base: string = carpetaBase()): string {
  if (!validarCorrida(id)) {
    throw new Error(`Id de corrida invalido: ${JSON.stringify(id)}`);
  }
  const raiz = path.resolve(base);
  const ruta = path.resolve(raiz, id);
  if (path.dirname(ruta) !== raiz) {
    throw new Error(`Id de corrida fuera de la carpeta base: ${JSON.stringify(id)}`);
  }
  return ruta;
}

function esEvento(x: unknown): x is Evento {
  return (
    typeof x === 'object' &&
    x !== null &&
    typeof (x as Evento).evento === 'string' &&
    typeof (x as Evento).seq === 'number'
  );
}

/** Una linea (sin el \n): un evento, un error de lectura o nada si esta vacia. */
function parsearLinea(linea: Buffer, byte: number): { evento?: Evento; error?: ErrorLectura } {
  const texto = linea.toString('utf8').trim();
  if (texto === '') return {};
  try {
    const obj: unknown = JSON.parse(texto);
    if (esEvento(obj)) return { evento: obj };
    return { error: { byte, mensaje: 'La linea no es un evento (faltan evento o seq)' } };
  } catch (e) {
    return { error: { byte, mensaje: e instanceof Error ? e.message : String(e) } };
  }
}

/** Separa un bloque de bytes terminado en \n en eventos y errores de lectura. */
export function parsearLineas(datos: Buffer, byteInicial: number): { eventos: Evento[]; errores: ErrorLectura[] } {
  const eventos: Evento[] = [];
  const errores: ErrorLectura[] = [];
  let inicio = 0;
  while (inicio < datos.length) {
    const fin = datos.indexOf(0x0a, inicio);
    if (fin === -1) break;
    const r = parsearLinea(datos.subarray(inicio, fin), byteInicial + inicio);
    if (r.evento) eventos.push(r.evento);
    if (r.error) errores.push(r.error);
    inicio = fin + 1;
  }
  return { eventos, errores };
}

export type OpcionesPagina = {
  // Tope aproximado de bytes leidos: la pagina termina en el primer \n despues del tope.
  max?: number;
  // Descarta los eventos parcial (solo para corridas cerradas; lo decide quien llama).
  omitirParciales?: boolean;
};

/**
 * Lee progreso.jsonl por streaming desde un byte. Devuelve solo lineas completas (terminadas
 * en \n) y el byte siguiente; una ultima linea a medio escribir queda para la proxima lectura.
 * El tamano es el del archivo al empezar: lo escrito despues queda para la pagina siguiente.
 */
export async function leerPagina(ruta: string, desde: number, opciones: OpcionesPagina = {}): Promise<Pagina> {
  const max = opciones.max ?? MAX_PAGINA_POR_OMISION;
  const omitir = opciones.omitirParciales ?? false;
  const { size } = await fs.stat(ruta);
  if (!Number.isSafeInteger(desde) || desde < 0 || desde > size) {
    throw new RangeError(`desde=${desde} fuera de rango (tamano ${size})`);
  }
  const eventos: Evento[] = [];
  const errores: ErrorLectura[] = [];
  let parciales_omitidos = 0;
  let siguiente = desde;
  let pendiente = false;
  if (desde === size) return { eventos, errores, siguiente, tamano: size, parciales_omitidos, pendiente };

  const flujo = createReadStream(ruta, { flags: 'r', start: desde, end: size - 1, highWaterMark: 1024 * 1024 });
  let resto: Buffer[] = [];
  let posTrozo = desde;
  try {
    leer: for await (const trozo of flujo as AsyncIterable<Buffer>) {
      let i = 0;
      while (i < trozo.length) {
        const nl = trozo.indexOf(0x0a, i);
        if (nl === -1) {
          resto.push(trozo.subarray(i));
          break;
        }
        const linea = resto.length ? Buffer.concat([...resto, trozo.subarray(i, nl)]) : trozo.subarray(i, nl);
        resto = [];
        const byteLinea = siguiente;
        siguiente = posTrozo + nl + 1;
        i = nl + 1;
        const r = parsearLinea(linea, byteLinea);
        if (r.error) errores.push(r.error);
        if (r.evento) {
          if (omitir && r.evento.evento === 'parcial') parciales_omitidos += 1;
          else eventos.push(r.evento);
        }
        if (siguiente - desde >= max && siguiente < size) {
          pendiente = true;
          break leer;
        }
      }
      posTrozo += trozo.length;
    }
  } finally {
    flujo.destroy();
  }
  return { eventos, errores, siguiente, tamano: size, parciales_omitidos, pendiente };
}

/** Lee progreso.jsonl desde un byte hasta el final, sin tope ni filtro (forma anterior a M1). */
export async function leerDesde(ruta: string, byte: number): Promise<Lectura> {
  const { eventos, errores, siguiente, tamano } = await leerPagina(ruta, byte, { max: Number.MAX_SAFE_INTEGER });
  return { eventos, errores, siguiente, tamano };
}

async function leerTramo(fh: fs.FileHandle, posicion: number, largo: number): Promise<Buffer> {
  const buf = Buffer.alloc(largo);
  let leidos = 0;
  while (leidos < largo) {
    // eslint-disable-next-line no-await-in-loop
    const { bytesRead } = await fh.read(buf, leidos, largo - leidos, posicion + leidos);
    if (bytesRead === 0) break;
    leidos += bytesRead;
  }
  return buf.subarray(0, leidos);
}

export type Cabeza = {
  evento: Evento | null;
  errores: ErrorLectura[];
  // Byte siguiente al \n de la primera linea, o null si no hay linea completa dentro del tope.
  finLinea: number | null;
  bytesLeidos: number;
};

/** Primera linea de progreso.jsonl (el evento inicio), por bloques y con tope. */
export async function leerCabeza(ruta: string): Promise<Cabeza> {
  const fh = await fs.open(ruta, 'r');
  try {
    const trozos: Buffer[] = [];
    let leidos = 0;
    while (leidos < TOPE_CABEZA) {
      // eslint-disable-next-line no-await-in-loop
      const trozo = await leerTramo(fh, leidos, Math.min(BLOQUE_CABEZA, TOPE_CABEZA - leidos));
      if (trozo.length === 0) break;
      const nl = trozo.indexOf(0x0a);
      if (nl !== -1) {
        trozos.push(trozo.subarray(0, nl));
        const r = parsearLinea(Buffer.concat(trozos), 0);
        return {
          evento: r.evento ?? null,
          errores: r.error ? [r.error] : [],
          finLinea: leidos + nl + 1,
          bytesLeidos: leidos + trozo.length,
        };
      }
      trozos.push(trozo);
      leidos += trozo.length;
    }
    return { evento: null, errores: [], finLinea: null, bytesLeidos: leidos };
  } finally {
    await fh.close();
  }
}

export type Cola = {
  eventos: Evento[];
  errores: ErrorLectura[];
  // Primer byte de la primera linea completa leida (tamano si no hubo ninguna).
  primerByte: number;
  bytesLeidos: number;
};

/**
 * Ultimas lineas completas de progreso.jsonl: lee una ventana al final del archivo, descarta la
 * primera linea si puede estar cortada y la ultima si no termina en \n. Si no queda ninguna
 * linea completa, duplica la ventana hasta TOPE_COLA.
 */
export async function leerCola(ruta: string, tamano: number): Promise<Cola> {
  const fh = await fs.open(ruta, 'r');
  try {
    let ventana = VENTANA_COLA;
    let bytesLeidos = 0;
    for (;;) {
      const inicio = Math.max(0, tamano - ventana);
      // eslint-disable-next-line no-await-in-loop
      const buf = await leerTramo(fh, inicio, tamano - inicio);
      bytesLeidos += buf.length;
      const ultimo = buf.lastIndexOf(0x0a);
      let desdeRel = 0;
      if (inicio > 0) {
        const primero = buf.indexOf(0x0a);
        desdeRel = primero === -1 ? buf.length : primero + 1;
      }
      if (ultimo !== -1 && desdeRel <= ultimo) {
        const { eventos, errores } = parsearLineas(buf.subarray(desdeRel, ultimo + 1), inicio + desdeRel);
        return { eventos, errores, primerByte: inicio + desdeRel, bytesLeidos };
      }
      if (inicio === 0 || ventana >= TOPE_COLA) {
        return { eventos: [], errores: [], primerByte: tamano, bytesLeidos };
      }
      ventana *= 2;
    }
  } finally {
    await fh.close();
  }
}

async function existe(ruta: string): Promise<boolean> {
  try {
    await fs.access(ruta);
    return true;
  } catch {
    return false;
  }
}

async function mtime(ruta: string): Promise<number> {
  try {
    return (await fs.stat(ruta)).mtimeMs;
  } catch {
    return 0;
  }
}

export function resumirEventos(eventos: Evento[]): Pick<InfoCorrida, 'cierre' | 'ultimaActividad'> {
  let cierre: InfoCorrida['cierre'] = null;
  for (const e of eventos) {
    if (e.evento === 'fin' || e.evento === 'error') cierre = e.evento;
  }
  const ultimo = eventos[eventos.length - 1];
  const t = ultimo ? new Date(ultimo.t) : null;
  return { cierre, ultimaActividad: t && !Number.isNaN(t.getTime()) ? t : null };
}

export type InfoCarpeta = {
  estado: EstadoCorrida;
  pares: string[];
  modificada: number;
  inicio: EventoInicio | null;
  // Lineas ilegibles en la primera linea y en la cola (sin contar dos veces si se solapan).
  errores_lectura: number;
};

/** Estado de una corrida a partir de su carpeta: primera linea y cola de progreso.jsonl. */
export async function infoCarpeta(carpeta: string, ahora: Date): Promise<InfoCarpeta> {
  const rutaProgreso = path.join(carpeta, ARCHIVO_PROGRESO);
  const rutaResultados = path.join(carpeta, ARCHIVO_RESULTADOS);
  const [hayProgreso, hayResultados] = await Promise.all([existe(rutaProgreso), existe(rutaResultados)]);
  const modificada = Math.max(await mtime(carpeta), await mtime(rutaProgreso), await mtime(rutaResultados));

  let pares: string[] = [];
  let inicio: EventoInicio | null = null;
  let errores_lectura = 0;
  let resumen: Pick<InfoCorrida, 'cierre' | 'ultimaActividad'> = { cierre: null, ultimaActividad: null };
  if (hayProgreso) {
    const tamano = (await fs.stat(rutaProgreso)).size;
    const cabeza = await leerCabeza(rutaProgreso);
    const cola = await leerCola(rutaProgreso, tamano);
    if (cabeza.evento?.evento === 'inicio') inicio = cabeza.evento;
    pares = inicio?.pares_incluidos ?? [];
    const solapan = cabeza.finLinea !== null && cola.primerByte < cabeza.finLinea;
    errores_lectura = cola.errores.length + (solapan ? 0 : cabeza.errores.length);
    const ultimos = cola.eventos.length ? cola.eventos : cabeza.evento ? [cabeza.evento] : [];
    resumen = resumirEventos(ultimos);
    if (!resumen.ultimaActividad && modificada) resumen.ultimaActividad = new Date(modificada);
  } else if (hayResultados) {
    try {
      const r = JSON.parse(await fs.readFile(rutaResultados, 'utf8')) as { pares?: { id?: string }[] };
      pares = (r.pares ?? []).map((p) => p.id).filter((id): id is string => typeof id === 'string');
    } catch {
      pares = [];
    }
  }
  const estado = estadoCorrida({ hayProgreso, hayResultados, ...resumen }, ahora);
  return { estado, pares, modificada, inicio, errores_lectura };
}

/** Corridas de la carpeta base, de la modificada mas recientemente a la mas antigua. */
export async function listarCorridas(base: string = carpetaBase(), ahora: Date = new Date()): Promise<ResumenCorrida[]> {
  let entradas;
  try {
    entradas = await fs.readdir(base, { withFileTypes: true });
  } catch {
    return [];
  }
  // Solo subcarpetas reales: una subcarpeta que es enlace simbolico no se lista (los enlaces a
  // archivos dentro de una subcarpeta real si sirven).
  const ids = entradas.filter((e) => e.isDirectory() && validarCorrida(e.name)).map((e) => e.name);
  const corridas = await Promise.all(
    ids.map(async (id) => {
      const info = await infoCarpeta(rutaCorrida(id, base), ahora);
      return {
        id,
        estado: info.estado,
        pares: info.pares,
        modificada: new Date(info.modificada).toISOString(),
        errores_lectura: info.errores_lectura,
        orden: info.modificada,
      };
    }),
  );
  corridas.sort((a, b) => b.orden - a.orden || b.id.localeCompare(a.id));
  return corridas.map(({ orden: _orden, ...resto }) => resto);
}
