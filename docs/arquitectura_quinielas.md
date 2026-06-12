# Arquitectura LaNoventa

## Modelo Entidad-Relación

### Torneos y formato deportivo

- `Tournament`: tenant funcional de la quiniela. Define formato (`world_cup`, `league`, `knockout`, `hybrid`), acceso (`private`, `public`), código de invitación, presupuesto, cuota de entrada, pozo, distribución de premios y banderas para habilitar u omitir grupos, jornadas regulares y eliminatorias.
- `Group`: grupo opcional dentro de un torneo. Solo se usa cuando `Tournament.uses_group_stage` está activo.
- `Phase`: fase o jornada. Puede representar fase de grupos, jornada regular o ronda eliminatoria. Tiene `group` opcional para torneos estilo mundial y coordenadas `canvas_x`, `canvas_y`, `canvas_meta` para UI drag-and-drop.
- `Team`: catálogo global de selecciones/equipos, con soft-delete por `is_enabled` y `deleted_at`.
- `TournamentTeam`: relación N a N entre torneo y equipo. Permite ubicar el equipo en grupo, seed y canvas sin modificar el catálogo global.
- `Match`: partido asociado a una fase y opcionalmente a un grupo. Soporta equipos normalizados con `team_a_ref` y `team_b_ref`, más campos de texto legados como respaldo.

Flujos soportados:

- Mundial: `Tournament -> Group -> Phase/Jornada -> Match`.
- Liga: `Tournament -> Phase/Jornada -> Match`, sin grupos.
- Eliminatoria directa: `Tournament -> Phase knockout -> Match`, sin grupos ni jornadas regulares.
- Híbrido: cualquier mezcla controlada por `uses_group_stage`, `uses_regular_rounds` y `uses_knockout`.

### Comunidad, acceso y dinero

- `TournamentMembership`: usuario dentro de un torneo, con rol, estado, cuota pagada y aporte.
- `PrizeRule`: reglas estructuradas de premio por posición.
- `Tournament.prize_distribution`: respaldo flexible para acuerdos simples, por ejemplo `{"1": 70, "2": 30}`.
- `Tournament.prize_agreement`: acuerdos informales validados por el grupo.

El pozo se calcula con las membresías pagadas: `SUM(TournamentMembership.contribution_amount WHERE entry_paid = true)`.

### Pronósticos, cierre y puntuación

- `Prediction`: pronóstico único por usuario y partido.
- La escritura de pronósticos se bloquea con validación de modelo cuando `timezone.now() >= Match.bet_closed_at`.
- `Match.bet_closed_at` se recalcula automáticamente a `kickoff - 30 minutos`.
- `predictions.engine.settle_match()` liquida puntos y dispara evaluación de castigos.

### Gamificación e histórico

- `PunishmentRule`: castigo configurable por jornada, partido o torneo.
- `PunishmentAssignment`: usuarios marcados automáticamente por menor puntaje.
- `TournamentChampion`: palmarés histórico con posición, puntos y premio entregado.

## Endpoints REST propuestos

La app actual usa vistas Django server-rendered. Si se expone API REST, estos recursos deberían mapear 1:1 con los modelos anteriores.

### Torneos

- `GET /api/tournaments/`: lista torneos públicos y torneos privados del usuario.
- `POST /api/tournaments/`: crea torneo privado o público.
- `GET /api/tournaments/{id}/`: detalle con configuración, pozo y premios.
- `PATCH /api/tournaments/{id}/`: edita configuración, presupuesto y banderas de formato.
- `POST /api/tournaments/{id}/disable/`: inhabilita torneo.
- `POST /api/tournaments/{id}/join/`: unión por `invite_code` o acceso público.

### Equipos, grupos y canvas

- `GET /api/teams/`, `POST /api/teams/`, `PATCH /api/teams/{id}/`, `DELETE /api/teams/{id}/`.
- `POST /api/teams/{id}/disable/`: soft-delete.
- `DELETE /api/teams/{id}/hard-delete/`: eliminación definitiva solo si no hay FK protegidas.
- `GET /api/tournaments/{id}/canvas/`: devuelve fases, grupos, equipos y partidos con coordenadas.
- `PATCH /api/tournaments/{id}/canvas/`: actualiza posiciones de `TournamentTeam`, `Phase` y `Match`.
- `POST /api/tournaments/{id}/teams/`: asocia equipo al torneo.
- `PATCH /api/tournament-teams/{id}/`: mueve equipo de grupo, seed o posición canvas.

### Fases, jornadas y partidos

- `GET /api/tournaments/{id}/phases/`, `POST /api/tournaments/{id}/phases/`.
- `PATCH /api/phases/{id}/`, `POST /api/phases/{id}/disable/`.
- `GET /api/phases/{id}/matches/`, `POST /api/phases/{id}/matches/`.
- `PATCH /api/matches/{id}/`: edita kickoff, equipos y resultado.
- `POST /api/matches/{id}/settle/`: liquida puntos y castigos.

### Pronósticos y leaderboard

- `GET /api/matches/{id}/predictions/me/`.
- `PUT /api/matches/{id}/predictions/me/`: crea o reemplaza pronóstico antes del cierre.
- `GET /api/matches/{id}/predictions/`: visible para rivales después del cierre.
- `GET /api/tournaments/{id}/leaderboard/`.
- `GET /api/tournaments/{id}/dashboard/?from=YYYY-MM-DD&to=YYYY-MM-DD&year=2026`.

### Finanzas, premios y castigos

- `GET /api/tournaments/{id}/memberships/`.
- `PATCH /api/memberships/{id}/payment/`: marca pago y aporte.
- `GET /api/tournaments/{id}/prizes/`, `POST /api/tournaments/{id}/prizes/`.
- `GET /api/tournaments/{id}/punishments/`, `POST /api/tournaments/{id}/punishments/`.
- `PATCH /api/punishment-assignments/{id}/`: cambia estado a cumplido o perdonado.

## Dashboard analítico

Filtros mínimos:

- `tournament_id`
- `date_from`
- `date_to`
- `year`

Métricas:

- puntos acumulados por usuario;
- porcentaje de marcadores exactos y resultados acertados;
- dinero ganado histórico desde `TournamentChampion.prize_amount`;
- castigos recibidos desde `PunishmentAssignment`;
- palmarés por año y torneo.
