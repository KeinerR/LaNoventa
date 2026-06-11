# TODO - PROGNO (Django)

- [x] Crear proyecto Django (carpeta `progno/`) y configuración base (settings/urls/templates/static).
- [x] Crear apps: `accounts`, `tournament`, `predictions`, `leaderboard`.
- [x] Implementar modelo de Roles y permisos (RBAC) con verificación por acción.
- [x] Implementar Auth: registro cerrado con `InvitationCode`; contraseñas con bcrypt.
- [x] Crear modelos del torneo: Tournament/Phase/Match.
- [x] Implementar bloqueo de apuestas: `bet_closed_at = kickoff - 15min` y UI/servidor en modo solo lectura.
- [x] Implementar modelos de Prediction y motor de cálculo de puntos (exacto/seco/diferencia/eventos/bono).
- [x] Implementar endpoints/vistas para tabla de jornada y tabla general (ranking con desempate).
- [x] Implementar notificaciones (CLI command minimal) listo para Telegram/WhatsApp vía config.
- [x] Crear UI minimalista mobile-first: tema claro/oscuro, navegación simple, formularios grandes.
- [x] Añadir README con instalación, variables de entorno y comandos de ejecución.
- [x] Ejecutar migraciones y sanity checks.
- [x] Crear Panel de Control en la App para la administración completa del torneo.
