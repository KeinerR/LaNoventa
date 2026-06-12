# Plan de mejora y flujo - LaNoventa

## Objetivo

Convertir LaNoventa en una quiniela privada fácil de operar, rápida para jugar desde móvil y confiable al liquidar puntos, premios y castigos. La app ya tiene una base sólida: autenticación cerrada, torneos, predicciones, ranking, panel de control, CSV de equipos, notificaciones y motor de puntuación. El siguiente paso es ordenar el flujo completo para reducir fricción y blindar los momentos críticos.

## Flujo objetivo

### Jugador

1. Registro o login.
2. Unión a torneo con código.
3. Pantalla inicial orientada a la acción:
   - si hay partidos abiertos: ir a `Mi quiniela`;
   - si todo está cerrado: ver rivales o tabla;
   - si no está inscrito: unirse a torneo;
   - si no hay torneo activo: mostrar estado claro.
4. Selección de jornada/fase.
5. Carga de pronósticos por partido.
6. Guardado con confirmación clara y estado de cambios pendientes.
7. Bloqueo automático al cierre.
8. Después del cierre: ver pronósticos de rivales.
9. Después de resultados: ver puntos por partido y tabla actualizada.
10. Consulta de estadísticas personales, historial, premios y castigos.

### Administrador

1. Crear torneo.
2. Configurar reglas principales:
   - formato;
   - acceso;
   - cuota;
   - distribución de premios;
   - criterios de puntuación.
3. Cargar equipos por CSV o crear equipos manualmente.
4. Crear grupos, fases y partidos.
5. Activar jornada/fase visible para jugadores.
6. Monitorear partidos por estado:
   - abiertos;
   - próximos a cerrar;
   - cerrados sin resultado;
   - liquidados.
7. Ingresar resultados y liquidar puntos.
8. Revisar tabla, premios, castigos y pagos.
9. Cerrar torneo y guardar palmarés.

## Problemas principales detectados

- La navegación posterior al login siempre cae en tabla, aunque el jugador probablemente quiera pronosticar si hay partidos abiertos.
- El panel admin existe, pero el flujo de creación de torneo está repartido en muchas pantallas; falta una guía tipo checklist.
- La app usa un torneo activo global con `_get_active_tournament()`. Esto funciona para un grupo pequeño, pero puede ser ambiguo si hay varios torneos activos.
- El cierre está implementado en servidor, pero la experiencia podría mostrar mejor urgencia, cuenta regresiva y estados por partido.
- El ranking se calcula desde predicciones liquidadas. Si no hay resultados cargados, la pantalla puede sentirse vacía o poco explicativa.
- Finanzas, premios y castigos están modelados, pero necesitan un flujo operativo más evidente.
- Las notificaciones son in-app y por comando, pero falta una estrategia de momentos clave.
- Hay lógica duplicada de permisos y torneo activo entre apps.
- Falta una batería de pruebas enfocada en reglas de puntos, cierre de apuestas, permisos y liquidación.

## Prioridad 1 - Flujo jugador

### 1. Home inteligente post-login

Crear una vista de entrada que decida el siguiente paso según el usuario:

- jugador con partido abierto: `Mi quiniela`;
- jugador sin partidos abiertos: tabla general;
- jugador sin membresía: unirse a torneo;
- admin: dashboard;
- sin torneo activo: pantalla de estado.

Criterio de éxito: un jugador nuevo entiende en menos de 10 segundos qué debe hacer.

### 2. Mejorar `Mi quiniela`

Acciones:

- Mostrar resumen superior con partidos abiertos, cerrados, completados y pendientes por pronosticar.
- Agregar estado por partido: `Abierto`, `Cierra pronto`, `Cerrado`, `Liquidado`.
- Mostrar cuenta regresiva cuando falten menos de 2 horas.
- Mantener el botón de guardar fijo, pero agregar estado `Guardado` después del submit.
- Resaltar partidos sin pronóstico.
- Separar visualmente lo obligatorio, marcador, de los bonos opcionales.

Criterio de éxito: un jugador puede completar una jornada desde celular sin revisar otra pantalla.

### 3. Vista de rivales más competitiva

Acciones:

- Ordenar predicciones por puntos cuando el partido ya esté liquidado.
- Mostrar el pronóstico propio fijo arriba.
- Añadir diferencia visual entre marcador exacto, resultado seco y eventos acertados.

Criterio de éxito: después del cierre, la pantalla genera conversación y comparación inmediata.

## Prioridad 2 - Flujo administrador

### 1. Checklist de configuración de torneo

Agregar en el detalle del torneo un checklist:

- torneo creado;
- reglas de puntuación configuradas;
- equipos cargados;
- grupos listos, si aplica;
- fases creadas;
- partidos creados;
- participantes inscritos;
- premios configurados;
- primera jornada activa.

Criterio de éxito: el admin sabe qué falta antes de invitar al grupo.

### 2. Wizard de creación rápida

Crear un flujo guiado opcional:

1. Datos del torneo.
2. Reglas de puntuación.
3. Equipos y grupos.
4. Fases y partidos.
5. Participantes y código de invitación.
6. Revisión final.

Criterio de éxito: se puede montar un torneo base sin entrar al admin de Django.

### 3. Bandeja operacional de partidos

Reforzar `panel-control/resultados/` como centro operativo:

- próximos a cerrar;
- cerrados sin resultado;
- resultado ingresado pero sin liquidar, si se separa ese paso;
- liquidados;
- errores o partidos incompletos.

Criterio de éxito: el admin no busca manualmente qué partido necesita atención.

## Prioridad 3 - Reglas, datos y multi-torneo

### 1. Resolver estrategia de torneo activo

Opciones:

