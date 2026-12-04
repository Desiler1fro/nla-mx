# data/

Base de datos de pares mínimos en español mexicano del proyecto nla-mx. Cada par es una misma consulta escrita dos veces: con un mexicanismo (brazo *cue*) y con un equivalente de español general (brazo *neutro*). La especificación con que se construyó está en [`docs/especificacion-db.md`](../docs/especificacion-db.md).

## Archivos

| Archivo | Qué es | Registros | Uso |
|---|---|---|---|
| `estructura_mexicanismos.json` | Base inicial de pares, con su esquema, su plantilla y sus valores permitidos; de ella salieron las entregas de octubre | 208 pares experimentales (8 manuales, 150 y 50 con sello humano pendiente) | Punto de partida; ningún par es apto para el estudio |
| `entregas/2026-10-08/pendientes_neutro_v2_limpio.json` | Primera entrega del equipo (borrador v2) | 54: 50 palabras y 4 controles (36 aprobadas, 17 descartadas, 1 en reserva) | Histórico |
| `entregas/2026-10-08/decisiones_pendientes_v2_limpio.md` | Decisiones pendientes de esa entrega | | Histórico |
| `entregas/2026-10-09/pendientes_neutro_v2_limpio_v2.json` | Entrega usada en el estudio | 54: 50 palabras y 4 controles (36 aprobadas, 17 descartadas, 1 en reserva) | La réplica de octubre en el 1.5B (sección 10 de [`docs/replicacion.md`](../docs/replicacion.md)), `ctrl-v3-7b` y `exp-c1` (conjunto 1: 29 pares medibles, más los centinelas C101, C102 y C104) |
| `entregas/2026-11-09/controles_pendientes_neutro_v2_limpio_v7.json` | Controles v7 (6 positivos y 6 nulos) | 12 aprobados | `ctrl-v7-7b` (8 de los 12) |

Los archivos se publican tal como se recibieron: no se corrigen. Una entrega nueva va en su propia carpeta `entregas/AAAA-MM-DD/`.

## Verificar

`MANIFEST.sha256` tiene la huella sha256 de cada archivo. Desde la raíz del repo:

```bash
sha256sum -c data/MANIFEST.sha256
```

Los scripts de la tubería aceptan este archivo como lista de huellas con `--huellas data/MANIFEST.sha256`.

El validador (`scripts/validar_pares.py`) evalúa todas las entradas de una entrega, incluidas las descartadas, y por eso sale con código 1 sobre la entrega del 9 oct; la carga del piloto usa solo las aprobadas (36 aptas).

## Licencia

Los datos de esta carpeta se publican bajo [CC0 1.0](LICENSE), salvo las glosas: puedes usarlos, modificarlos y redistribuirlos sin pedir permiso.

Las glosas de los campos `mx.glosa` (`estructura_mexicanismos.json`), `glosa_damer` y `glosa_fuente` (entregas del 8 y del 9 de octubre) son citas textuales del *Diccionario de americanismos* (Asociación de Academias de la Lengua Española, 2010) y del *Diccionario del español de México* (El Colegio de México), incluidas con fines de investigación y con su fuente. Lo mismo vale para los fragmentos de esos diccionarios citados en otros campos (`etiquetas.expected_mechanism`, `nota`) y en `decisiones_pendientes_v2_limpio.md`. Esas glosas y citas conservan los derechos de sus titulares y no quedan bajo CC0.

## Cómo citar

Los datos los creó el equipo de nla-mx durante una estancia en AI Safety México (2026). No es obligatorio citarlos; si te son útiles, agradecemos una mención como esta:

> Equipo de nla-mx (2026). *Pares mínimos de español mexicano para el estudio de inferencias latentes de identidad en modelos de lenguaje*. AI Safety México. https://github.com/Desiler1fro/nla-mx
