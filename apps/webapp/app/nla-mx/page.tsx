import { listarCorridas } from '@/lib/nla-mx/progreso';
import { TEXTOS } from '@/lib/nla-mx/textos';
import { TablaCorridas } from './_componentes/tabla-corridas';

export const dynamic = 'force-dynamic';

// El titulo se resuelve en el servidor, que no ve la preferencia de idioma: queda en espanol.
export const metadata = { title: TEXTOS.tituloLista };

export default async function Page() {
  const corridas = await listarCorridas();
  return <TablaCorridas corridas={corridas} />;
}
