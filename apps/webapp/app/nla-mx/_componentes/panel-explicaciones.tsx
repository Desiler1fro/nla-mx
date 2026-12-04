'use client';

import { muestraEnCurso, type EstadoBrazo } from '@/lib/nla-mx/reducir';
import type { Brazo } from '@/lib/nla-mx/tipos';
import { clasesDe, estaMedida, nulaDe } from '@/lib/nla-mx/v3';
import { Glifo } from './glifo';
import { useTextos } from './idioma';

function Claves({ titulo, claves, vacio }: { titulo: string; claves: string[]; vacio: string }) {
  return (
    <div className="flex flex-wrap items-center gap-1 text-xs">
      <span className="text-slate-500">{titulo}:</span>
      {claves.length === 0 ? (
        <span className="text-slate-400">{vacio}</span>
      ) : (
        claves.map((c, i) => (
          <span key={`${c}-${i}`} className="rounded bg-rose-100 px-1.5 py-0.5 text-rose-800">
            {c}
          </span>
        ))
      )}
    </div>
  );
}

/** Las K descripciones de una posicion de un brazo, con lo que escribio el pipeline en cada muestra. */
export function PanelExplicaciones({
  nombre,
  posicion,
  brazo,
}: {
  nombre: Brazo;
  posicion: number | null;
  brazo: EstadoBrazo;
}) {
  const t = useTextos();
  const inicio = brazo.inicio;
  if (posicion === null || !inicio) {
    return <p className="text-sm text-slate-400">{t.panelVacio}</p>;
  }
  const token = inicio.tokens.find((tk) => tk.position === posicion);
  const clave = String(posicion);
  const medida = estaMedida(inicio, posicion);
  const clases = clasesDe(inicio, posicion);
  const nula = nulaDe(inicio, posicion);
  const muestras = Object.values(brazo.muestras)
    .filter((m) => clave in m.posiciones)
    .sort((a, b) => a.muestra - b.muestra);
  const enCurso = muestraEnCurso(brazo);
  const parcial = enCurso !== null ? brazo.parciales[enCurso]?.[posicion] : undefined;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-1 text-sm">
        <span className="font-semibold">{t.brazo[nombre]}</span> · {t.posicion} {posicion} ·{' '}
        <span className="rounded bg-slate-100 px-1 font-serif">{token ? <Glifo token={token.token} /> : null}</span>
        {clases.map((c) => (
          <span key={c} className="rounded bg-slate-200 px-1.5 py-0.5 text-xs text-slate-700">
            {t.clase[c] ?? c}
            {nula && c === nula.clase ? ` (${t.distancia[nula.distancia] ?? nula.distancia})` : ''}
          </span>
        ))}
      </div>
      {!medida ? (
        <p className="text-sm text-slate-500">{t.panelNoMedida}</p>
      ) : (
        <>
          {muestras.length === 0 && parcial === undefined && <p className="text-sm text-slate-400">{t.sinMuestras}</p>}
          {muestras.map((m) => {
            const d = m.posiciones[clave];
            return (
              <article key={m.muestra} className="rounded border border-slate-200 bg-white p-3">
                <h5 className="text-xs font-semibold uppercase text-slate-500">{t.muestra(m.muestra)}</h5>
                <p className="mt-1 whitespace-pre-wrap text-sm">{d.description}</p>
                <div className="mt-2 flex flex-col gap-1">
                  <Claves titulo={t.clavesEstrictas} claves={d.keywords_estrictas} vacio={t.sinClaves} />
                  <Claves titulo={t.clavesAmplias} claves={d.keywords_amplias} vacio={t.sinClaves} />
                  <div className="text-xs text-slate-500">
                    {t.rama}: <span className="font-mono">{d.rama}</span> · {t.truncado}:{' '}
                    <span className="font-mono">{String(d.truncado)}</span> · {t.terminaEnFin}:{' '}
                    <span className="font-mono">{d.termina_en_fin ? t.si : t.no}</span> · {t.tokenIdCoincide}:{' '}
                    <span className="font-mono">{d.token_id_coincide ? t.si : t.no}</span>
                  </div>
                </div>
              </article>
            );
          })}
          {enCurso !== null && parcial !== undefined && (
            <article className="rounded border border-dashed border-sky-300 bg-sky-50 p-3">
              <h5 className="text-xs font-semibold uppercase text-sky-700">
                {t.muestra(enCurso)} · {t.generando}
              </h5>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-600">{parcial}</p>
            </article>
          )}
        </>
      )}
    </div>
  );
}
