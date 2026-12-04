'use client';

import { dosDecimales, entero } from '@/lib/nla-mx/formato';
import type { EstadoBrazo } from '@/lib/nla-mx/reducir';
import type { Brazo as NombreBrazo } from '@/lib/nla-mx/tipos';
import { cuentasDe, nulasDe } from '@/lib/nla-mx/v3';
import { Glifo } from './glifo';
import { useTextos } from './idioma';
import { ESTILO_MARCA, marcasDe } from './marcas';
import { PanelExplicaciones } from './panel-explicaciones';

/**
 * Un brazo del par: la frase del usuario (tramo_usuario) con sus marcas, las cuentas por posicion
 * (v3) o la franja s_t (v2), y el panel de la posicion elegida en este brazo.
 */
export function Brazo({
  nombre,
  estado,
  v3,
  seleccion,
  onSeleccionar,
}: {
  nombre: NombreBrazo;
  estado: EstadoBrazo;
  v3: boolean;
  seleccion: number | null;
  onSeleccionar: (posicion: number | null) => void;
}) {
  const t = useTextos();
  const inicio = estado.inicio;
  if (!inicio) {
    return (
      <section className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="text-sm font-semibold uppercase text-slate-500">{t.brazo[nombre]}</h3>
        <p className="mt-2 text-sm text-slate-400">{t.esperandoBrazo}</p>
      </section>
    );
  }

  const tramo = inicio.tramo_usuario ? new Set(inicio.tramo_usuario) : null;
  const tokens = [...inicio.tokens]
    .sort((a, b) => a.position - b.position)
    .filter((tk) => !tramo || tramo.has(tk.position));
  const nulas = nulasDe(inicio);
  const fin = estado.fin;

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-lg border border-slate-200 bg-white p-4">
      <div>
        <h3 className="text-sm font-semibold uppercase text-slate-500">{t.brazo[nombre]}</h3>
        <p className="mt-1 text-sm text-slate-700">{inicio.texto}</p>
      </div>
      {!tramo && <p className="rounded bg-amber-50 px-2 py-1 text-xs text-amber-800">{t.sinTramo}</p>}

      <div className="flex flex-wrap gap-y-1 leading-7">
        {tokens.map((tk) => {
          const marcas = marcasDe(tk.position, inicio.posiciones, nulas);
          const elegida = seleccion === tk.position;
          return (
            <button
              key={tk.position}
              type="button"
              title={`${tk.position}`}
              onClick={() => onSeleccionar(elegida ? null : tk.position)}
              className={`mx-px rounded px-0.5 font-serif text-base hover:bg-sky-100 ${marcas
                .map((m) => ESTILO_MARCA[m])
                .join(' ')} ${elegida ? 'ring-2 ring-sky-500' : ''}`}
            >
              <Glifo token={tk.token} />
            </button>
          );
        })}
      </div>

      <div>
        <h4 className="text-xs font-semibold uppercase text-slate-500">{v3 ? t.cuentasTitulo : t.franjaTitulo}</h4>
        {!fin ? (
          <p className="mt-1 text-xs text-slate-400">{t.franjaEnCurso}</p>
        ) : (
          <div className="mt-1 overflow-x-auto">
            <table className="text-xs">
              <tbody>
                <tr>
                  <td />
                  {tokens.map((tk) => (
                    <td key={tk.position} className="px-1 text-center font-serif text-slate-500">
                      <Glifo token={tk.token} />
                    </td>
                  ))}
                </tr>
                {v3
                  ? (['c_estricto', 'c_amplio'] as const).map((campo) => (
                      <tr key={campo}>
                        <td className="pr-2 text-slate-500">{campo === 'c_estricto' ? t.estricto : t.amplio}</td>
                        {tokens.map((tk) => {
                          const c = cuentasDe(fin, tk.position);
                          return (
                            <td key={tk.position} className="px-1 text-center font-mono">
                              {c ? `${entero(c[campo])}/${entero(c.n)}` : t.noEnviada}
                            </td>
                          );
                        })}
                      </tr>
                    ))
                  : (
                      [
                        [t.estricto, fin.s_estricto],
                        [t.amplio, fin.s_amplio],
                      ] as const
                    ).map(([etiqueta, mapa]) => (
                      <tr key={etiqueta}>
                        <td className="pr-2 text-slate-500">{etiqueta}</td>
                        {tokens.map((tk) => {
                          const v = mapa[String(tk.position)];
                          return (
                            <td key={tk.position} className="px-1 text-center font-mono">
                              {v === undefined ? t.noEnviada : dosDecimales(v)}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
              </tbody>
            </table>
            {!v3 && (
              <p className="mt-1 font-mono text-xs text-slate-600">
                {t.deltaEstricto} = {dosDecimales(fin.delta_estricto)} · {t.deltaAmplio} ={' '}
                {dosDecimales(fin.delta_amplio)}
              </p>
            )}
          </div>
        )}
      </div>

      <div className="border-t border-slate-100 pt-3">
        <h4 className="mb-2 text-xs font-semibold uppercase text-slate-500">{t.panelTitulo}</h4>
        <PanelExplicaciones nombre={nombre} posicion={seleccion} brazo={estado} />
      </div>
    </section>
  );
}
