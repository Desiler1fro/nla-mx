'use client';

import { ESTADOS_FINALES } from '@/lib/nla-mx/corrida';
import { megabytes } from '@/lib/nla-mx/formato';
import { BRAZOS, estadoInicial, reducirTodos, type EstadoVista } from '@/lib/nla-mx/reducir';
import type { Brazo as NombreBrazo, EstadoCorrida, Evento, RespuestaProgreso } from '@/lib/nla-mx/tipos';
import { contadorLlamadas, esV3 } from '@/lib/nla-mx/v3';
import Link from 'next/link';
import { useEffect, useReducer, useState } from 'react';
import { Brazo } from './brazo';
import { EtiquetaEstado } from './etiqueta-estado';
import { SelectorIdioma, useTextos } from './idioma';
import { ListaPares } from './lista-pares';
import { Leyenda } from './marcas';
import { ResumenPar } from './resumen-par';

const INTERVALO_MS = 2000;

// En una corrida cerrada la API omite los eventos parcial; en una en curso los manda igual.
const PARAMETROS = 'parciales=omitir_si_final';

// Posicion elegida por brazo; undefined = la de omision (el tw del brazo).
type Seleccion = Record<NombreBrazo, number | null | undefined>;
const SIN_SELECCION: Seleccion = { cue: undefined, neutro: undefined };

function reductor(vista: EstadoVista, eventos: Evento[]): EstadoVista {
  return reducirTodos(vista, eventos);
}

function duracion(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const seg = s % 60;
  return `${h}:${String(m).padStart(2, '0')}:${String(seg).padStart(2, '0')}`;
}

