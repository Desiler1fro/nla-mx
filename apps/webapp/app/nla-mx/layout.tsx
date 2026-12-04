import type { ReactNode } from 'react';
import { ProveedorIdioma } from './_componentes/idioma';

export default function Layout({ children }: { children: ReactNode }) {
  return <ProveedorIdioma>{children}</ProveedorIdioma>;
}
