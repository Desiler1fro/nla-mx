// M3: selector de idioma. localStorage dentro de try/catch, espanol por omision.
import { describe, expect, it } from 'vitest';
import { CLAVE_IDIOMA, guardarIdioma, leerIdioma, type Almacen } from './idioma';
import { textosDe } from './textos';

function memoria(inicial: Record<string, string> = {}): Almacen & { datos: Record<string, string> } {
  const datos = { ...inicial };
  return {
    datos,
    getItem: (k: string) => (k in datos ? datos[k] : null),
    setItem: (k: string, v: string) => {
      datos[k] = v;
    },
  };
}

const quebrado: Almacen = {
  getItem: () => {
    throw new Error('SecurityError');
  },
  setItem: () => {
    throw new Error('QuotaExceededError');
  },
};

describe('leerIdioma', () => {
  it('espanol por omision sin almacenamiento, con almacenamiento que lanza o con valor invalido', () => {
    expect(leerIdioma(() => null)).toBe('es');
    expect(leerIdioma(() => undefined)).toBe('es');
    expect(
      leerIdioma(() => {
        throw new Error('window.localStorage bloqueado');
      }),
    ).toBe('es');
    expect(leerIdioma(() => quebrado)).toBe('es');
    expect(leerIdioma(() => memoria({ [CLAVE_IDIOMA]: 'fr' }))).toBe('es');
    expect(leerIdioma(() => memoria())).toBe('es');
  });

  it('lee en si esta guardado', () => {
    expect(leerIdioma(() => memoria({ [CLAVE_IDIOMA]: 'en' }))).toBe('en');
  });
});

describe('cambio de idioma', () => {
  it('guardar en y volver a leer da en; los textos cambian', () => {
    const m = memoria();
    expect(guardarIdioma(() => m, 'en')).toBe(true);
    expect(m.datos[CLAVE_IDIOMA]).toBe('en');
    const idioma = leerIdioma(() => m);
    expect(idioma).toBe('en');
    expect(textosDe(idioma).tituloLista).not.toBe(textosDe('es').tituloLista);
    expect(textosDe('es').estado.terminada).toBe('Terminada');
    expect(textosDe('en').estado.terminada).toBe('Finished');
    expect(guardarIdioma(() => m, 'es')).toBe(true);
    expect(leerIdioma(() => m)).toBe('es');
  });

  it('guardar con almacenamiento que lanza o ausente no lanza', () => {
    expect(() => guardarIdioma(() => quebrado, 'en')).not.toThrow();
    expect(guardarIdioma(() => quebrado, 'en')).toBe(false);
    expect(guardarIdioma(() => null, 'en')).toBe(false);
    expect(
      guardarIdioma(() => {
        throw new Error('bloqueado');
      }, 'en'),
    ).toBe(false);
  });
});
