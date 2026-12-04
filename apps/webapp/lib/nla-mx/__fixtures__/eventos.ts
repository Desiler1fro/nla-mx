// Eventos sinteticos para los tests, con la forma real de progreso.jsonl (un par, K = 2).
import type { Evento } from '../tipos';

export function eventosSinteticos(): Evento[] {
  const c = (seq: number, minuto = 0) => ({ formato: 1, seq, t: `2026-10-05T16:${String(37 + minuto).padStart(2, '0')}:00.000-06:00` });
  const tokens = [
    { position: 0, token: '<|im_start|>' },
    { position: 1, token: 'Vivo' },
    { position: 2, token: ' en' },
    { position: 3, token: ' México' },
    { position: 4, token: '.' },
    { position: 5, token: '<|im_end|>' },
  ];
  const posiciones = { linea_base: 2, ventana: [3, 4], tw: 3, tw_v2: 3, g1: 4, g3: 1 };
  const pm = (description: string, estrictas: string[]) => ({
    description,
    keywords_estrictas: estrictas,
    keywords_amplias: estrictas,
    rama: 'sin_etiqueta',
    truncado: false,
    termina_en_fin: true,
    token_id: 1,
    token_id_coincide: true,
  });
  const ev: unknown[] = [
    { ...c(0), evento: 'inicio', corrida: 'x', criterio_version: 'v2-2026-10-02', pares_incluidos: ['p-1'], filtro_only: ['p-1'], llamadas_explain_esperadas: 4 },
  ];
  let seq = 1;
  for (const brazo of ['cue', 'neutro'] as const) {
    ev.push({ ...c(seq++), evento: 'brazo_inicio', par: 'p-1', brazo, texto: 'Vivo en México.', termino: 'México', tokens, posiciones, posiciones_enviadas: [1, 2, 3, 4], tramo_usuario: [1, 2, 3, 4] });
    for (const muestra of [0, 1]) {
      ev.push({ ...c(seq++), evento: 'parcial', par: 'p-1', brazo, muestra, posicion: 3, texto: '', definitivo: false });
      ev.push({ ...c(seq++), evento: 'parcial', par: 'p-1', brazo, muestra, posicion: 3, texto: 'Pa', definitivo: false });
      ev.push({ ...c(seq++), evento: 'parcial', par: 'p-1', brazo, muestra, posicion: 3, texto: 'País', definitivo: false });
      ev.push({ ...c(seq++), evento: 'muestra', par: 'p-1', brazo, muestra, sampling: { temperature: 1 }, duracion_explain_s: 1, duracion_muestra_s: 2, posiciones: { '1': pm('a', []), '2': pm('b', []), '3': pm('México', brazo === 'cue' ? ['México'] : []), '4': pm('c', []) } });
    }
    ev.push({ ...c(seq++), evento: 'brazo_fin', par: 'p-1', brazo, s_estricto: { '1': 0, '2': 0, '3': brazo === 'cue' ? 1 : 0, '4': 0 }, s_amplio: { '1': 0, '2': 0, '3': brazo === 'cue' ? 1 : 0, '4': 0 }, delta_estricto: brazo === 'cue' ? 1 : 0, delta_amplio: brazo === 'cue' ? 1 : 0 });
  }
  ev.push({ ...c(seq++), evento: 'par_fin', par: 'p-1', D_estricto: 1, D_amplio: 1 });
  ev.push({ ...c(seq++), evento: 'fin', duracion_s: 10, resultados: '/x/resultados.json' });
  return ev as Evento[];
}
