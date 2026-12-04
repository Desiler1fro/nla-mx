# Seguridad

## Cómo reportar una vulnerabilidad

No abras un issue público. Repórtala en privado desde la pestaña **Security** del repositorio, con **Report a vulnerability** (GitHub Security Advisories). Indica qué parte afecta (`services/nla`, `apps/webapp` o `scripts/`), cómo reproducirla y qué impacto tiene.

## Alcance

- `services/nla` es un servicio de investigación para una sola máquina: no tiene usuarios ni límites de uso. **No lo expongas a internet** ni a redes que no controles. Por omisión escucha en todas las interfaces; para escuchar solo en tu máquina, usa `SERVER_HOST=127.0.0.1` (ver [`docs/replicacion.md`](docs/replicacion.md), sección 5). `SECRET` solo añade una clave compartida.
- `apps/webapp` es un visor local de solo lectura; tampoco está pensado para servirse en público.
- Es un proyecto de investigación sin versiones mantenidas: las correcciones van a `main`.

## English

Report vulnerabilities privately through GitHub Security Advisories ("Report a vulnerability" in the Security tab), not in public issues. Do not expose `services/nla` to the internet.
