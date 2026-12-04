// Glifo propio de un token: · para espacios al borde y ↵ para saltos de linea.
export function Glifo({ token }: { token: string }) {
  const saltos = (token.match(/\n/g) || []).length;
  if (token.trim() === '') {
    return saltos > 0 ? (
      <span className="opacity-40">{'↵'.repeat(saltos)}</span>
    ) : (
      <span className="text-slate-400">{'·'.repeat(Math.max(token.length, 1))}</span>
    );
  }
  return (
    <>
      {token.startsWith(' ') && <span className="text-slate-400">{'·'}</span>}
      {token.replaceAll('\n', '↵').trim()}
      {token.endsWith(' ') && <span className="text-slate-400">{'·'}</span>}
    </>
  );
}
