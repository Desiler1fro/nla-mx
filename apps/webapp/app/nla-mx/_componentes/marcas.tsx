'use client';

import { ORDEN_MARCAS, type Marca } from '@/lib/nla-mx/marcas';
import { useTextos } from './idioma';

export { marcasDe, type Marca } from '@/lib/nla-mx/marcas';

// Clases por marca; las fichas combinan las de todas sus marcas.
export const ESTILO_MARCA: Record<Marca, string> = {
  lineaBase: 'bg-slate-200',
  ventana: 'bg-amber-100',
  tw: 'font-bold border-b-2 border-amber-600',
  g1: 'outline outline-1 outline-violet-500',
  g3: 'outline outline-1 outline-teal-500',
  nula: 'border border-dashed border-slate-500',
};

export function Leyenda() {
  const t = useTextos();
  return (
    <div className="flex flex-wrap gap-3 text-xs text-slate-600">
      {ORDEN_MARCAS.map((m) => (
        <span key={m} className="flex items-center gap-1">
          <span className={`inline-block rounded px-1.5 font-serif ${ESTILO_MARCA[m]}`}>a</span>
          {t.leyenda[m]}
        </span>
      ))}
    </div>
  );
}
