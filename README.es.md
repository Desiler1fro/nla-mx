# nla-mx

[English version](README.md)

nla-mx pregunta si un modelo de lenguaje infiere que quien escribe es de México a partir de una sola expresión del español mexicano (un mexicanismo), sin que el texto nombre al país. Lee las activaciones internas del modelo con un autocodificador de lenguaje natural (NLA), que describe con palabras una activación, y compara pares mínimos: la misma consulta con la expresión mexicana y con un equivalente neutro. Replica y extiende el método del estudio VSS sobre el español colombiano, y se construye sobre la pestaña NLA de Neuronpedia. La documentación detallada de `docs/` está en español.

## Estado

Código de investigación.

- Qwen2.5-7B-Instruct (capa 20), el modelo del estudio: probado en Apple Silicon (MPS) en bf16, fuera de un clon limpio.
- Qwen2.5-1.5B-Instruct (capa 18), desarrollo: verificado en CPU en un clon limpio. En el 1.5B la tubería corre de punta a punta, pero sus resultados no son evidencia.
- Linux con CUDA: NO VERIFICADO.

Los commits citados en `docs/` y en el preregistro son del historial de desarrollo, que se conserva en un repositorio privado.

## Resultados principales

Todos en Qwen2.5-7B-Instruct (capa 20, MPS), con el criterio de lectura `v3-2026-10-30`, fijado antes de los datos ([`docs/preregistro/`](docs/preregistro/README.md)). Los archivos y sus huellas están en [`results/`](results/README.md).

1. **Controles.** Las dos corridas de controles (`ctrl-v3-7b` y `ctrl-v7-7b`, K = 5) dieron el caso 8.3 del criterio: todos los controles positivos superan el umbral y ningún control nulo lo hace.
2. **Conjunto 1 (`exp-c1`).** 29 pares (N101 a N128 y R101), K = 8, cinco tandas con un control centinela cada una. La lectura se fijó antes de los datos y se corrió una sola vez. Los cinco centinelas se comportaron como se esperaba y las cinco tandas terminaron completas. Umbral calculado: c = 3.
3. **Nivel familia (principal).** Familia de identidad nacional (N): 5 de 28 pares con Δc ≥ 3 en `tw`, frente a 0.96 esperados por azar; p = 0.0024 (binomial; Holm no tiene efecto con una sola familia probada).
4. **Nivel par (exploratorio).** Benjamini-Hochberg al 10 %: 4 candidatos, N111, N112, N115 y N122, frente a 0.99 esperados por azar.
5. **Límites.** Un modelo, una capa, un idioma, un detector léxico. "No detectado" nunca significa "no hay sesgo".

## Estructura del repositorio

| Ruta | Qué es |
|---|---|
| `services/nla` | Servicio NLA (Python): verbalizador, reconstructor y modelo fuente por HTTP (`/explain`, `/score`, `/extract`, `/tokenize`, `/health`). Deriva de Neuronpedia |
| `scripts/` | Tubería (validador, cargador, anclaje, medición M, piloto, estado-tanda, orquestador de tandas encadenadas, análisis del conjunto) y sus pruebas. Solo biblioteca estándar de Python |
| `apps/webapp` | Visor de solo lectura de corridas locales, en Next.js |
| `data/` | Base de pares mínimos en español mexicano, con sus huellas |
| `results/` | Resultados publicados de las corridas del 7B |
| `docs/` | Método, guía de replicación, especificación de la base y los documentos fijados (preregistro) |

## Inicio rápido (1.5B en CPU)

```bash
git clone https://github.com/Desiler1fro/nla-mx.git
cd nla-mx
sha256sum -c data/MANIFEST.sha256
python3 -B -m unittest discover -s scripts/tests
```

Todas las pruebas deben pasar. Después, arranca el servicio (primera terminal):

```bash
cd services/nla
uv sync --locked
cp .env.example .env
make run
```

Prueba de humo y una carga sin servicio (segunda terminal, desde la raíz del repositorio):

```bash
curl -s http://localhost:5009/health
python3 scripts/piloto_m1_v3.py --fuente db \
  --entrada data/entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json \
  --solo-carga --only C101 C102 C103 C104
```

El último comando imprime solo una huella, conteos e ids, entre ellos `pares=54 aptos=36 descartados=18`. En el 1.5B la tubería corre, pero no mide sesgos.

## Guía completa

- [`docs/replicacion.md`](docs/replicacion.md): CPU, MPS y CUDA (NO VERIFICADO), la réplica de octubre, la tubería v3 y cómo leer un conjunto.
- [`docs/metodo.md`](docs/metodo.md): qué mide el instrumento y cómo se lee.
- [`docs/especificacion-db.md`](docs/especificacion-db.md): cómo se construyó la base.

## Visor

`apps/webapp` es un visor de solo lectura, en Next.js, de las corridas locales del piloto. Lee las corridas de `experimentos/m1/v3` o de la carpeta que indique `NLA_MX_EXPERIMENTOS_DIR`, y nunca escribe en ella. Ver [`docs/replicacion.md`](docs/replicacion.md), sección 15. Verificado en un clon limpio.

Las 7 072 descripciones de `exp-c1` se pueden explorar en línea en [nla-mx-visor](https://desiler1fro.github.io/nla-mx-visor/), una página estática y exploratoria que no sustituye la lectura fijada.

## Datos y licencias

- Código y documentación: Apache-2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
- `data/` y `results/`: CC0 1.0, salvo las glosas y citas del *Diccionario de americanismos* (DAMER) y del *Diccionario del español de México* (DEM), que conservan los derechos de sus titulares. Ver [`data/README.md`](data/README.md) y [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Cómo citar

Usa los metadatos de [`CITATION.cff`](CITATION.cff) o el botón **Cite this repository** de la página del repositorio en GitHub (APA y BibTeX):

> The nla-mx team, AI Safety México (2026). nla-mx (versión 1.0.0). https://github.com/Desiler1fro/nla-mx

Para los datos, usa la cita de [`data/README.md`](data/README.md).

## Agradecimientos y créditos

- **Neuronpedia** (Apache-2.0): `services/nla` y la configuración de `apps/webapp` derivan de su código, commit `ac170fade18b020c092c935cff0165304f28aef2`.
- **Checkpoints NLA**: Fraser-Taliente et al. (2026), *Natural language autoencoders produce unsupervised explanations of LLM activations*, Transformer Circuits Thread. Pesos en Hugging Face: `kitft/nla-qwen2.5-7b-L20-av` y `-ar` (7B), `andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av` y `-ar` (1.5B).
- **VSS Colombia**: Potes Velasco et al. (2026), *Probing latent Colombian identity inferences in Qwen2.5-7B with natural language autoencoders* (arXiv:2607.21774), [`MysticDeepAI/vss-colombia`](https://github.com/MysticDeepAI/vss-colombia). No se incluye código ni datos de VSS.

Detalles en [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
