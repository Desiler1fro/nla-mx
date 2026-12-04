'use client';

import type { EstadoCorrida } from '@/lib/nla-mx/tipos';
import { useTextos } from './idioma';

const COLOR: Record<EstadoCorrida, string> = {
  corriendo: 'bg-sky-100 text-sky-800',
  terminada: 'bg-emerald-100 text-emerald-800',
  error: 'bg-red-100 text-red-800',
  detenida_sin_cierre: 'bg-amber-100 text-amber-800',
  formato_anterior: 'bg-violet-100 text-violet-800',
  sin_datos: 'bg-slate-100 text-slate-400',
};

export function EtiquetaEstado({ estado }: { estado: EstadoCorrida }) {
  const t = useTextos();
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${COLOR[estado]}`}>
      {t.estado[estado]}
    </span>
  );
}
