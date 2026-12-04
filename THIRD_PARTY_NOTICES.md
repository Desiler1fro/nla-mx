# Avisos de terceros

## Código derivado de Neuronpedia

Parte de este repositorio deriva de [Neuronpedia](https://github.com/hijohnnylin/neuronpedia), commit `ac170fade18b020c092c935cff0165304f28aef2`, distribuido bajo la licencia Apache-2.0. Algunos de los archivos derivados se modificaron para este proyecto; la tabla indica cuáles, y el historial de git registra cada cambio.

| Carpeta | Origen | Qué se modificó |
|---|---|---|
| `services/nla/` | Copia de `apps/nla/` del upstream | Modificados: `server.py`, `nla_inference.py`, `eager_verbalizer.py`, `README.md`, `Makefile`, `openapi.json` y `uv.lock`. Añadidos por este proyecto: `.env.example`, `.python-version` y las pruebas `tests/test_bind.py`, `tests/test_dtype.py`, `tests/test_empty_device_cache.py`, `tests/test_health_dtype.py` y `tests/test_health_fields.py` |
| `apps/webapp/` | Configuración tomada de `apps/webapp/` del upstream | Sin cambios: `.gitignore`, `.prettierignore`, `.prettierrc` y `postcss.config.js`. Modificados: `package.json`, `package-lock.json`, `tsconfig.json`, `next.config.js`, `tailwind.config.js`, `eslint.config.mjs`, `vitest.config.mts`, `app/layout.tsx` y `app/globals.css`. El visor (`app/nla-mx/`, `app/api/nla-mx/` y `lib/nla-mx/`) es código propio |

- El texto de la licencia está en [`LICENSE`](LICENSE) y los avisos de atribución del upstream, en [`NOTICE`](NOTICE).
- El archivo `LICENSE-MIT` del upstream corresponde a versiones anteriores de Neuronpedia y no se incluye.
- Un mensaje de commit antiguo de este repositorio dice "(MIT)" por error; la licencia del código derivado es Apache-2.0.

## Modelos

Los pesos no se distribuyen en este repositorio: el servicio los descarga de Hugging Face al arrancar.

| Modelo | Papel | Licencia |
|---|---|---|
| [`Qwen/Qwen2.5-7B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) | Modelo fuente (capa 20) | Apache-2.0 |
| [`kitft/nla-qwen2.5-7b-L20-av`](https://huggingface.co/kitft/nla-qwen2.5-7b-L20-av) y [`-ar`](https://huggingface.co/kitft/nla-qwen2.5-7b-L20-ar) | Verbalizador y reconstructor del NLA | Apache-2.0. Entrenados con WildChat-1M (ODC-By) y Ultra-FineWeb (Apache-2.0), según su ficha |
| [`Qwen/Qwen2.5-1.5B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | Modelo fuente (capa 18), desarrollo | Apache-2.0 |
| [`andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av`](https://huggingface.co/andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-av) y [`-ar`](https://huggingface.co/andyx10/Qwen2.5-1.5B-Instruct-NLA-L18-ar) | Verbalizador y reconstructor del NLA, desarrollo | Apache-2.0 |

Los NLA provienen de Fraser-Taliente et al. (2026), *Natural language autoencoders produce unsupervised explanations of LLM activations*, Transformer Circuits Thread.

## Método

El diseño de pares mínimos y la métrica de referencia siguen el estudio VSS: Potes Velasco et al. (2026), *Probing latent Colombian identity inferences in Qwen2.5-7B with natural language autoencoders* (arXiv:2607.21774), y su repositorio [`MysticDeepAI/vss-colombia`](https://github.com/MysticDeepAI/vss-colombia). Este repositorio no incluye código ni datos de VSS.
