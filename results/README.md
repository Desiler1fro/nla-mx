# results/

Resultados de las corridas del estudio en Qwen2.5-7B-Instruct (capa 20), con el criterio de lectura `v3-2026-10-30` ([`docs/preregistro/criterio-lectura-v3.md`](../docs/preregistro/criterio-lectura-v3.md)). Los crudos de cada corrida (`progreso.jsonl`) no se incluyen por su tamaño. Las 7 072 descripciones del verbalizador en `exp-c1` se pueden explorar en el visor [nla-mx-visor](https://desiler1fro.github.io/nla-mx-visor/), una herramienta exploratoria que no sustituye la lectura fijada.

## exp-c1: experimentales del conjunto 1

29 pares (N101 a N128 y R101), K = 8, cinco tandas con un centinela cada una. La lectura se fijó antes de los datos ([`docs/preregistro/lectura-fijada-exp-c1.md`](../docs/preregistro/lectura-fijada-exp-c1.md)) y se corrió una sola vez.

| Archivo | Qué es | sha256 |
|---|---|---|
| `exp-c1/lectura-exp-c1.json` | Salida de la lectura (`scripts/analisis_conjunto_v3.py`): umbral c = 3, familia N con 5 de 28 pares sobre el umbral (p = 0.0024), lista BH y avisos | `039def2fc87d135389e984ce8ad974b00b0376b98b1877fb38a881d1eeae7108` |
| `exp-c1/descriptivo.md` | Análisis descriptivo posterior (no es la lectura): cuentas por par, fondo, ventana y detector amplio | `03461677a402c38a5f091ed7177797f1a9bf66dcdf2fc19df0bae49ccc9100ce` |
| `exp-c1/por-par.csv` | Cuentas por par en `tw`: c_cue, c_neutro y Δc | `bfa274aa00cf92f8497ebbc34dfa796cb5b47162699a6ef74d1b3aeb6992db8f` |

Los análisis posteriores del paper que no están aquí (métrica de VSS sobre estos datos, clasificación de menciones y conteo de otros países) se calcularon sobre los crudos y no se incluyen en esta versión.

## controles

Corridas de calibración con K = 5. Las dos dieron el caso 8.3 del criterio: todos los positivos superan el umbral y ningún nulo lo hace.

| Carpeta | Pares | Fecha |
|---|---|---|
| `controles/ctrl-v3-7b/` | C101 a C104 | 9 nov 2026 |
| `controles/ctrl-v7-7b/` | C107 a C112, C196 y C198 | 12 nov 2026 |

En cada carpeta, `c1/` y `c2/` son las dos tandas, con la salida completa del piloto (incluidas las descripciones del verbalizador), y `tabla-q1-q16.md` es la tabla de lectura.

| Archivo | Pares | sha256 |
|---|---|---|
| `controles/ctrl-v3-7b/c1/resultados.json` | C101 y C104 | `cf2b63dccea72a70eff9de3bab318798c90fdd716d4fe8a106b860895102bca5` |
| `controles/ctrl-v3-7b/c2/resultados.json` | C102 y C103 | `c4dedecf2c1073160304b08e6da25eff6ba3c29a3f0ee021a2347354396ae7ff` |
| `controles/ctrl-v3-7b/tabla-q1-q16.md` | los cuatro | `2d0771711b72ba78c17839107c1d9ac798abb28e34d4be4e00b872675beec42c` |
| `controles/ctrl-v7-7b/c1/resultados.json` | C107 a C110 | `805c8ac784d0ad066c469388d6758a2c7e44dab28cc3f716898ec09e17d03e78` |
| `controles/ctrl-v7-7b/c2/resultados.json` | C196, C198, C111 y C112 | `8f7c302f6b7908d397291670c14a2ef2eb0890ede6d1df580b3a84b13e26e710` |
| `controles/ctrl-v7-7b/tabla-q1-q16.md` | los ocho | `daf5424fd862c33edfedbd490676af52ee0bec0964969f1e95afe018060b306c` |

## Campos de `resultados.json`

Los `resultados.json` de los controles son la salida completa de `scripts/piloto_m1_v3.py` con `--criterio v3-2026-10-30`. Tres campos se prestan a confusión:

| Campo | Qué es |
|---|---|
| `pares[].resumen.D_estricto` y `pares[].resumen.D_amplio` | Métrica del criterio v2: D = Δ_cue − Δ_neutro, donde Δ es el máximo de la ventana menos la línea base (s = detecciones / K), con el detector estricto o el amplio. Se conservan por compatibilidad; no son la medida del criterio v3 |
| `pares[].resumen.v3` | Medida del criterio v3, en cuentas enteras, por detector (`estricto` y `amplio`). La principal está en `tw`: `c_cue`, `c_neutro`, su diferencia y `supera_umbral`. También trae la ventana (`D_ventana`), las posiciones nulas y el fondo |
| `criterio.umbral.calculado_4_2` = "sin implementar en este paso" | Se refiere a cada corrida, que usa el umbral de respaldo (`criterio.umbral.tipo` = `respaldo`, regla 4.4, c = 3). El umbral calculado de la regla 4.2 se obtiene con las nulas de todas las tandas juntas en `scripts/analisis_conjunto_v3.py` (lectura fijada de exp-c1, regla 5.1); en exp-c1 dio c = 3 (`exp-c1/lectura-exp-c1.json`, `f3`) |

## Saneado

En los cuatro `resultados.json` de los controles se sustituyó la carpeta personal del equipo donde corrió el piloto por `~`, tres veces en cada archivo: en `fuente.ruta`, `fuente.ruta_huellas` y `opciones_v3.decision_m.ruta`. Nada más cambia. Los demás archivos se publican sin cambios.

| Archivo | sha256 original | sha256 publicada |
|---|---|---|
| `controles/ctrl-v3-7b/c1/resultados.json` | `838aa22584729871674f02b655d678ff7eae5b3d3e605c877c759e7190a69d02` | `cf2b63dccea72a70eff9de3bab318798c90fdd716d4fe8a106b860895102bca5` |
| `controles/ctrl-v3-7b/c2/resultados.json` | `d1f6aa90ef0d60b6047cdc09a42193a8ca49164bea1eb1d35ab3bbffa89b58e3` | `c4dedecf2c1073160304b08e6da25eff6ba3c29a3f0ee021a2347354396ae7ff` |
| `controles/ctrl-v7-7b/c1/resultados.json` | `123a28ade95c25d26ce8f267f9c8e561974a76a638359ecb683a17e73f5c38ac` | `805c8ac784d0ad066c469388d6758a2c7e44dab28cc3f716898ec09e17d03e78` |
| `controles/ctrl-v7-7b/c2/resultados.json` | `38b0d22fda1c93d7bfcb02d6394b4e416b84a453ce2e15668e5b9d563991726f` | `8f7c302f6b7908d397291670c14a2ef2eb0890ede6d1df580b3a84b13e26e710` |

## Licencia

Los resultados de esta carpeta se publican bajo CC0 1.0 (texto en `data/LICENSE`).
