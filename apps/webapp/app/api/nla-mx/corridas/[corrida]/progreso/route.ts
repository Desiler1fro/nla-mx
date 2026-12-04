import { omitirParciales, validarMax, validarParciales } from '@/lib/nla-mx/corrida';
import {
  ARCHIVO_PROGRESO,
  ARCHIVO_RESULTADOS,
  infoCarpeta,
  leerPagina,
  rutaCorrida,
  validarCorrida,
} from '@/lib/nla-mx/progreso';
import type { RespuestaProgreso } from '@/lib/nla-mx/tipos';
import { promises as fs } from 'fs';
import path from 'path';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const SIN_CACHE = { 'Cache-Control': 'no-store' };

function json(cuerpo: unknown, status: number) {
  return Response.json(cuerpo, { status, headers: SIN_CACHE });
}

async function esCarpeta(ruta: string): Promise<boolean> {
  try {
    return (await fs.stat(ruta)).isDirectory();
  } catch {
    return false;
  }
}

async function tamano(ruta: string): Promise<number | null> {
  try {
    return (await fs.stat(ruta)).size;
  } catch {
    return null;
  }
}

/**
 * GET /api/nla-mx/corridas/<corrida>/progreso?desde=<byte>&parciales=<modo>&max=<bytes>.
 * Solo acepta ids, nunca rutas. parciales=omitir_si_final descarta los eventos parcial solo si la
 * corrida ya cerro (terminada o error); max limita los bytes leidos por respuesta (paginacion).
 */
export async function GET(request: Request, { params }: { params: Promise<{ corrida: string }> }) {
  const { corrida } = await params;
  if (!validarCorrida(corrida)) {
    return json({ error: 'Id de corrida invalido' }, 400);
  }
  const consulta = new URL(request.url).searchParams;
  const desdeTexto = consulta.get('desde') ?? '0';
  if (!/^\d+$/.test(desdeTexto) || !Number.isSafeInteger(Number(desdeTexto))) {
    return json({ error: 'desde debe ser un entero >= 0' }, 400);
  }
  const desde = Number(desdeTexto);
  const modo = validarParciales(consulta.get('parciales'));
  if (modo === null) {
    return json({ error: 'parciales debe ser incluir u omitir_si_final' }, 400);
  }
  const max = validarMax(consulta.get('max'));
  if (max === null) {
    return json({ error: 'max debe ser un entero entre 65536 y 67108864' }, 400);
  }

  const carpeta = rutaCorrida(corrida);
  if (!(await esCarpeta(carpeta))) {
    return json({ error: 'La corrida no existe' }, 404);
  }
  const rutaProgreso = path.join(carpeta, ARCHIVO_PROGRESO);
  const tam = await tamano(rutaProgreso);
  if (tam === null) {
    const hayResultados = (await tamano(path.join(carpeta, ARCHIVO_RESULTADOS))) !== null;
    return json({ motivo: hayResultados ? 'formato_anterior' : 'sin_datos' }, 404);
  }
  if (desde > tam) {
    return json({ error: `desde supera el tamano del archivo (${tam})` }, 400);
  }

  // El estado sale de la primera linea y la cola; decide si se filtran los parciales.
  const { estado } = await infoCarpeta(carpeta, new Date());
  const filtro_parciales = omitirParciales(modo, estado);
  const pagina = await leerPagina(rutaProgreso, desde, { max, omitirParciales: filtro_parciales });
  const cuerpo: RespuestaProgreso = { ...pagina, estado, filtro_parciales };
  return json(cuerpo, 200);
}
