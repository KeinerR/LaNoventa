# TODO - PROGNO (Django)

- [ ] Crear proyecto Django (carpeta `progno/`) y configuración base (settings/urls/templates/static).
- [ ] Crear apps: `accounts`, `tournament`, `predictions`, `leaderboard`.
- [ ] Implementar modelo de Roles y permisos (RBAC) con verificación por acción.
- [ ] Implementar Auth: registro cerrado con `InvitationCode`; contraseñas con bcrypt.
- [ ] Crear modelos del torneo: Tournament/Phase/Match.
- [ ] Implementar bloqueo de apuestas: `bet_closed_at = kickoff - 15min` y UI/servidor en modo solo lectura.
- [ ] Implementar modelos de Prediction y motor de cálculo de puntos (exacto/seco/diferencia/eventos/bono).
- [ ] Implementar endpoints/vistas para tabla de jornada y tabla general (ranking con desempate).
- [ ] Implementar notificaciones (CLI command minimal) listo para Telegram/WhatsApp vía config.
- [ ] Crear UI minimalista mobile-first: tema claro/oscuro, navegación simple, formularios grandes.
- [ ] Añadir README con instalación, variables de entorno y comandos de ejecución.
- [ ] Ejecutar migraciones y sanity checks.

