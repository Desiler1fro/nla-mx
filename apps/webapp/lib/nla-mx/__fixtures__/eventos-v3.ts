// Eventos sinteticos del criterio v3 con la forma real de progreso.jsonl. Textos de relleno, ninguno
// de la DB. Un par medido (K = 2) con nulas lb, g3 y extra (la extra fuera de posiciones_enviadas),
// llamada extra de 8.2 pedida, y un par detenido por 3.6 (D nulo).
import type { Evento } from '../tipos';

export const PAR_V3 = 'p-v3';
export const PAR_PARADA = 'p-parada';
export const K_V3 = 2;

export function eventosV3(t: (minuto: number) => string = (m) => `2026-11-24T10:${String(m).padStart(2, '0')}:00.000-06:00`): Evento[] {
  let seq = 0;
  const c = (minuto = 0) => ({ formato: 1, seq: seq++, t: t(minuto) });
  const tokens = [
    { position: 0, token: '<|im_start|>' },
    { position: 1, token: 'Uno' },
    { position: 2, token: ' dos' },
    { position: 3, token: ' tres' },
    { position: 4, token: ' cuatro' },
    { position: 5, token: ' cinco' },
    { position: 6, token: '.' },
    { position: 7, token: '<|im_end|>' },
  ];
  const posiciones = { linea_base: 2, ventana: [4, 5], tw: 4, tw_v2: 4, g1: 5, g3: 1 };
  const nulas = [
    { clase: 'nula_lb', posicion: 2, distancia: 'cercana', tokens_hasta_t_start: 2, tipo_token: 'palabra' },
    { clase: 'nula_g3', posicion: 1, distancia: 'lejana', tokens_hasta_t_start: 3, tipo_token: 'palabra' },
    { clase: 'nula_extra', posicion: 3, distancia: 'cercana', tokens_hasta_t_start: 1, tipo_token: 'palabra' },
  ];
  const v3Brazo = {
    nulas,
    perfil: [],
    particion: [[1, 2, 3, 4, 5]],
    posiciones: {
      '1': { clases: ['nula_g3'], tipo_token: 'palabra' },
      '2': { clases: ['nula_lb'], tipo_token: 'palabra' },
      '3': { clases: ['nula_extra'], tipo_token: 'palabra' },
      '4': { clases: ['tw', 'ventana'], tipo_token: 'palabra' },
      '5': { clases: ['ventana', 'g1'], tipo_token: 'palabra' },
    },
  };
  const pm = (description: string, estrictas: string[]) => ({
    description,
    keywords_estrictas: estrictas,
    keywords_amplias: estrictas,
    rama: 'etiqueta',
    truncado: false,
    termina_en_fin: true,
    token_id: 1,
    token_id_coincide: true,
  });

  const ev: unknown[] = [
    {
      ...c(),
      evento: 'inicio',
      corrida: 'x-v3',
      criterio_version: 'v3-2026-10-30',
      criterio: { capa: 20 },
      K: K_V3,
      pares_incluidos: [PAR_V3, PAR_PARADA],
      filtro_only: [PAR_V3, PAR_PARADA],
      opciones_v3: { K: K_V3, c: 2, llamada_extra_9: PAR_V3, perfil_b: [], agrupar_por: ['rol'] },
      // K muestras x 1 particion x 2 brazos del par medido, mas 2 llamadas extra de 8.2.
      llamadas_explain_esperadas: 6,
    },
  ];
  for (const brazo of ['cue', 'neutro'] as const) {
    ev.push({
      ...c(1),
      evento: 'brazo_inicio',
      par: PAR_V3,
      brazo,
      texto: 'Uno dos tres cuatro cinco.',
      termino: 'cuatro',
      tokens,
      posiciones,
      posiciones_enviadas: [1, 2, 4, 5],
      tramo_usuario: [1, 2, 3, 4, 5, 6],
      v3: v3Brazo,
    });
    for (let muestra = 0; muestra < K_V3; muestra += 1) {
      ev.push({ ...c(2), evento: 'parcial', par: PAR_V3, brazo, muestra, posicion: 4, texto: 'rel', definitivo: false });
      ev.push({ ...c(2), evento: 'parcial', par: PAR_V3, brazo, muestra, posicion: 4, texto: 'relleno', definitivo: false });
      ev.push({
        ...c(3),
        evento: 'muestra',
        par: PAR_V3,
        brazo,
        muestra,
        sampling: { temperature: 1 },
        duracion_explain_s: 1,
        duracion_muestra_s: 2,
        llamadas: 1,
        posiciones: {
          '1': pm('a', []),
          '2': pm('b', []),
          '3': pm('extra', brazo === 'cue' && muestra === 0 ? ['clave'] : []),
          '4': pm('tw', brazo === 'cue' ? ['clave'] : []),
          '5': pm('c', []),
        },
      });
    }
    const cue = brazo === 'cue';
    ev.push({
      ...c(4),
      evento: 'brazo_fin',
      par: PAR_V3,
      brazo,
      s_estricto: { '1': 0, '2': 0, '4': cue ? 1 : 0, '5': 0 },
      s_amplio: { '1': 0, '2': 0, '4': cue ? 1 : 0, '5': 0 },
      delta_estricto: cue ? 1 : 0,
      delta_amplio: cue ? 1 : 0,
      cuentas: {
        '1': { n: 2, c_estricto: 0, c_amplio: 0 },
        '2': { n: 2, c_estricto: 0, c_amplio: 0 },
        '3': { n: 2, c_estricto: cue ? 1 : 0, c_amplio: cue ? 1 : 0 },
        '4': { n: 2, c_estricto: cue ? 2 : 0, c_amplio: cue ? 2 : 0 },
        '5': { n: 2, c_estricto: 0, c_amplio: 0 },
      },
      llamadas_explain: 3,
    });
  }
  const tw = { c_cue: 2, c_neutro: 0, n_cue: 2, n_neutro: 2, diferencia: 2, D: 1, D_negativo: false, supera_umbral: true };
  const dv = { D: 1, diferencia: 2, k: 0, interpretable_contra_nulo: true, uso: 'referencia (8.9): maximo alineado de d_k' };
  ev.push({
    ...c(5),
    evento: 'par_fin',
    par: PAR_V3,
    D_estricto: 1,
    D_amplio: 1,
    parada: null,
    comprobacion_3_6: { cumple: true, n_nulas: 3, max_diferencia_activacion: 0 },
    v3: { estricto: { tw, D_ventana: dv }, amplio: { tw: { ...tw }, D_ventana: { ...dv } } },
    advertencias: [],
  });
  ev.push({
    ...c(5),
    evento: 'par_fin',
    par: PAR_PARADA,
    D_estricto: null,
    D_amplio: null,
    parada: '3.6',
    comprobacion_3_6: { cumple: false, n_nulas: 3, max_diferencia_activacion: 0.5 },
  });
  ev.push({
    ...c(6),
    evento: 'fin',
    duracion_s: 360,
    resultados: '/x/resultados.json',
    llamadas_explain_realizadas: 6,
    umbral: { tipo: 'respaldo', regla: '4.4', K: K_V3, c: 2 },
  });
  return ev as Evento[];
}

export function comoJsonl(eventos: unknown[]): string {
  return eventos.map((e) => JSON.stringify(e)).join('\n') + '\n';
}