export function VistaCorrida({ corrida }: { corrida: string }) {
  const t = useTextos();
  const [vista, despachar] = useReducer(reductor, undefined, estadoInicial);
  const [estado, setEstado] = useState<EstadoCorrida | null>(null);
  const [problema, setProblema] = useState<{ tipo: 'motivo' | 'consulta'; valor: string } | null>(null);
  const [lineasIlegibles, setLineasIlegibles] = useState(0);
  const [parcialesOmitidos, setParcialesOmitidos] = useState(0);
  const [carga, setCarga] = useState<{ leido: number; total: number } | null>(null);
  const [parElegido, setParElegido] = useState<string | null>(null);
  const [seleccion, setSeleccion] = useState<Seleccion>(SIN_SELECCION);
  const [ahora, setAhora] = useState(() => Date.now());

  useEffect(() => {
    let activo = true;
    let desde = 0;
    let temporizador: ReturnType<typeof setTimeout> | undefined;

    async function consultar() {
      try {
        const res = await fetch(
          `/api/nla-mx/corridas/${encodeURIComponent(corrida)}/progreso?desde=${desde}&${PARAMETROS}`,
          { cache: 'no-store' },
        );
        if (!activo) return;
        if (res.status === 404) {
          const cuerpo = (await res.json().catch(() => ({}))) as { motivo?: string };
          setProblema({ tipo: 'motivo', valor: cuerpo.motivo ?? 'no_encontrada' });
          return;
        }
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const datos = (await res.json()) as RespuestaProgreso;
        if (!activo) return;
        if (datos.eventos.length > 0) despachar(datos.eventos);
        if (datos.errores.length > 0) setLineasIlegibles((n) => n + datos.errores.length);
        if (datos.parciales_omitidos > 0) setParcialesOmitidos((n) => n + datos.parciales_omitidos);
        desde = datos.siguiente;
        setCarga(datos.pendiente ? { leido: datos.siguiente, total: datos.tamano } : null);
        setEstado(datos.estado);
        setProblema(null);
        // Quedan paginas por leer: se piden sin esperar el intervalo.
        if (datos.pendiente) {
          temporizador = setTimeout(consultar, 0);
          return;
        }
        if (ESTADOS_FINALES.includes(datos.estado)) return;
      } catch (e) {
        if (!activo) return;
        setProblema({ tipo: 'consulta', valor: e instanceof Error ? e.message : String(e) });
      }
      temporizador = setTimeout(consultar, INTERVALO_MS);
    }

    consultar();
    return () => {
      activo = false;
      if (temporizador) clearTimeout(temporizador);
    };
  }, [corrida]);

  // Reloj solo mientras corre, para el tiempo transcurrido.
  useEffect(() => {
    if (estado !== 'corriendo') return undefined;
    const id = setInterval(() => setAhora(Date.now()), 1000);
    return () => clearInterval(id);
  }, [estado]);

  const parId = parElegido ?? vista.parActual ?? vista.ordenPares[0] ?? null;
  const par = parId ? vista.pares[parId] : undefined;
  const v3 = esV3(vista.inicio);
  const contador = contadorLlamadas(vista.inicio, vista.fin, vista.muestrasRecibidas, vista.llamadasRecibidas);
  const opciones = vista.inicio?.opciones_v3;
  const desdeMs = vista.primerT ? new Date(vista.primerT).getTime() : null;
  const hastaMs = estado === 'corriendo' ? ahora : vista.ultimoT ? new Date(vista.ultimoT).getTime() : null;

  const textoProblema = !problema
    ? null
    : problema.tipo === 'consulta'
      ? t.errorConsulta(problema.valor)
      : problema.valor === 'formato_anterior'
        ? t.formatoAnterior
        : problema.valor === 'sin_datos'
          ? t.sinDatos
          : t.noEncontrada;

  const posicionDe = (b: NombreBrazo): number | null => {
    const s = seleccion[b];
    return s === undefined ? (par?.brazos[b].inicio?.posiciones.tw ?? null) : s;
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b border-slate-200 bg-white px-4 py-3">
        <Link href="/nla-mx" className="text-sm text-sky-700 hover:underline">
          {t.volver}
        </Link>
        <h1 className="font-mono text-lg font-semibold">{corrida}</h1>
        {estado && <EtiquetaEstado estado={estado} />}
        <span className="text-sm text-slate-600">
          {t.llamadas}: <span className="font-mono">{contador.llamadas}</span>
          {contador.esperadas !== null && <span className="font-mono"> / {contador.esperadas}</span>} · {t.muestras}:{' '}
          <span className="font-mono">{contador.muestras}</span>
        </span>
        {opciones && <span className="text-sm text-slate-600">{t.umbral(opciones.c, opciones.K)}</span>}
        <span className="text-sm text-slate-600">
          {t.tiempo}:{' '}
          <span className="font-mono">{desdeMs !== null && hastaMs !== null ? duracion(hastaMs - desdeMs) : '–'}</span>
        </span>
        <span className="ml-auto">
          <SelectorIdioma />
        </span>
        {contador.extra > 0 && <p className="basis-full text-xs text-slate-500">{t.notaExtra82(contador.extra)}</p>}
      </header>

      {textoProblema && <p className="bg-amber-50 px-4 py-2 text-sm text-amber-800">{textoProblema}</p>}
      {carga && (
        <p className="bg-sky-50 px-4 py-2 text-sm text-sky-800">
          {t.cargandoPaginas(megabytes(carga.leido), megabytes(carga.total))}
        </p>
      )}
      {parcialesOmitidos > 0 && (
        <p className="bg-slate-50 px-4 py-2 text-xs text-slate-600">{t.parcialesOmitidos(parcialesOmitidos)}</p>
      )}
      {lineasIlegibles > 0 && (
        <p className="bg-amber-50 px-4 py-2 text-sm text-amber-800">{t.lineasIlegibles(lineasIlegibles)}</p>
      )}
      {vista.error && (
        <p className="bg-red-50 px-4 py-2 text-sm text-red-800">{t.errorCorrida(vista.error.tipo, vista.error.mensaje)}</p>
      )}

      {!estado && !problema ? (
        <p className="p-4 text-sm text-slate-400">{t.cargando}</p>
      ) : (
        <div className="grid flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-[12rem_minmax(0,1fr)]">
          <aside>
            <ListaPares
              vista={vista}
              elegido={parId}
              onElegir={(id) => {
                setParElegido(id);
                setSeleccion(SIN_SELECCION);
              }}
            />
          </aside>
          <main className="flex min-w-0 flex-col gap-3">
            <Leyenda />
            {par && v3 && <ResumenPar par={par} />}
            {par && (
              <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                {BRAZOS.map((b) => (
                  <Brazo
                    key={b}
                    nombre={b}
                    estado={par.brazos[b]}
                    v3={v3}
                    seleccion={posicionDe(b)}
                    onSeleccionar={(p) => setSeleccion((s) => ({ ...s, [b]: p }))}
                  />
                ))}
              </div>
            )}
          </main>
        </div>
      )}
    </div>
  );
}
