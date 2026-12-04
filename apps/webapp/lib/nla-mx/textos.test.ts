// M3: los textos en ingles cubren exactamente las mismas claves que los de espanol.
import { describe, expect, it } from 'vitest';
import { TEXTOS, TEXTOS_EN, TEXTOS_ES } from './textos';

type Forma = Record<string, unknown>;

/** Rutas de claves a cualquier profundidad, con el tipo de cada hoja (y la aridad de las funciones). */
function forma(o: Forma, prefijo = ''): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(o)) {
    const ruta = prefijo + k;
    if (typeof v === 'function') out[ruta] = `funcion/${v.length}`;
    else if (v && typeof v === 'object') Object.assign(out, forma(v as Forma, `${ruta}.`));
    else out[ruta] = typeof v;
  }
  return out;
}

function hojas(o: Forma): unknown[] {
  return Object.values(o).flatMap((v) => (v && typeof v === 'object' ? hojas(v as Forma) : [v]));
}

describe('textos ES y EN', () => {
  it('mismas claves, mismos tipos y misma aridad', () => {
    expect(forma(TEXTOS_EN)).toEqual(forma(TEXTOS_ES));
  });

  it('ninguna cadena vacia y las funciones devuelven texto', () => {
    for (const t of [TEXTOS_ES, TEXTOS_EN]) {
      for (const h of hojas(t)) {
        if (typeof h === 'string') expect(h.trim()).not.toBe('');
        if (typeof h === 'function') expect(typeof (h as (...a: unknown[]) => unknown)(1, 2)).toBe('string');
      }
    }
  });

  it('espanol por omision para lo que se resuelve en el servidor', () => {
    expect(TEXTOS).toBe(TEXTOS_ES);
    expect(TEXTOS_ES.locale).toBe('es-MX');
    expect(TEXTOS_EN.locale).toBe('en-US');
  });
});