- Mantener un solo torneo activo global y validar que solo exista uno.
- Permitir varios torneos activos y guardar un torneo seleccionado por usuario.

Recomendación inicial: si LaNoventa es para un grupo único, mantener un solo activo global, pero agregar validación y mensajes claros. Si se quiere crecer a varias comunidades, migrar a selección por usuario.

### 2. Centralizar permisos y contexto

Crear helpers compartidos para:

- usuario admin;
- membresía activa;
- torneo visible;
- permisos de edición;
- torneo actual.

Criterio de éxito: eliminar duplicación entre `tournament.views`, `leaderboard.views` y context processors.

### 3. Endurecer liquidación

Acciones:

- Hacer idempotente la liquidación de partido.
- Registrar auditoría mínima: quién ingresó resultado, cuándo, y cuántas predicciones se liquidaron.
- Confirmar antes de recalcular si ya existían puntos.
- Validar campos requeridos según reglas activas.

Criterio de éxito: un resultado corregido no deja datos inconsistentes ni sorpresas en la tabla.

## Prioridad 4 - Finanzas, premios y gamificación

### 1. Flujo de pagos

Acciones:

- Vista por torneo con estado de pago por participante.
- Acciones rápidas: marcar pagado, editar aporte, filtrar pendientes.
- Mostrar pozo estimado vs pozo confirmado.

Criterio de éxito: el admin puede cobrar y auditar sin hojas externas.

### 2. Premios y palmarés

Acciones:

- Convertir `PrizeRule` en la fuente principal de distribución.
- Mostrar proyección de premios según tabla actual.
- Al cerrar torneo, generar `TournamentChampion`.

Criterio de éxito: el cierre del torneo deja historial consultable.

### 3. Castigos visibles

Acciones:

- Mostrar castigos pendientes en perfil y dashboard.
- Permitir marcar `Cumplido`, `Perdonado` o `Pendiente`.
- Explicar origen: jornada, partido o torneo.

Criterio de éxito: la gamificación no queda escondida en el panel.

## Prioridad 5 - Notificaciones

Momentos recomendados:

- torneo creado e invitación disponible;
- jugador unido a torneo;
- cierre de apuesta en 2 horas y 30 minutos;
- apuesta guardada;
- apuestas cerradas y rivales visibles;
- resultado liquidado;
- cambio de posición en tabla, opcional;
- castigo asignado;
- pago marcado como recibido.

Canales:

- mantener in-app como base;
- preparar email;
- dejar interfaz para WhatsApp/Telegram cuando haya proveedor definido.

Criterio de éxito: las notificaciones empujan acción, no solo informan.

## Prioridad 6 - UI y experiencia visual

### Ajustes rápidos

- Cambiar textos de navegación a lenguaje consistente: `Tabla`, `Quiniela`, `Notificaciones`, `Panel`.
- Reducir dependencia de tarjetas grandes en pantallas operativas.
- Usar estados compactos y escaneables en tablas admin.
- Mejorar mensajes vacíos: tabla sin resultados, jornada sin partidos, torneo sin participantes.
- Añadir breadcrumbs o cabecera contextual en el panel control.

### Móvil

- Revisar que botones segmentados con nombres largos no corten decisiones importantes.
- Mantener acciones primarias visibles.
- Evitar formularios demasiado largos sin agrupación.

Criterio de éxito: la app se siente como herramienta de grupo, no como prototipo administrativo.

## Prioridad 7 - Calidad técnica

### Pruebas mínimas

- Cierre de apuestas bloquea POST y `Prediction.clean()`.
- Cálculo de puntos por cada regla activa.
- Liquidación de partido actualiza puntos y desempates.
- Ranking ordena por puntos, exactos, resultados e ID.
- Permisos: jugador, admin y usuario sin membresía.
- Unión por código de torneo.
- CSV de equipos: creación, actualización, grupos y errores.

### Seguridad y producción

- Revisar `TIME_ZONE`; para operación en Colombia conviene `America/Bogota` si todos los horarios son locales.
- Evitar redirects externos desde `next`.
- Revisar acciones de cambio de estado para exigir POST.
- Preparar variables de entorno para deploy real.

Criterio de éxito: se puede cambiar una regla o resultado sin miedo a romper la tabla.

## Roadmap sugerido

### Semana 1 - Claridad de flujo

- Home inteligente.
- Resumen superior en `Mi quiniela`.
- Estados por partido.
- Mensajes vacíos.
- Checklist admin en detalle de torneo.

### Semana 2 - Operación admin

- Bandeja de partidos por estado.
- Mejoras en carga/estructura de torneo.
- Validaciones de liquidación.
- Acciones rápidas de pagos.

### Semana 3 - Competencia y comunidad

- Vista de rivales mejorada.
- Perfil estadístico más útil.
- Castigos visibles para jugadores.
- Proyección de premios.

### Semana 4 - Robustez

- Centralizar permisos/contexto.
- Pruebas de motor, permisos y ranking.
- Auditoría mínima de resultados.
- Ajustes de seguridad para producción.

## Métricas de éxito

- Porcentaje de partidos pronosticados antes del cierre.
- Tiempo promedio para crear un torneo jugable.
- Cantidad de resultados pendientes sin liquidar.
- Usuarios con pago pendiente.
- Visitas a vista de rivales después del cierre.
- Errores de guardado o intentos fuera de cierre.
- Retención por jornada.

## Primer paquete recomendado

El primer paquete de implementación debería ser:

1. Home inteligente post-login.
2. Resumen y estados en `Mi quiniela`.
3. Checklist admin en detalle de torneo.
4. Bandeja de resultados mejor filtrada.
5. Pruebas de cierre de apuesta y motor de puntuación.

Ese paquete mejora la sensación diaria de la app sin reestructurar toda la arquitectura.
