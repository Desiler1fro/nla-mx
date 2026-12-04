import { listarCorridas } from '@/lib/nla-mx/progreso';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function GET() {
  const corridas = await listarCorridas();
  return Response.json({ corridas }, { headers: { 'Cache-Control': 'no-store' } });
}
