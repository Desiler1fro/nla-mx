'use client';

import { dosDecimalesONulo } from '@/lib/nla-mx/formato';
import type { EstadoVista } from '@/lib/nla-mx/reducir';
import type { Textos } from '@/lib/nla-mx/textos';
import { etiquetaPar } from '@/lib/nla-mx/v3';
import { useTextos } from './idioma';

function etapa(vista: EstadoVista, id: string, t: Textos): string {
  const par = vista.pares[id];
  if (par?.fin) return t.parTerminado;
  if (par?.brazos.cue.inicio || par?.brazos.neutro.inicio) return t.parEnCurso;
  return t.parPendiente;
}

export function ListaPares({
  vista,
  elegido,
  onElegir,
}: {
  vista: EstadoVista;
  elegido: string | null;
  onElegir: (id: string) => void;
}) {
  const t = useTextos();
  return (
    <nav className="flex flex-col gap-1">
      <h2 className="mb-1 text-xs font-semibold uppercase text-slate-500">{t.pares}</h2>
      {vista.ordenPares.map((id) => {
        const e = etiquetaPar(vista.pares[id]?.fin ?? null);
        return (
          <button
            key={id}
            type="button"
            onClick={() => onElegir(id)}
            className={`rounded px-2 py-1.5 text-left text-sm hover:bg-slate-100 ${
              elegido === id ? 'bg-sky-50 ring-1 ring-sky-300' : ''
            }`}
          >
            <div className="font-mono">{id}</div>
            <div className="text-xs text-slate-500">{etapa(vista, id, t)}</div>
            {e.tipo === 'parada' && <div className="mt-0.5 text-xs text-amber-700">{t.parParada(e.parada)}</div>}
            {e.tipo === 'v3' && (
              <div className="mt-0.5 font-mono text-xs">
                {t.deltaCEstricto} = {e.diferencia}
                {e.supera_umbral === true && (
                  <span className="ml-1 rounded bg-rose-100 px-1 text-rose-800">{t.superaC}</span>
                )}
              </div>
            )}
            {e.tipo === 'v2' && (
              <div className="mt-0.5 font-mono text-xs">
                {t.dEstricto} = {dosDecimalesONulo(e.D_estricto)}
                <br />
                {t.dAmplio} = {dosDecimalesONulo(e.D_amplio)}
              </div>
            )}
          </button>
        );
      })}
    </nav>
  );
}
