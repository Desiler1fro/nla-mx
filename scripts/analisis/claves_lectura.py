import json, sys
# Solo nombres de claves (sin valores) de la salida de la lectura, hasta 2 niveles.
o = json.load(open(sys.argv[1], encoding='utf-8'))
for k, v in o.items():
    sub = list(v.keys()) if isinstance(v, dict) else type(v).__name__
    print(k, sub)
