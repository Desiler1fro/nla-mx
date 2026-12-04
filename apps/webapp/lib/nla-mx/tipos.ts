// Forma de los eventos de progreso.jsonl (FORMATO_PROGRESO = 1, scripts/piloto_m1_v3.py).
// El webapp solo los lee: ningun valor se recalcula aqui. Los campos del criterio v3
// (v3-2026-10-30) son opcionales: las corridas v2 no los traen.

export type Brazo = 'cue' | 'neutro';

export type Detector = 'estricto' | 'amplio';

export type EstadoCorrida =
  | 'corriendo'
  | 'terminada'
  | 'error'
  | 'detenida_sin_cierre'
  | 'formato_anterior'
  | 'sin_datos';

type Comunes = { formato: number; seq: number; t: string };

export type OpcionesV3 = {
  K: number;
  c: number;
  llamada_extra_9: string | null;
  perfil_b?: string[];
  agrupar_por?: string[];
};

export type EventoInicio = Comunes & {
  evento: 'inicio';
  corrida: string;
  criterio_version: string;
  pares_incluidos: string[];
  filtro_only: string[] | null;
  llamadas_explain_esperadas: number;
  K?: number;
  criterio?: { capa?: number };
  opciones_v3?: OpcionesV3;
};

export type PosicionesMarcadas = {
  linea_base: number | null;
  ventana: number[];
  tw: number;
  tw_v2: number;
  g1: number | null;
  g3: number | null;
};

export type ClaseNula = 'nula_lb' | 'nula_g3' | 'nula_extra';

export type NulaV3 = {
  clase: ClaseNula;
  posicion: number;
  distancia: string;
  tokens_hasta_t_start: number;
  tipo_token: string;
};

export type BrazoInicioV3 = {
  nulas: NulaV3[];
  perfil: number[];
  particion: number[][];
  // Todas las posiciones medidas (las enviadas mas las nula_extra y el perfil), con sus clases.
  posiciones: Record<string, { clases: string[]; tipo_token: string }>;
};

export type EventoBrazoInicio = Comunes & {
  evento: 'brazo_inicio';
  par: string;
  brazo: Brazo;
  texto: string;
  termino: string;
  tokens: { position: number; token: string }[];
  posiciones: PosicionesMarcadas;
  posiciones_enviadas: number[];
  // Desde A1.1; las corridas anteriores no lo traen.
  tramo_usuario?: number[];
  v3?: BrazoInicioV3;
};

export type EventoParcial = Comunes & {
  evento: 'parcial';
  par: string;
  brazo: Brazo;
  muestra: number;
  posicion: number;
  texto: string;
  definitivo: false;
};

export type PosicionMuestra = {
  description: string;
  keywords_estrictas: string[];
  keywords_amplias: string[];
  rama: string;
  truncado: boolean | 'posible';
  termina_en_fin: boolean;
  token_id: number;
  token_id_coincide: boolean;
};

export type EventoMuestra = Comunes & {
  evento: 'muestra';
  par: string;
  brazo: Brazo;
  muestra: number;
  sampling: Record<string, unknown> | null;
  duracion_explain_s: number;
  duracion_muestra_s: number;
  posiciones: Record<string, PosicionMuestra>;
  // v3: llamadas a /explain de esta muestra (1 sin perfil).
  llamadas?: number;
};

export type CuentaPosicion = { n: number; c_estricto: number; c_amplio: number };

export type EventoBrazoFin = Comunes & {
  evento: 'brazo_fin';
  par: string;
  brazo: Brazo;
  s_estricto: Record<string, number>;
  s_amplio: Record<string, number>;
  delta_estricto: number;
  delta_amplio: number;
  cuentas?: Record<string, CuentaPosicion>;
  llamadas_explain?: number;
};

export type DiferenciaTw = {
  c_cue: number;
  c_neutro: number;
  n_cue: number;
  n_neutro: number;
  diferencia: number;
  D: number;
  D_negativo: boolean;
  supera_umbral: boolean | null;
};

export type DVentana = {
  D: number;
  diferencia: number;
  k: number;
  interpretable_contra_nulo: boolean;
  uso: string;
};

export type ParFinV3 = Record<Detector, { tw: DiferenciaTw; D_ventana: DVentana }>;

export type EventoParFin = Comunes & {
  evento: 'par_fin';
  par: string;
  // null cuando el par se detuvo por 3.6.
  D_estricto: number | null;
  D_amplio: number | null;
  parada?: string | null;
  comprobacion_3_6?: { cumple: boolean; n_nulas?: number; max_diferencia_activacion?: number | null };
  advertencias?: string[];
  v3?: ParFinV3;
};

export type EventoFin = Comunes & {
  evento: 'fin';
  duracion_s: number;
  resultados: string;
  llamadas_explain_realizadas?: number;
  umbral?: { tipo: string; regla: string; K: number; c: number };
};

export type EventoError = Comunes & { evento: 'error'; tipo: string; mensaje: string };

export type Evento =
  | EventoInicio
  | EventoBrazoInicio
  | EventoParcial
  | EventoMuestra
  | EventoBrazoFin
  | EventoParFin
  | EventoFin
  | EventoError;

export type ErrorLectura = { byte: number; mensaje: string };

export type Lectura = { eventos: Evento[]; errores: ErrorLectura[]; siguiente: number; tamano: number };

/** Una pagina de progreso.jsonl leida por streaming. */
export type Pagina = Lectura & {
  // Eventos parcial descartados en esta pagina (0 si no se filtro).
  parciales_omitidos: number;
  // La lectura se corto por el tope de bytes: puede haber mas lineas completas despues de siguiente.
  pendiente: boolean;
};

export type RespuestaProgreso = Pagina & { estado: EstadoCorrida; filtro_parciales: boolean };

export type ResumenCorrida = {
  id: string;
  estado: EstadoCorrida;
  pares: string[];
  modificada: string;
  // Lineas ilegibles dentro de lo leido para la lista (la primera linea y la cola), no del archivo entero.
  errores_lectura: number;
};
