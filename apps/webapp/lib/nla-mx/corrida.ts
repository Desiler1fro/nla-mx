// Reglas sin dependencias de Node, utilizables tambien desde el navegador.
import type { EstadoCorrida } from './tipos';

// Misma regla que validar_corrida en scripts/piloto_m1_v3.py.
export const PATRON_CORRIDA = /^[A-Za-z0-9_-]{1,64}$/;

export const MINUTOS_SIN_CIERRE = 10;

export const ESTADOS_FINALES: readonly EstadoCorrida[] = ['terminada', 'error', 'detenida_sin_cierre'];

// Estados en que la API puede omitir los eventos parcial: la corrida ya cerro y no va a crecer.
// detenida_sin_cierre queda fuera porque podria reanudar si solo se atraso.
export const ESTADOS_SIN_PARCIALES: readonly EstadoCorrida[] = ['terminada', 'error'];

// Lectura de la lista: primera linea y cola de progreso.jsonl, nunca el archivo completo.
export const BLOQUE_CABEZA = 64 * 1024;
export const TOPE_CABEZA = 1024 * 1024;
export const VENTANA_COLA = 64 * 1024;
export const TOPE_COLA = 4 * 1024 * 1024;

// Paginacion de la API por bytes leidos (se corta en el primer \n despues del tope).
export const MAX_PAGINA_POR_OMISION = 8 * 1024 * 1024;
export const MAX_PAGINA_MINIMO = 64 * 1024;
export const MAX_PAGINA_MAXIMO = 64 * 1024 * 1024;

export const MODOS_PARCIALES = ['incluir', 'omitir_si_final'] as const;
export type ModoParciales = (typeof MODOS_PARCIALES)[number];

export function validarCorrida(id: unknown): id is string {
  return typeof id === 'string' && PATRON_CORRIDA.test(id);
}

/** Valor de ?parciales=; null si no es valido. Sin parametro, 'incluir'. */
export function validarParciales(texto: string | null): ModoParciales | null {
  if (texto === null) return 'incluir';
  return (MODOS_PARCIALES as readonly string[]).includes(texto) ? (texto as ModoParciales) : null;
}

/** Valor de ?max=; null si no es un entero dentro de [MAX_PAGINA_MINIMO, MAX_PAGINA_MAXIMO]. */
export function validarMax(texto: string | null): number | null {
  if (texto === null) return MAX_PAGINA_POR_OMISION;
  if (!/^\d+$/.test(texto)) return null;
  const n = Number(texto);
  return Number.isSafeInteger(n) && n >= MAX_PAGINA_MINIMO && n <= MAX_PAGINA_MAXIMO ? n : null;
}

/** Si la pagina omite los parcial: solo con el modo explicito y la corrida ya cerrada. */
export function omitirParciales(modo: ModoParciales, estado: EstadoCorrida): boolean {
  return modo === 'omitir_si_final' && ESTADOS_SIN_PARCIALES.includes(estado);
}

export type InfoCorrida = {
  hayProgreso: boolean;
  hayResultados: boolean;
  // Ultimo evento de cierre leido (fin o error), si lo hay.
  cierre: 'fin' | 'error' | null;
  // Hora del ultimo evento (campo t), o null si progreso.jsonl no tiene eventos.
  ultimaActividad: Date | null;
};

export function estadoCorrida(info: InfoCorrida, ahora: Date): EstadoCorrida {
  if (!info.hayProgreso) {
    return info.hayResultados ? 'formato_anterior' : 'sin_datos';
  }
  if (info.cierre === 'error') return 'error';
  if (info.cierre === 'fin') return 'terminada';
  if (info.ultimaActividad && ahora.getTime() - info.ultimaActividad.getTime() > MINUTOS_SIN_CIERRE * 60_000) {
    return 'detenida_sin_cierre';
  }
  return 'corriendo';
}
