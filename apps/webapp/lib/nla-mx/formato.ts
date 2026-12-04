// Solo presentacion: s_t, Delta y D con 2 decimales fijos al mostrarlos. El valor que llega en
// brazo_fin y par_fin no se modifica ni se recalcula.
import { TEXTOS_ES } from './textos';

// Glifo de valor ausente: el mismo de la interfaz (igual en los dos idiomas).
export const SIN_VALOR = TEXTOS_ES.noEnviada;

export function dosDecimales(valor: number): string {
  return valor.toFixed(2);
}

/** Como dosDecimales, pero un valor ausente (D nulo por la parada 3.6) se muestra con un guion. */
export function dosDecimalesONulo(valor: number | null | undefined): string {
  return typeof valor === 'number' && Number.isFinite(valor) ? dosDecimales(valor) : SIN_VALOR;
}

/** Entero tal cual (cuentas c y n); guion si falta. */
export function entero(valor: number | null | undefined): string {
  return typeof valor === 'number' && Number.isFinite(valor) ? String(valor) : SIN_VALOR;
}

/** Bytes como MB con un decimal, para el aviso de carga. */
export function megabytes(bytes: number): string {
  return (bytes / (1024 * 1024)).toFixed(1);
}
