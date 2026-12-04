// M2: explorador por par v3. Solo busquedas sobre lo escrito; ningun valor se recalcula.
import { describe, expect, it } from 'vitest';
import { dosDecimalesONulo, SIN_VALOR } from './formato';
import { marcasDe } from './marcas';
import { estadoInicial, reducirTodos } from './reducir';
import type { EventoParFin } from './tipos';
import {
  clasesDe,
  contadorLlamadas,
  cuentasDe,
  esV3,
  estaMedida,
  etiquetaPar,
  llamadasExtra,
  nulaDe,
  posicionesMedidas,
  resumenTw,
  ventanaDe,
} from './v3';
import { eventosSinteticos } from './__fixtures__/eventos';
import { PAR_PARADA, PAR_V3, eventosV3 } from './__fixtures__/eventos-v3';

const vista = () => reducirTodos(estadoInicial(), eventosV3());

describe('posiciones medidas y nula_extra', () => {
  it('incluye la nula_extra aunque no este en posiciones_enviadas', () => {
    const inicio = vista().pares[PAR_V3].brazos.cue.inicio!;
    expect(inicio.posiciones_enviadas.includes(3)).toBe(false);
    expect(posicionesMedidas(inicio)).toEqual([1, 2, 3, 4, 5]);
    expect(estaMedida(inicio, 3)).toBe(true);
    expect(estaMedida(inicio, 6)).toBe(false);
  });

  it('en v2 las medidas son las enviadas', () => {
    const inicio = reducirTodos(estadoInicial(), eventosSinteticos()).pares['p-1'].brazos.cue.inicio!;
    expect(posicionesMedidas(inicio)).toEqual(inicio.posiciones_enviadas);
    expect(clasesDe(inicio, 3)).toEqual([]);
  });

  it('clases, nula y marca de la nula_extra tal como se escribieron', () => {
    const inicio = vista().pares[PAR_V3].brazos.cue.inicio!;
    expect(clasesDe(inicio, 3)).toEqual(['nula_extra']);
    expect(clasesDe(inicio, 4)).toEqual(['tw', 'ventana']);
    expect(nulaDe(inicio, 3)).toMatchObject({ clase: 'nula_extra', distancia: 'cercana' });
    expect(nulaDe(inicio, 4)).toBeNull();
    expect(marcasDe(3, inicio.posiciones, inicio.v3!.nulas)).toEqual(['nula']);
    expect(marcasDe(2, inicio.posiciones, inicio.v3!.nulas)).toEqual(['lineaBase', 'nula']);
    expect(marcasDe(4, inicio.posiciones)).toEqual(['ventana', 'tw']);
  });

  it('las K descripciones de la nula_extra llegan en las muestras', () => {
    const b = vista().pares[PAR_V3].brazos.cue;
    expect(Object.values(b.muestras).filter((m) => '3' in m.posiciones)).toHaveLength(2);
  });
});

describe('resumen del par sin recalcular', () => {
  it('resumenTw y ventanaDe devuelven el mismo objeto que par_fin.v3', () => {
    const fin = vista().pares[PAR_V3].fin!;
    expect(resumenTw(fin, 'estricto')).toBe(fin.v3!.estricto.tw);
    expect(resumenTw(fin, 'estricto')).toEqual({
      c_cue: 2, c_neutro: 0, n_cue: 2, n_neutro: 2, diferencia: 2, D: 1, D_negativo: false, supera_umbral: true,
    });
    expect(ventanaDe(fin, 'amplio')).toBe(fin.v3!.amplio.D_ventana);
  });

  it('cuentasDe devuelve las cuentas de brazo_fin tal cual', () => {
    const fin = vista().pares[PAR_V3].brazos.cue.fin;
    expect(cuentasDe(fin, 4)).toBe(fin!.cuentas!['4']);
    expect(cuentasDe(fin, 6)).toBeNull();
    expect(cuentasDe(null, 4)).toBeNull();
  });
});

describe('par con D nulo (parada 3.6)', () => {
  it('el reductor lo acepta y la lista no lanza', () => {
    const v = vista();
    const fin = v.pares[PAR_PARADA].fin as EventoParFin;
    expect(fin.D_estricto).toBeNull();
    expect(() => etiquetaPar(fin)).not.toThrow();
    expect(etiquetaPar(fin)).toEqual({ tipo: 'parada', parada: '3.6' });
    expect(resumenTw(fin, 'estricto')).toBeNull();
    expect(dosDecimalesONulo(fin.D_estricto)).toBe(SIN_VALOR);
  });

  it('un D nulo sin parada tampoco rompe la etiqueta v2', () => {
    const fin = { ...vista().pares[PAR_PARADA].fin!, parada: null } as EventoParFin;
    expect(etiquetaPar(fin)).toEqual({ tipo: 'v2', D_estricto: null, D_amplio: null });
  });

  it('etiqueta v3 con la diferencia escrita y etiqueta pendiente sin par_fin', () => {
    expect(etiquetaPar(vista().pares[PAR_V3].fin)).toEqual({ tipo: 'v3', diferencia: 2, supera_umbral: true });
    expect(etiquetaPar(null)).toEqual({ tipo: 'pendiente' });
  });
});

describe('contador de llamadas con la extra de 8.2', () => {
  it('muestras mas llamadas extra = realizadas, y con fin se usa el valor escrito', () => {
    const v = vista();
    expect(esV3(v.inicio)).toBe(true);
    expect(v.muestrasRecibidas).toBe(4);
    expect(v.llamadasRecibidas).toBe(4);
    expect(llamadasExtra(v.inicio)).toBe(2);
    expect(v.llamadasRecibidas + llamadasExtra(v.inicio)).toBe(v.fin!.llamadas_explain_realizadas);
    expect(contadorLlamadas(v.inicio, v.fin, v.muestrasRecibidas, v.llamadasRecibidas)).toEqual({
      llamadas: 6, esperadas: 6, definitivo: true, extra: 2, muestras: 4,
    });
  });

  it('en curso usa las llamadas de las muestras; v2 sin extra', () => {
    const v = vista();
    expect(contadorLlamadas(v.inicio, null, 4, 4)).toMatchObject({ llamadas: 4, definitivo: false, extra: 2 });
    const v2 = reducirTodos(estadoInicial(), eventosSinteticos());
    expect(esV3(v2.inicio)).toBe(false);
    expect(llamadasExtra(v2.inicio)).toBe(0);
    expect(contadorLlamadas(v2.inicio, v2.fin, v2.muestrasRecibidas, v2.llamadasRecibidas)).toMatchObject({
      llamadas: 4, esperadas: 4, extra: 0,
    });
  });
});
