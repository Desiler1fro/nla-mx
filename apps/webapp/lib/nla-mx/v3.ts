// Explorador del criterio v3: solo busquedas sobre lo que escribio el pipeline en
// progreso.jsonl. Ninguna funcion hace aritmetica con las metricas (c, n, diferencia, D):
// se devuelven tal como llegan en brazo_inicio.v3, brazo_fin.cuentas, par_fin.v3 y fin.
import type {
  CuentaPosicion,
  Detector,
  DiferenciaTw,
  DVentana,
  EventoBrazoFin,
  EventoBrazoInicio,
  EventoFin,
  EventoInicio,
  EventoParFin,
  NulaV3,
} from './tipos';

export const DETECTORES: readonly Detector[] = ['estricto', 'amplio'];

// Brazos por los que el piloto hace la llamada extra de 8.2 (una por brazo, fuera de s).
const BRAZOS_LLAMADA_EXTRA = 2;

export function esV3(inicio: EventoInicio | null | undefined): boolean {
  return Boolean(inicio?.opciones_v3) || (inicio?.criterio_version ?? '').startsWith('v3');
}

/**
 * Posiciones medidas de un brazo: las enviadas y, en v3, todas las de v3.posiciones (incluye las
 * nula_extra, que no estan en posiciones_enviadas). En v2 son las enviadas.
 */
export function posicionesMedidas(inicio: EventoBrazoInicio): number[] {
  const todas = new Set<number>(inicio.posiciones_enviadas);
  for (const p of Object.keys(inicio.v3?.posiciones ?? {})) todas.add(Number(p));
  return [...todas].sort((a, b) => a - b);
}

export function estaMedida(inicio: EventoBrazoInicio, posicion: number): boolean {
  return posicionesMedidas(inicio).includes(posicion);
}

/** Clases de la posicion segun el plan v3 (tw, ventana, g1, nula_lb, nula_g3, nula_extra, perfil). */
export function clasesDe(inicio: EventoBrazoInicio, posicion: number): string[] {
  return inicio.v3?.posiciones?.[String(posicion)]?.clases ?? [];
}

export function nulasDe(inicio: EventoBrazoInicio): NulaV3[] {
  return inicio.v3?.nulas ?? [];
}

export function nulaDe(inicio: EventoBrazoInicio, posicion: number): NulaV3 | null {
  return nulasDe(inicio).find((n) => n.posicion === posicion) ?? null;
}

/** c y n de una posicion, tal como vienen en brazo_fin.cuentas. */
export function cuentasDe(fin: EventoBrazoFin | null, posicion: number): CuentaPosicion | null {
  return fin?.cuentas?.[String(posicion)] ?? null;
}

/** Bloque tw de par_fin.v3 para un detector, sin tocar (c_cue, c_neutro, diferencia = Δc, D...). */
export function resumenTw(fin: EventoParFin | null, detector: Detector): DiferenciaTw | null {
  return fin?.v3?.[detector]?.tw ?? null;
}

/** D_ventana de par_fin.v3 (referencia 8.9), sin tocar. */
export function ventanaDe(fin: EventoParFin | null, detector: Detector): DVentana | null {
  return fin?.v3?.[detector]?.D_ventana ?? null;
}

/** Llamadas extra de 8.2 que pidio la corrida: una por brazo si hubo --llamada-extra-9. */
export function llamadasExtra(inicio: EventoInicio | null | undefined): number {
  return inicio?.opciones_v3?.llamada_extra_9 ? BRAZOS_LLAMADA_EXTRA : 0;
}

export type Contador = {
  // Llamadas a /explain: las del evento fin si ya cerro, si no las de las muestras recibidas.
  llamadas: number;
  esperadas: number | null;
  // true si llamadas viene de fin.llamadas_explain_realizadas.
  definitivo: boolean;
  // Llamadas extra de 8.2 incluidas en esperadas, que no emiten evento muestra.
  extra: number;
  muestras: number;
};

export function contadorLlamadas(
  inicio: EventoInicio | null,
  fin: EventoFin | null,
  muestrasRecibidas: number,
  llamadasRecibidas: number,
): Contador {
  const realizadas = fin?.llamadas_explain_realizadas;
  return {
    llamadas: typeof realizadas === 'number' ? realizadas : llamadasRecibidas,
    esperadas: inicio?.llamadas_explain_esperadas ?? null,
    definitivo: typeof realizadas === 'number',
    extra: llamadasExtra(inicio),
    muestras: muestrasRecibidas,
  };
}

export type EtiquetaPar =
  | { tipo: 'pendiente' }
  | { tipo: 'parada'; parada: string }
  | { tipo: 'v3'; diferencia: number; supera_umbral: boolean | null }
  | { tipo: 'v2'; D_estricto: number | null; D_amplio: number | null };

/** Lo que muestra la lista de pares para un par cerrado. Nunca lanza con D nulo. */
export function etiquetaPar(fin: EventoParFin | null): EtiquetaPar {
  if (!fin) return { tipo: 'pendiente' };
  if (fin.parada) return { tipo: 'parada', parada: fin.parada };
  const tw = resumenTw(fin, 'estricto');
  if (tw) return { tipo: 'v3', diferencia: tw.diferencia, supera_umbral: tw.supera_umbral };
  return { tipo: 'v2', D_estricto: fin.D_estricto ?? null, D_amplio: fin.D_amplio ?? null };
}
