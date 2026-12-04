import { describe, expect, it } from 'vitest';
import { dosDecimales, dosDecimalesONulo, entero, megabytes, SIN_VALOR } from './formato';

describe('dosDecimales', () => {
  it('fija 2 decimales y conserva el signo de los negativos', () => {
    expect(dosDecimales(0)).toBe('0.00');
    expect(dosDecimales(1)).toBe('1.00');
    expect(dosDecimales(0.2)).toBe('0.20');
    expect(dosDecimales(0.6000000000000001)).toBe('0.60');
    expect(dosDecimales(-0.4)).toBe('-0.40');
    expect(dosDecimales(-1)).toBe('-1.00');
  });
});

describe('valores ausentes', () => {
  it('un D nulo o ausente se muestra con un guion, sin lanzar', () => {
    expect(dosDecimalesONulo(null)).toBe(SIN_VALOR);
    expect(dosDecimalesONulo(undefined)).toBe(SIN_VALOR);
    expect(dosDecimalesONulo(Number.NaN)).toBe(SIN_VALOR);
    expect(dosDecimalesONulo(0.375)).toBe(dosDecimales(0.375));
    expect(entero(3)).toBe('3');
    expect(entero(null)).toBe(SIN_VALOR);
    expect(megabytes(8 * 1024 * 1024)).toBe('8.0');
  });
});
