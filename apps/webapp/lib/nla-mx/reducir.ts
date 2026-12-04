// Organiza los eventos de progreso.jsonl para la vista. Solo ordena y agrupa: no calcula
// metricas (s_t, Delta y D se muestran tal como llegan en brazo_fin y par_fin).
import type {
  Brazo,
  Evento,
  EventoBrazoFin,
  EventoBrazoInicio,
  EventoError,
  EventoFin,
  EventoInicio,
  EventoMuestra,
  EventoParFin,
} from './tipos';

export type EstadoBrazo = {
  inicio: EventoBrazoInicio | null;
  // Indexado por el numero de muestra (0..K-1).
  muestras: Record<number, EventoMuestra>;
  // Ultimo parcial no vacio, por muestra y posicion.
  parciales: Record<number, Record<number, string>>;
  fin: EventoBrazoFin | null;
};

export type EstadoPar = {
  id: string;
  brazos: Record<Brazo, EstadoBrazo>;
  fin: EventoParFin | null;
};

export type EstadoVista = {
  inicio: EventoInicio | null;
  pares: Record<string, EstadoPar>;
  ordenPares: string[];
  parActual: string | null;
  fin: EventoFin | null;
  error: EventoError | null;
  primerT: string | null;
  ultimoT: string | null;
  ultimoSeq: number;
  muestrasRecibidas: number;
  // Llamadas a /explain de las muestras recibidas (v3: muestra.llamadas; v2: 1 por muestra).
  // Es un conteo de avance, no una metrica. No incluye la llamada extra de 8.2, que no emite muestra.
  llamadasRecibidas: number;
};

export const BRAZOS: readonly Brazo[] = ['cue', 'neutro'];

function brazoVacio(): EstadoBrazo {
  return { inicio: null, muestras: {}, parciales: {}, fin: null };
}

function parVacio(id: string): EstadoPar {
  return { id, brazos: { cue: brazoVacio(), neutro: brazoVacio() }, fin: null };
}

export function estadoInicial(): EstadoVista {
  return {
    inicio: null,
    pares: {},
    ordenPares: [],
    parActual: null,
    fin: null,
    error: null,
    primerT: null,
    ultimoT: null,
    ultimoSeq: -1,
    muestrasRecibidas: 0,
    llamadasRecibidas: 0,
  };
}

function conPar(estado: EstadoVista, id: string, cambio: (par: EstadoPar) => EstadoPar): EstadoVista {
  const previo = estado.pares[id] ?? parVacio(id);
  const ordenPares = estado.ordenPares.includes(id) ? estado.ordenPares : [...estado.ordenPares, id];
  return { ...estado, ordenPares, pares: { ...estado.pares, [id]: cambio(previo) } };
}

function conBrazo(
  estado: EstadoVista,
  id: string,
  brazo: Brazo,
  cambio: (b: EstadoBrazo) => EstadoBrazo,
): EstadoVista {
  return conPar(estado, id, (par) => ({ ...par, brazos: { ...par.brazos, [brazo]: cambio(par.brazos[brazo]) } }));
}

export function reducir(estado: EstadoVista, evento: Evento): EstadoVista {
  // Eventos repetidos o fuera de orden (seq ya visto) se ignoran.
  if (evento.seq <= estado.ultimoSeq) return estado;
  const base: EstadoVista = {
    ...estado,
    ultimoSeq: evento.seq,
    primerT: estado.primerT ?? evento.t,
    ultimoT: evento.t,
  };

  switch (evento.evento) {
    case 'inicio': {
      const orden = [...(evento.pares_incluidos ?? [])];
      const pares = { ...base.pares };
      orden.forEach((id) => {
        if (!pares[id]) pares[id] = parVacio(id);
      });
      return { ...base, inicio: evento, pares, ordenPares: orden };
    }
    case 'brazo_inicio':
      return {
        ...conBrazo(base, evento.par, evento.brazo, (b) => ({ ...b, inicio: evento })),
        parActual: evento.par,
      };
    case 'parcial': {
      if (evento.texto === '') return base;
      return conBrazo(base, evento.par, evento.brazo, (b) => ({
        ...b,
        parciales: {
          ...b.parciales,
          [evento.muestra]: { ...(b.parciales[evento.muestra] ?? {}), [evento.posicion]: evento.texto },
        },
      }));
    }
    case 'muestra':
      return {
        ...conBrazo(base, evento.par, evento.brazo, (b) => ({
          ...b,
          muestras: { ...b.muestras, [evento.muestra]: evento },
        })),
        muestrasRecibidas: base.muestrasRecibidas + 1,
        llamadasRecibidas: base.llamadasRecibidas + (evento.llamadas ?? 1),
      };
    case 'brazo_fin':
      return conBrazo(base, evento.par, evento.brazo, (b) => ({ ...b, fin: evento }));
    case 'par_fin':
      return conPar(base, evento.par, (p) => ({ ...p, fin: evento }));
    case 'fin':
      return { ...base, fin: evento };
    case 'error':
      return { ...base, error: evento };
    default:
      // Eventos desconocidos (formatos futuros) no cambian la vista.
      return base;
  }
}

export function reducirTodos(estado: EstadoVista, eventos: Evento[]): EstadoVista {
  return eventos.reduce(reducir, estado);
}

/** Numero de la muestra en curso de un brazo: la mayor con parciales y sin evento muestra. */
export function muestraEnCurso(b: EstadoBrazo): number | null {
  const enCurso = Object.keys(b.parciales)
    .map(Number)
    .filter((m) => !(m in b.muestras));
  return enCurso.length ? Math.max(...enCurso) : null;
}
