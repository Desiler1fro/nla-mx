// Marcas de una ficha de token: posiciones de brazo_inicio.posiciones y, en v3, las nulas de
// brazo_inicio.v3.nulas. Solo pertenencia, sin calculos.
import type { NulaV3, PosicionesMarcadas } from './tipos';

export type Marca = 'lineaBase' | 'ventana' | 'tw' | 'g1' | 'g3' | 'nula';

export const ORDEN_MARCAS: readonly Marca[] = ['lineaBase', 'ventana', 'tw', 'g1', 'g3', 'nula'];

export function marcasDe(posicion: number, p: PosicionesMarcadas, nulas: readonly NulaV3[] = []): Marca[] {
  const marcas: Marca[] = [];
  if (p.linea_base === posicion) marcas.push('lineaBase');
  if (p.ventana.includes(posicion)) marcas.push('ventana');
  if (p.tw === posicion) marcas.push('tw');
  if (p.g1 === posicion) marcas.push('g1');
  if (p.g3 === posicion) marcas.push('g3');
  if (nulas.some((n) => n.posicion === posicion)) marcas.push('nula');
  return marcas;
}
