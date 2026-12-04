'use client';

import { guardarIdioma, IDIOMA_POR_OMISION, IDIOMAS, leerIdioma, type Idioma } from '@/lib/nla-mx/idioma';
import { textosDe, type Textos } from '@/lib/nla-mx/textos';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

type ValorIdioma = { idioma: Idioma; cambiar: (idioma: Idioma) => void };

const ContextoIdioma = createContext<ValorIdioma>({ idioma: IDIOMA_POR_OMISION, cambiar: () => {} });

function almacen() {
  return window.localStorage;
}

/**
 * Idioma de la interfaz. El servidor y el primer render del cliente van en espanol; la preferencia
 * guardada se aplica despues de montar, para no desajustar la hidratacion.
 */
export function ProveedorIdioma({ children }: { children: ReactNode }) {
  const [idioma, setIdioma] = useState<Idioma>(IDIOMA_POR_OMISION);

  useEffect(() => {
    setIdioma(leerIdioma(almacen));
  }, []);

  const cambiar = useCallback((nuevo: Idioma) => {
    setIdioma(nuevo);
    guardarIdioma(almacen, nuevo);
  }, []);

  const valor = useMemo(() => ({ idioma, cambiar }), [idioma, cambiar]);
  return (
    <ContextoIdioma.Provider value={valor}>
      <div lang={idioma}>{children}</div>
    </ContextoIdioma.Provider>
  );
}

export function useIdioma(): ValorIdioma {
  return useContext(ContextoIdioma);
}

export function useTextos(): Textos {
  return textosDe(useIdioma().idioma);
}

export function SelectorIdioma() {
  const { idioma, cambiar } = useIdioma();
  const t = useTextos();
  return (
    <div role="group" aria-label={t.idioma} className="inline-flex overflow-hidden rounded border border-slate-300 text-xs">
      {IDIOMAS.map((i) => (
        <button
          key={i}
          type="button"
          aria-pressed={idioma === i}
          onClick={() => cambiar(i)}
          className={`px-2 py-0.5 font-medium uppercase ${
            idioma === i ? 'bg-slate-700 text-white' : 'bg-white text-slate-600 hover:bg-slate-100'
          }`}
        >
          {i}
        </button>
      ))}
    </div>
  );
}
