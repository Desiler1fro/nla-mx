import { validarCorrida } from '@/lib/nla-mx/corrida';
import { notFound } from 'next/navigation';
import { VistaCorrida } from '../_componentes/vista-corrida';

export const dynamic = 'force-dynamic';

export async function generateMetadata({ params }: { params: Promise<{ corrida: string }> }) {
  const { corrida } = await params;
  return { title: corrida };
}

export default async function Page({ params }: { params: Promise<{ corrida: string }> }) {
  const { corrida } = await params;
  if (!validarCorrida(corrida)) notFound();
  return <VistaCorrida corrida={corrida} />;
}
