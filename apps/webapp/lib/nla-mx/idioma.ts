// Idioma de la interfaz (ES/EN). Espanol por omision. La preferencia vive en localStorage y todo
// acceso va dentro de try/catch: sin almacenamiento, con almacenamiento bloqueado o con un valor
// invalido, se vuelve a espanol sin lanzar.

export const IDIOMAS = ['es', 'en'] as const;
export type Idioma = (typeof IDIOMAS)[number];

export const IDIOMA_POR_OMISION: Idioma = 'es';
export const CLAVE_IDIOMA = 'nla-mx:idioma';

export type Almacen = Pick<Storage, 'getItem' | 'setItem'>;

// Se pasa una funcion porque leer window.localStorage puede lanzar por si solo.
export type ObtenerAlmacen = () => Almacen | null | undefined;

export function esIdioma(x: unknown): x is Idioma {
  return typeof x === 'string' && (IDIOMAS as readonly string[]).includes(x);
}

export function leerIdioma(obtener: ObtenerAlmacen): Idioma {
  try {
    const valor = obtener()?.getItem(CLAVE_IDIOMA);
    return esIdioma(valor) ? valor : IDIOMA_POR_OMISION;
  } catch {
    return IDIOMA_POR_OMISION;
  }
}

/** Guarda la preferencia; devuelve false si no se pudo (sin lanzar). */
export function guardarIdioma(obtener: ObtenerAlmacen, idioma: Idioma): boolean {
  try {
    const almacen = obtener();
    if (!almacen) return false;
    almacen.setItem(CLAVE_IDIOMA, idioma);
    return true;
  } catch {
    return false;
  }
}
