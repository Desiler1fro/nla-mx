'use client';

import { dosDecimalesONulo, entero } from '@/lib/nla-mx/formato';
import type { EstadoPar } from '@/lib/nla-mx/reducir';
import type { Textos } from '@/lib/nla-mx/textos';
import { DETECTORES, resumenTw, ventanaDe } from '@/lib/nla-mx/v3';
import { useTextos } from './idioma';

function siNo(v: boolean | null | undefined, t: Textos): string {
  return v === true ? t.si : v === false ? t.no : t.noEnviada;
}

/**
 * Resumen del par en tw, tal como llega en par_fin.v3: c_cue, c_neutro, n, diferencia (Δc), D y
 * supera_umbral por detector, y D_ventana como referencia. No se recalcula nada.
 */
export function ResumenPar({ par }: { par: EstadoPar }) {
  const t = useTextos();
  const fin = par.fin;
  if (!fin) return <p className="text-xs text-slate-400">{t.resumenEnCurso}</p>;
  if (fin.parada) {
    return <p className="rounded bg-amber-50 px-2 py-1 text-sm text-amber-800">{t.parada(fin.parada)}</p>;
  }
  if (!fin.v3) return <p className="text-xs text-slate-400">{t.sinResumenV3}</p>;

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-3">
      <h3 className="text-xs font-semibold uppercase text-slate-500">{t.resumenTitulo}</h3>
      <div className="mt-2 overflow-x-auto">
        <table className="text-xs">
          <thead className="text-slate-500">
            <tr>
              {[
                t.columnaDetector,
                t.columnaCCue,
                t.columnaNCue,
                t.columnaCNeutro,
                t.columnaNNeutro,
                t.columnaDeltaC,
                t.columnaD,
                t.columnaSupera,
              ].map((c) => (
                <th key={c} className="px-2 py-1 text-left font-medium">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="font-mono">
            {DETECTORES.map((det) => {
              const tw = resumenTw(fin, det);
              return (
                <tr key={det} className="border-t border-slate-100">
                  <td className="px-2 py-1 font-sans">{t.detector[det]}</td>
                  <td className="px-2 py-1">{entero(tw?.c_cue)}</td>
                  <td className="px-2 py-1">{entero(tw?.n_cue)}</td>
                  <td className="px-2 py-1">{entero(tw?.c_neutro)}</td>
                  <td className="px-2 py-1">{entero(tw?.n_neutro)}</td>
                  <td className="px-2 py-1">{entero(tw?.diferencia)}</td>
                  <td className="px-2 py-1">{dosDecimalesONulo(tw?.D)}</td>
                  <td className={`px-2 py-1 ${tw?.supera_umbral ? 'text-rose-700' : ''}`}>{siNo(tw?.supera_umbral, t)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <h4 className="mt-3 text-xs font-semibold uppercase text-slate-500">{t.dVentana}</h4>
      <table className="mt-1 text-xs">
        <thead className="text-slate-500">
          <tr>
            {[t.columnaDetector, t.columnaDeltaC, t.columnaD, t.columnaK, t.interpretable].map((c) => (
              <th key={c} className="px-2 py-1 text-left font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="font-mono">
          {DETECTORES.map((det) => {
            const v = ventanaDe(fin, det);
            return (
              <tr key={det} className="border-t border-slate-100">
                <td className="px-2 py-1 font-sans">{t.detector[det]}</td>
                <td className="px-2 py-1">{entero(v?.diferencia)}</td>
                <td className="px-2 py-1">{dosDecimalesONulo(v?.D)}</td>
                <td className="px-2 py-1">{entero(v?.k)}</td>
                <td className="px-2 py-1">{siNo(v?.interpretable_contra_nulo, t)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <p className="mt-2 text-xs text-slate-600">
        {t.comprobacion36}:{' '}
        {fin.comprobacion_3_6 ? (fin.comprobacion_3_6.cumple ? t.cumple : t.noCumple) : t.noEnviada}
      </p>
      {fin.advertencias && fin.advertencias.length > 0 && (
        <div className="mt-1 text-xs text-amber-800">
          {t.advertencias}:
          <ul className="ml-4 list-disc">
            {fin.advertencias.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
