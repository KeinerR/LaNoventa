# PROGNO - LaNoventa Quinielas Deportivas

PROGNO es una aplicación web responsive de quinielas deportivas diseñada específicamente para un grupo de amigos. Gestiona la autenticación cerrada, las predicciones de partidos, el cálculo automático de puntos bajo reglas personalizadas, tablas generales con desempate automatizado y un panel de control directamente en la interfaz.

---

## Características de la Aplicación

1. **Gestión de Cuentas y RBAC**:
   - Autenticación segura mediante Email y Contraseña (cifrado con `Bcrypt`).
   - Registro privado restringido con códigos de invitación autogenerados.
   - Roles definidos: Super Administrador, Administrador y Jugador.

2. **Jornadas y Bloqueo de Cierre**:
   - Bloqueo automático de apuestas 15 minutos antes de la hora del partido.
   - Cuentas atrás dinámicas y vistas de solo lectura.
   - Acceso transparente para ver las predicciones de los rivales una vez cerrada la apuesta.

3. **Motor de Puntuación Ampliado**:
   - Marcador exacto: **+5 pts**
   - Ganador seco (resultado seco): **+2 pts**
   - Diferencia de goles: **+1 pt adicional**
   - Ambos anotan: **+2 pts**
   - Línea 2.5: **+2 pts**
   - Primer equipo en anotar: **+2 pts**
   - Tarjetas rojas: **+3 pts**
   - Valla invicta: **+2 pts**
   - ¿Habrá penal?: **+4 pts**
   - Bono por clasificar (eliminatorias): **+3 pts**

4. **Tablas en Tiempo Real y Desempates**:
   - Clasificación por Jornada y Tabla General histórica.
   - Desempates ordenados por: 1° Mayor cantidad de Marcadores Exactos, 2° Mayor cantidad de Resultados Secos, 3° ID interno.
   - Página de estadísticas detalladas por jugador con efectividad de aciertos.

5. **Panel de Control Front-end**:
   - Los administradores pueden gestionar torneos, jornadas y partidos directamente desde la aplicación sin necesidad de usar el Administrador de Django.

6. **Notificaciones**:
   - Notificaciones in-app.
   - Comando programable para alertas de cierre de apuestas.

---

## Instalación y Ejecución

### 1. Activar el entorno virtual e instalar dependencias
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Ejecutar Migraciones
```bash
python manage.py migrate
```

### 3. Poblar la Base de Datos (Semillero)
Puebla el sistema con un torneo de la **Copa América 2026**, partidos, usuarios de prueba (`admin`, `carlos`, `maria`, `juan`) y códigos de invitación:
```bash
python manage.py seed_db
```
*Credenciales de prueba:*
- **Super Administrador**: `admin@progno.com` (pass: `admin123`)
- **Jugador Carlos**: `carlos@progno.com` (pass: `carlos123`)
*Códigos de invitación válidos:* `PROGNO90`, `AMIGOS26`, `FINAL100`.

### 4. Lanzar el Servidor de Desarrollo
```bash
python manage.py runserver
```
Visita `http://127.0.0.1:8000/` e ingresa con la cuenta de administrador.

### 5. Enviar Recordatorios de Cierre (Cron)
Para enviar recordatorios de partidos que cierren en las próximas 2 horas:
```bash
python manage.py send_reminders
```
Este comando puede ser programado en un script de `cron` o tarea programada.

---

## Tecnologías Utilizadas

- **Backend**: Django 5.1
- **Cifrado**: Bcrypt
- **Bases de Datos**: SQLite3
- **Frontend**: HTML5, Vanilla CSS3 (Soporte nativo Dark/Light mode y Responsive Mobile-First)
