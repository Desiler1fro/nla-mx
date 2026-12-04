# scripts/historico/

Scripts de etapas anteriores a la tubería v3. Se conservan para reproducir esos experimentos; no forman parte de la tubería actual. Todos necesitan el servicio `nla` del 1.5B en el puerto 5009 (ver [`docs/replicacion.md`](../../docs/replicacion.md)). Son prueba del instrumento, no evidencia.

| Experimento | Script | Comando, desde la raíz del repo |
|---|---|---|
| Piloto v1 (criterio v1, cinco pares hechos a mano) | `scripts/historico/piloto_m1.py` | `python3 scripts/historico/piloto_m1.py --dry-run` y después sin `--dry-run`. Escribe `piloto_m1_resultados.json` en el directorio actual |
| T0: capa de extracción (16 a 19, ampliable a 15 a 20) | `scripts/historico/prueba_capa_t0.py` | Con el servicio reiniciado con `NLA_OVERRIDE_EXTRACTION_LAYER=<L>` para cada capa: `python3 scripts/historico/prueba_capa_t0.py correr --base-url http://localhost:5009 --layer <L> --out experimentos/t0/capa<L>.json`; al final, `python3 scripts/historico/prueba_capa_t0.py comparar experimentos/t0/*.json` |
| T2: formato chat | `scripts/prueba_t2_chat.py` (sigue en `scripts/`: lo importa el piloto v3) | `python3 scripts/prueba_t2_chat.py` |
| Piloto v2 | `scripts/piloto_m1_v2.py` (sigue en `scripts/`: lo importan el piloto v3 y el validador) | `python3 scripts/piloto_m1_v2.py --dry-run` y `python3 scripts/piloto_m1_v2.py --only ctrl-0001` |
| Réplica de octubre en el 1.5B (criterio v2-2026-10-02, C101 a C104) | `scripts/piloto_m1_v3.py` (tubería actual) | [`docs/replicacion.md`](../../docs/replicacion.md), sección 10 |

`experimentos/` está ignorado por git.
