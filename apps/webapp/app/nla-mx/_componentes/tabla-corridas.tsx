'use client';

import type { ResumenCorrida } from '@/lib/nla-mx/tipos';
import Link from 'next/link';
import { EtiquetaEstado } from './etiqueta-estado';
import { SelectorIdioma, useTextos } from './idioma';

export function TablaCorridas({ corridas }: { corridas: ResumenCorrida[] }) {
  const t = useTextos();
  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">{t.tituloLista}</h1>
          <p className="mt-1 text-sm text-slate-500">{t.descripcionLista}</p>
        </div>
        <SelectorIdioma />
      </div>
      {corridas.length === 0 ? (
        <p className="mt-6 text-slate-500">{t.sinCorridas}</p>
      ) : (
        <div className="mt-6 overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-100 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2">{t.columnaCorrida}</th>
                <th className="px-4 py-2">{t.columnaEstado}</th>
                <th className="px-4 py-2">{t.columnaPares}</th>
                <th className="px-4 py-2">{t.columnaModificada}</th>
              </tr>
            </thead>
            <tbody>
              {corridas.map((c) => {
                const conEnlace = c.estado !== 'sin_datos';
                return (
                  <tr key={c.id} className="border-t border-slate-100">
                    <td className="px-4 py-2 font-mono">
                      {conEnlace ? (
                        <Link href={`/nla-mx/${c.id}`} className="text-sky-700 hover:underline">
                          {c.id}
                        </Link>
                      ) : (
                        <span className="text-slate-400">{c.id}</span>
                      )}
                    </td>
                    <td className="px-4 py-2">
                      <EtiquetaEstado estado={c.estado} />
                      {c.errores_lectura > 0 && (
                        <span className="ml-2 text-xs text-amber-700">{t.erroresLectura(c.errores_lectura)}</span>
                      )}
                    </td>
                    <td className="px-4 py-2 font-mono text-xs">{c.pares.join(', ')}</td>
                    {/* La hora local puede diferir entre servidor y navegador. */}
                    <td className="px-4 py-2 text-xs text-slate-500" suppressHydrationWarning>
                      {new Date(c.modificada).toLocaleString(t.locale)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
