# scripts/analisis/

Scripts del análisis descriptivo posterior de exp-c1. No son la lectura: esa la hace `scripts/analisis_conjunto_v3.py`. Solo usan la biblioteca estándar de Python y, en `descriptivo.py`, `scripts/analisis_conjunto_v3.py`.

| Script | Qué produce | Entradas |
|---|---|---|
| `descriptivo.py` | `consistencia.md`, `descriptivo.md` y `por-par.csv` | Los `resultados.json` de las cinco tandas y la salida de la lectura |
| `huellas_estado.py` | Por consola, si las huellas del estado-tanda coinciden con las de `resultados.json` y `progreso.jsonl` | Pares `ESTADO RESULTADOS`; `progreso.jsonl` debe estar junto a cada `resultados.json` |
| `claves_lectura.py` | Por consola, los nombres de las claves de la lectura | La salida de la lectura |

Las entradas son las salidas de una corrida propia: los crudos de exp-c1 (los `resultados.json` de las tandas, `progreso.jsonl` y los estado-tanda) no están en el repo. La salida de la lectura sí está, en `results/exp-c1/lectura-exp-c1.json`.

## Límite de `descriptivo.py`

El script fija las huellas de los cinco `resultados.json` de exp-c1 y de la lectura, los ids de los pares, las rutas de cada tanda dentro de las carpetas que recibe y las cuentas esperadas (174 nulas, 2784 descripciones, 144 detecciones, 29 pares). Tal cual, reproduce `results/exp-c1/descriptivo.md` y `results/exp-c1/por-par.csv` a partir de los crudos originales. Con una corrida propia hay que cambiar antes esas constantes (`TANDAS`, `LECTURA_SHA`, `CONJ`, `CENT`, `CTX`, `SENAL` y `checks`).

Los comentarios `R5`, `R6` y similares se refieren a las reglas internas con que se escribió.

## Ejemplo

Desde la raíz del repo. `SALIDA/salidas/` debe existir y no tener ya los archivos:

```bash
mkdir -p SALIDA/salidas
python3 -B scripts/analisis/descriptivo.py --raiz . --salida SALIDA \
  --tandas-2-3 CARPETA_T2_T3 --tandas-4-5 CARPETA_T4_T5 \
  --lectura results/exp-c1/lectura-exp-c1.json
python3 -B scripts/analisis/huellas_estado.py ESTADO_T1.json CARPETA_T1/resultados.json
python3 -B scripts/analisis/claves_lectura.py results/exp-c1/lectura-exp-c1.json
```
