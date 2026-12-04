# Cómo contribuir a nla-mx

Gracias por tu interés. Este es un proyecto de investigación: las contribuciones más útiles son reportes de errores, pruebas de la guía de replicación en otras máquinas (en especial Linux con CUDA, que no está verificado) y correcciones de la documentación.

## Cómo contribuir

- **Dudas y errores**: abre un issue. Si seguías la guía, indica el paso, el comando, el error y tu equipo (sistema, CPU o GPU, memoria).
- **Cambios**: trabaja en una rama propia y abre un pull request hacia `main`. Quien mantiene el repositorio lo revisa y lo fusiona.
- **Resultados en otro dispositivo**: una corrida en CUDA empieza una serie nueva (regla 0.2 del criterio). Comparte la validez y la evidencia que pide [`docs/replicacion.md`](docs/replicacion.md), sección 14.6, sin textos de la base ni descripciones del verbalizador en el issue.

## Reglas

- Sin push a `main` ni `push --force`; sin borrar ramas ni etiquetas ajenas.
- No subas `.env`, pesos de modelos, tokens ni contraseñas. La configuración local va en `services/nla/.env`, que git ignora.
- Activa los hooks de pre-commit (gitleaks) una vez: `pre-commit install` (si no tienes pre-commit: `uv tool install pre-commit`).
- Todas las pruebas deben pasar antes de abrir el pull request: `python3 -B -m unittest discover -s scripts/tests` desde la raíz y, si tocas `services/nla`, sus pruebas (ver [`docs/replicacion.md`](docs/replicacion.md), sección 4).

## Datos

- Los archivos de `data/` no se modifican: se publican tal como se recibieron, con su huella en `data/MANIFEST.sha256`.
- Una entrega nueva va en su propia carpeta `data/entregas/AAAA-MM-DD/`, construida según [`docs/especificacion-db.md`](docs/especificacion-db.md). Quien mantiene el repositorio la registra y actualiza `MANIFEST.sha256`.
- No subas resultados crudos de las corridas (`experimentos/`, que git ignora): traen los textos de los pares y las descripciones del verbalizador.

## Preregistro

Los documentos de `docs/preregistro/` no se modifican. Un cambio de medida, detector, K o umbral es un criterio nuevo, con su propia huella, decidido antes de la corrida que lo use (regla 0.5 del criterio). Ver [`docs/preregistro/README.md`](docs/preregistro/README.md).

## Estilo

- Commits con Conventional Commits (`fix:`, `feat:`, `docs:`).
- Documentación de `docs/` e interfaz en español neutro; los ejemplos y la base, en español mexicano.

## Documentos de partida

- [`docs/replicacion.md`](docs/replicacion.md): instalación, réplica y guía por dispositivo.
- [`docs/metodo.md`](docs/metodo.md): qué mide el instrumento y cómo se lee.
- [`docs/especificacion-db.md`](docs/especificacion-db.md): cómo se construye la base de pares mínimos.
