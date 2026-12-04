import hashlib, json, os, sys
# Uso: huellas_estado.py ESTADO RESULTADOS ...  (pares). Imprime tanda, huellas registradas y calculadas.
# No imprime 'corrida' ni rutas (R7).
a = sys.argv[1:]
for i in range(0, len(a), 2):
    est, res = a[i], a[i+1]
    with open(est, 'rb') as f:
        e = json.loads(f.read().decode('utf-8'))
    prog = os.path.join(os.path.dirname(res), 'progreso.jsonl')
    def h(p):
        with open(p, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    ar = e['archivos']
    print('tanda', e['tanda'], 'estado', e['estado'], 'modo', e['modo'])
    print('  resultados nombre', ar['resultados']['nombre'], 'reg', ar['resultados']['sha256'], 'calc', h(res), 'ok', ar['resultados']['sha256'] == h(res))
    print('  progreso   nombre', ar['progreso']['nombre'], 'reg', ar['progreso']['sha256'], 'calc', h(prog), 'ok', ar['progreso']['sha256'] == h(prog))
