import { TEXTOS } from '@/lib/nla-mx/textos';
import type { Metadata } from 'next';
import './globals.css';

// Layout raiz minimo: sin sesion, proveedores ni consultas a la base de datos.
export const metadata: Metadata = {
  title: { template: `%s | ${TEXTOS.tituloSitio}`, default: TEXTOS.tituloSitio },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body className="min-h-screen bg-slate-50 text-slate-800 antialiased">{children}</body>
    </html>
  );
}
