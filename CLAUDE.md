# CLAUDE.md — AutoLog

Proyecto universitario UTN FRD 2025 (cátedra Ingeniería y Calidad de Software).
Aplicación web para seguimiento de mantenimiento vehicular.

**Equipo:** Marinetto Camila, Catino Nicole, González Tomás Iván, Belesia Alexis, Basaldúa M. Bernardo

---

## Stack tecnológico

| Capa | Tecnología |
|---|---|
| Backend | Django 5.2.4 + Django REST Framework 3.16.0 |
| Frontend | Angular 20.1.0 + TypeScript 5.8.2 |
| Base de datos | SQLite (desarrollo) → PostgreSQL (producción) |
| Auth | JWT (simplejwt) + Google OAuth2 + dj-rest-auth |
| Notificaciones | WhatsApp Business API (Meta Graph API v22.0) |
| Contenedores | Docker |
| Deploy objetivo | Heroku / AWS / VPS Linux |

---

## Estructura del proyecto

```
Autolog/
├── BACKEND/
│   ├── autolog/            # Config principal Django (settings, urls, wsgi)
│   ├── agendas/            # Disponibilidad de turnos del taller
│   ├── auth/               # Vistas JWT personalizadas + Google OAuth
│   ├── notificaciones/     # Jobs y envío WhatsApp proactivo
│   ├── ordenes/            # Órdenes de trabajo (corazón del sistema)
│   ├── presupuestos/       # PENDIENTE — solo esqueleto vacío
│   ├── talleres/           # Establecimientos mecánicos
│   ├── usuarios/           # Usuario, Cliente, AdministradorTecnico, PermisoDeAcceso
│   ├── vehiculos/          # Vehiculo, Marca, Modelo
│   ├── fixtures/           # Datos iniciales (base_data.json)
│   ├── UML/autologUML.puml # Diagrama UML del diseño
│   └── requirements.txt
├── FRONTEND/
│   ├── src/app/
│   │   ├── components/clientes/   # Vistas del cliente
│   │   ├── components/talleres/   # Vistas del taller
│   │   ├── components/compartido/ # Header, Aside, Nav
│   │   ├── components/registro/   # Formularios de registro
│   │   ├── layouts/               # MainLayout, AuthLayout
│   │   ├── models/                # Interfaces TypeScript (DTOs)
│   │   ├── services/              # Servicios HTTP + signals
│   │   └── app.routes.ts
│   ├── INTERFACES (CANVA)/        # Wireframes HTML de referencia
│   └── package.json
├── PRUEBAS/
│   ├── 01-SERVICIOS/              # Postman: colección, entorno, plan (TESTSERVICES.md) y resultados
│   ├── 02-RENDIMIENTO/            # JMeter: .jmx, seed, scripts de ejecución, gráfico de actividad en vivo, resultados/
│   ├── 03-INTERFAZ/               # Playwright (playwright/tests/*.spec.js) + GUIA_KATALON.md
│   ├── logs/                      # Logs de ejecución E2E (errores / exitosas / reporte)
│   └── Ejemplos/                  # Planes de prueba de referencia (PDF)
├── EXPLICACION/                   # Explicaciones y análisis de resultados de pruebas
├── Compromisos Autolog.docx       # Compromisos acordados en las reuniones con los docentes
├── resumen pendientes autolog.xlsx # Requisitos de la cátedra + avance % + hoja "Compromisos"
└── ERS_AutoLog_1.0.0.pdf          # Especificación de Requisitos del Sistema
```

---

## Arquitectura

SPA Angular desacoplada del backend Django REST. Comunicación exclusiva via HTTP REST + JWT.

```
Angular 20 (Standalone Components + Signals)
    ↕ HTTP REST / JWT Bearer
Django 5.2 (DRF ViewSets + Router)
    ↕
SQLite/PostgreSQL
    ↕
WhatsApp Business API (Meta)
```

**Patrones clave:**
- **Fat Model / Active Record**: lógica de negocio en modelos Django (`Cliente.crear_permiso()`, `OrdenDeTrabajo.sync_estado()`, `AdministradorTecnico.crear_orden_trabajo()`)
- **Signals Django**: crea `Agenda` automáticamente al crear un `Taller`
- **Angular Signals**: estado reactivo en servicios con `signal<T>()`
- **AuthInterceptor Angular**: adjunta Bearer token, maneja refresh automático en 401
- **RBAC**: roles determinados por `is_superuser` / `is_staff` del modelo `Usuario`

---

## Roles de usuario

| Flag Django | Rol JWT | Acceso |
|---|---|---|
| `is_superuser=True` | `"admin"` | Todo el sistema |
| `is_staff=True` | `"tecnico"` | Su taller (OTs, clientes, vehículos) |
| Normal | `"cliente"` | Sus vehículos y permisos |

El JWT incluye el claim `role` para que el frontend determine el tipo de usuario sin requests adicionales.

---

## Módulos principales

### `usuarios` — Identidad y permisos
- `Usuario`: extiende `AbstractUser` (DNI, teléfono E.164, google_sub)
- `Cliente`: propietario de vehículos, gestiona permisos otorgados/recibidos
- `AdministradorTecnico`: vinculado a un `Taller`, concentra lógica del técnico
- `PermisoDeAcceso`: autorización explícita de un `Cliente` para que otro `Cliente` o un `Taller` acceda al historial de su vehículo

### `vehiculos` — Catálogo
- `Marca` / `Modelo` / `Vehiculo`
- `Vehiculo` guarda `fecha_prox_servicio` y `kilometraje_prox_servicio` calculados automáticamente desde la última OT preventiva

### `ordenes` — Corazón operativo
- `OrdenDeTrabajo`: registra cada intervención mecánica
- Máquina de estados automática: `pendiente → en_proceso → finalizada / anulada`
- La transición se determina por `fecha_turno` y `fecha_entrega`
- Al **finalizar** una OT preventiva (la más reciente), actualiza los campos de próximo servicio del vehículo. Sin odómetro no se estima el kilometraje
- Solo el personal del taller crea órdenes, para su propio taller y con el titular del vehículo. La fecha de entrega no se puede cargar antes de que ocurra el turno

### `agendas` — Turnos
- `Agenda` (OneToOne con `Taller`): creada automáticamente por señal Django
- Cada taller configura sus días (por defecto lunes a sábado) y horarios (por defecto 07:00-18:00, dentro de 06:00-23:00, en punto) desde `/taller/config`. Capacidad por franja: 0 = sin límite
- Métodos: `verificar_disponibilidad()`, `get_turnos_asignados()`

### `notificaciones` — WhatsApp proactivo
- `NotificationJob`: job programado para enviar WhatsApp 15 días antes del service
- `NotificationLog`: registro de intentos
- `WhatsAppClient`: cliente Meta Graph API v22.0
- Management commands: `sync_mantenimiento_jobs` y `send_due_notifications` (ejecutar periódicamente via cron)
- Usa `idempotency_key` compuesta (`KIND|vehiculo=X|target=YYYY-MM-DD`) para evitar duplicados

### `auth` — Autenticación
- `MyTokenObtainPairView`: extiende JWT para incluir claim `role`
- `GoogleLoginView`: verifica ID token Google, linkea por `google_sub` o email, emite JWT propio

---

## Estados de Orden de Trabajo

```
pendiente → en_proceso → finalizada
                      ↘ anulada
```

| Estado | Permite editar | Permite eliminar | Permite finalizar | Permite anular |
|---|---|---|---|---|
| Pendiente | Sí | Solo si turno es futuro | No | No |
| En proceso | Sí | No | Sí (requiere fecha_entrega) | Sí |
| Finalizada | No | No | — | No |
| Anulada | No | No | — | No |

---

## Endpoints principales

### Auth
| Método | URL | Descripción |
|---|---|---|
| POST | `/api/token/` | Login → JWT (access + refresh + role) |
| POST | `/api/token/refresh/` | Renovar access token |
| POST | `/api/auth/google/` | Login con Google ID Token |

### Clientes / Técnicos
| Método | URL | Descripción |
|---|---|---|
| GET/POST | `/api/clientes/` | Listar / Crear cliente |
| GET | `/api/clientes/{id}/historial/?vehiculo_id=X` | Historial (con verificación de permiso) |
| POST | `/api/clientes/{id}/acceso/` | Crear permiso de acceso |
| DELETE | `/api/clientes/{id}/eliminar_permiso/` | Revocar permiso |
| POST | `/api/tecnicos/registrar-establecimiento/` | Registro público taller + técnico |
| POST | `/api/tecnicos/{id}/crear_orden/` | Crear OT |
| PATCH | `/api/tecnicos/{id}/actualizar_orden/?orden_id=X` | Actualizar OT |
| GET | `/api/tecnicos/{id}/ordenes_del_taller/` | Todas las OTs del taller |

### Otros recursos
| Método | URL | Descripción |
|---|---|---|
| GET/POST | `/api/vehiculos/` | CRUD vehículos |
| POST | `/api/vehiculos/{id}/transferir-titularidad/` | Transferir propiedad |
| POST | `/api/ordenes/{id}/anular/` | Anular OT |
| GET | `/api/agendas/{id}/turnos-asignados/?fecha=YYYY-MM-DD` | Turnos del día |
| GET | `/api/talleres/{id}/clientes/` | Clientes del taller |

---

## Rutas Frontend

```
/ → /login
/login                                          Login (credenciales + Google)
/registrarse                                    Selector cliente/taller

[MainLayout]
  /cliente                                      Dashboard vehículos
  /cliente/permisos/:vehiculoId                 Gestionar permisos
  /cliente/historial/:vehiculoId                Historial OTs
  /cliente/turnos                               Turnos pasados/futuros
  /cliente/talleres                             Buscador talleres
  /cliente/talleres/:id/pedir_turno             Slots disponibles
  /cliente/pm                                   Próximo mantenimiento
  /cliente/config                               Configuración cuenta

  /taller/ordenes                               Lista/detalle OTs
  /taller/ordenes/:id/editar                    Editar OT
  /taller/form-orden                            Nueva OT
  /taller/clientes                              Clientes del taller
  /taller/vehiculos                             Vehículos del taller
  /taller/turnos                                Agenda de turnos
  /taller/config                                Configuración taller
```

---

## Flujo de autenticación

1. `POST /api/token/` → JWT (access + refresh + role)
2. Si role=`tecnico`: `GET /api/tecnicos/me/` → guarda `tecnicoId` y `tallerId` en localStorage
3. `AuthInterceptor` adjunta `Authorization: Bearer <access>` a todas las requests
4. En 401: interceptor llama a `POST /api/token/refresh/`, renueva y reintenta la request
5. Logout: limpia localStorage → `/login`

**JWT config:** access 20 min, refresh 14 días, rotación activada, blacklist activada

---

## Configuración relevante

- **Zona horaria**: `America/Argentina/Buenos_Aires`
- **Locale**: `es-AR` (backend y frontend)
- **CORS**: `CORS_ALLOW_ALL_ORIGINS = True` (solo desarrollo, cambiar en producción)
- **Teléfonos**: normalización automática a E.164 (`+54...`) via `normalize_ar_phone_to_e164()`
- **Contraseñas**: Argon2id con parámetros OWASP (m=19 MiB, t=2, p=1) en `autolog/hashers.py` + `PASSWORD_HASHERS` (desde el 06/12/2026; antes PBKDF2 de Django, unas 14 veces más lento por login). Los hashes PBKDF2 existentes se migran solos al próximo login. `autolog/settings_pbkdf2.py` existe **solo** para medir el "antes" en las pruebas de rendimiento
- **Google Client ID**: actualmente hardcodeado en `settings.py` y `login.ts` → mover a variables de entorno
- **WhatsApp**: configurado por env vars `WHATSAPP_TOKEN` y `WHATSAPP_PHONE_NUMBER_ID`

---

## Requisitos funcionales (resumen por módulo)

**Autenticación (AU):** Google OAuth2, auth por WhatsApp, prevención duplicidad, cierre manual, expiración automática por inactividad

**Perfiles (US):** Selección tipo usuario al registrarse (cliente/establecimiento), registro con datos básicos, edición de perfil, eliminación voluntaria de cuenta

**Clientes (CL):** Alta desde establecimiento, asociación con taller al crear OT, listado de clientes del taller, prevención de duplicados (teléfono/email)

**Vehículos (VH):** Registro por cliente o taller, titular único por vehículo, transferencia de titularidad (revoca permisos), permisos de visualización del historial, prevención de duplicados por patente

**Órdenes de Trabajo (OT):** Crear/editar/anular/finalizar OTs, máquina de estados, edición restringida al taller responsable, visualización filtrada por cliente/vehículo/patente/fecha

**Turnos (TU):** Días y horarios definidos por cada taller (por defecto lunes a sábado, dentro de 06:00-23:00), granularidad 1h, múltiples turnos por franja, asignación manual desde taller, crear OT desde agenda

**Mantenimiento (CM):** Estimación automática de próxima fecha y km, actualización automática al registrar nueva intervención, visualización en dashboard cliente

**Notificaciones (NOT):** WhatsApp 15 días antes del service estimado

---

## Requisitos no funcionales

- Disponibilidad 99%
- API responde < 2s en 95% de requests
- Soporta 100 usuarios concurrentes
- Responsive (computadoras, tablets, smartphones)
- Compatible con las 2 versiones estables recientes de Chrome, Firefox, Safari, Edge
- Cumple Ley 25.326 de Protección de Datos Personales (Argentina)
- HTTPS/TLS, JWT, RBAC
- Backup automático diario de BD
- Docker para portabilidad entre entornos

---

## Estado actual del código

### Implementado y funcional
- Auth completa: JWT + Google OAuth2 + refresh automático en frontend
- Registro público de clientes y talleres (con técnico admin en transacción atómica)
- CRUD completo: clientes, técnicos, talleres, vehículos (marcas/modelos), órdenes de trabajo
- Máquina de estados de OTs con transiciones automáticas
- Cálculo automático de próximo service al finalizar OT preventiva
- Sistema de permisos de acceso inter-entidades
- Agenda automática al crear taller (señal Django)
- Verificación de disponibilidad de turnos
- Notificaciones WhatsApp proactivas (sistema completo con idempotencia)
- Frontend con vistas diferenciadas por rol, signals reactivos, interceptor HTTP
- Historial de vehículos, gestión de permisos, transferencia de titularidad

### Pendiente / incompleto
- **`PracticaDeMantenimiento`**: archivo existe pero vacío
- **`Presupuestos`**: modelo vacío, app comentada en `INSTALLED_APPS`
- **`SuperUsuario`**: en UML pero no implementado como modelo separado (usa `is_superuser`)
- **`CliPedirTurno`**: fecha hardcodeada `'2025-08-25'`, extracción manual de tallerId desde URL
- **`AgendaViewSet`**: la lectura sigue abierta (`AllowAny`, "temporal para pruebas"); modificarla requiere ser técnico de ese taller
- **Señal de Agenda**: en `agendas/signals.py` pero puede no estar registrada en `apps.py`
- **Duplicado en `usuarios/urls.py`**: `router.register('clientes', ...)` aparece dos veces
- **Código legacy comentado**: varias vistas con versiones anteriores sin limpiar
- **`print()` / `console.log` de debug**: presentes en producción (quedan 4 `print()` en `usuarios/serializers.py` y ~80 `console.log` en el frontend)
- **Estado "vencido" de OT** (compromiso del 26/02/2026): no existe; los estados siguen siendo `pendiente / en_proceso / finalizada / anulada`
- **Pantalla de registro de cliente** (`components/registro/form-clientes/`): ninguno de los cambios pedidos el 03/03/2026 está aplicado (ver la sección "Compromisos con los docentes")

---

## Estado de las pruebas (etapa actual del proyecto)

El trabajo actual se centra en **pruebas y calidad**, no en nuevas funcionalidades.

| Tipo | Herramienta | Ubicación | Estado |
|---|---|---|---|
| Interfaz / E2E | Playwright (+ guía Katalon) | `PRUEBAS/03-INTERFAZ/`, `PRUEBAS/logs/` | Ejecutadas el 11/04/2026: 36 casos → 30 OK, 6 omitidos, 0 fallidos. **Falta** el documento de plan de interfaz y los videos |
| Servicios (API) | Postman | `PRUEBAS/01-SERVICIOS/` | Ejecutadas el 11/05/2026: 5 casos (AU-01, VH-04, OT-01, OT-04, TU-02), defectos D1–D3, fix D2 en `agendas/views.py`. **Falta** revisar la cobertura ≥ 80 % de RF de negocio y grabar el video |
| Rendimiento (carga) | JMeter 5.6.3 | `PRUEBAS/02-RENDIMIENTO/`, informe en `EXPLICACION/PRUEBAS_RENDIMIENTO.md` | Ejecutada el 06/12/2026 (carga_10, carga_100, pico_login_100), PBKDF2 vs Argon2id. **Falta** el video |
| Rendimiento (estrés) | JMeter (grupo 04 del `.jmx`) + `grafico_actividad.py` | `PRUEBAS/02-RENDIMIENTO/` | Ejecutada el 06/12/2026 (25 a 500 usuarios, con repeticiones cerca del quiebre) y el 23/12/2026 como rampa continua de 0 a 500 usuarios (`rampa_500`) con gráfico en vivo. **Falta** el video |
| Medición de 1 característica de calidad | JMeter + Excel | `EXPLICACION/MEDICION_EFICIENCIA_DESEMPENO.md`, `PRUEBAS/02-RENDIMIENTO/Mediciones_Eficiencia_Desempeno.xlsx` | Hecha: Eficiencia de desempeño (ISO/IEC 25010:2011). Revisar y subir |

### Pruebas de rendimiento (JMeter)
- Instructivo completo en `PRUEBAS/02-RENDIMIENTO/README_RENDIMIENTO.md`. Requiere `BACKEND/venv`, JMeter en `C:\apache-jmeter-5.6.3` y Java (Temurin 21 JRE)
- Datos: `seed_rendimiento.py` crea "Taller Rendimiento" (`taller_id=1`, `agenda_id=1`), `tecnico_perf`, un cliente auxiliar con permiso y N clientes `cliente_perfNNN` (contraseña `Perf2025!`). Bases limpias por variante en `bases/` (`base_carga_100_<pbkdf2|argon2>`, `base_estres_1000_<...>`; no se versionan)
- Ejecución: `ejecutar_serie.ps1 -Variante argon2|pbkdf2` (o `ejecutar_escenario.ps1` para uno suelto). Cada corrida restaura la base, levanta Django, mide CPU y memoria y deja su carpeta en `resultados/`. `validez.json` marca inválida la corrida si Windows entró en espera moderna (pasó el 05/12; esas corridas están en `resultados_descartadas/`). **Correr con el equipo enchufado, pantalla encendida y tapa abierta**
- El `.jmx` cubre 34 de 42 endpoints de negocio (80,95 %, ver `MATRIZ_COBERTURA.md`), asigna una fila del CSV por hilo y verifica código, duración ≤ 2 s y contenido de cada respuesta
- **Resultados (06/12/2026):** con 100 clientes concurrentes el grupo de clientes no tiene errores; el ~1,5 % de error de `carga_100` viene de 5 listados del taller sin paginar (`/talleres/{id}/clientes/`, `/clientes/`, `/tecnicos/{id}/ordenes_del_taller/`, `/vehiculo/`, `/talleres/{id}/vehiculos/`; p95 de 3,3 a 7,5 s con 10 técnicos). Con Argon2id el p95 del login bajó de 1288 a 113 ms y la saturación en estrés pasó de 75–100 usuarios a 200–300
- **Rampa de estrés (`rampa_500`):** el grupo 04 sube de 0 a 500 usuarios a razón de 1 por segundo y sigue 60 s en meseta (`loops_estres=-1`, `duracion_estres=560`). Se corre con `ejecutar_serie.ps1 -Variante argon2 -Solo rampa` (o `-Nombres rampa_500`). No entra en el Excel de mediciones porque `generar_mediciones.py` la excluye. Resultado del 23/12/2026 (`resultados/20261223-1103_rampa_500_argon2`): caudal útil máximo de 140 respuestas correctas/s con 154 usuarios (a los 2:30) y quiebre a los 4:06 con 250 usuarios. En total fueron 60 501 peticiones con 41 % de error, casi todo por superar los 2 s. Coincide con la saturación de 200–300 usuarios del 06/12. La CPU total nunca pasó del 50 % sostenido, así que el límite está en `runserver` y SQLite, no en el procesador
- **Gráfico de actividad (estilo Locust):** `grafico_actividad.py` + `plantilla_grafico.html`, sin dependencias (usa el Python del venv). Muestra 4 paneles con el mismo eje de tiempo: usuarios activos, respuestas correctas y errores por segundo, mediana y p95 (con la línea de 2 s) y CPU. Marca el **punto de quiebre** (p95 > 2 s o errores > 1 % durante 5 s seguidos, en ventana de 10 s) y el **caudal máximo** (solo con respuestas correctas)
  - En vivo: `..\..\BACKEND\venv\Scripts\python.exe grafico_actividad.py --vivo` antes de lanzar la corrida; abre `http://127.0.0.1:8089` y toma la carpeta nueva de `resultados/`. Tiene botones **Detener** (Shutdown: deja terminar las peticiones en curso) y **Cortar ya** (StopTestNow), que usan el puerto UDP de JMeter. La corrida cortada a mano queda con `detenida_manualmente` en `validez.json`
  - Al terminar, `ejecutar_escenario.ps1` deja `grafico_actividad.html` en la carpeta de la corrida. Ese archivo tiene **Reproducir** (de ×1 a ×60) para mostrar la corrida acelerada en el video
- **Arreglos del entorno (23/12/2026):** `ejecutar_escenario.ps1` precalienta los contadores de Windows (CIM: la primera consulta puede tardar ~100 s) y espera hasta 60 s la primera lectura. Además, levanta Django con `PYTHONUTF8=1`, porque los `print()` con emojis daban HTTP 500 con la consola en cp1252 (ya se quitaron de `usuarios/views.py`), y anota en `validez.json` los errores 500 del servidor. Las corridas fallidas o de prueba están documentadas en `resultados_descartadas/README.md`. Las carpetas de corridas y `bases/` están en `.gitignore`
- **Cuello de botella pendiente:** esos 5 listados (N+1 en los serializers y sin paginación). Optimización opcional: `select_related` / `prefetch_related` / serializer liviano / paginación
- Limitaciones del entorno: SQLite (`database is locked` con escrituras concurrentes), `runserver` (cola de 10 conexiones: una ráfaga de 100 logins simultáneos se rechaza en ~90 %) y JMeter en la misma PC
- Historial: la corrida del 08/10/2026 (2510 requests, p95 193 ms) tuvo un pico real de 39 hilos, no de 100, y no demostraba RNF-RD-03

---

## Requisitos de la cátedra y compromisos con los docentes

Fuentes: `resumen pendientes autolog.xlsx` (avance por requisito; tiene una hoja "Compromisos" con el estado de cada uno) y `Compromisos Autolog.docx` (minutas de las reuniones). Estado verificado contra el código y el historial de git al **02/12/2026**.

### Avance por requisito para aprobar

| Requisito | Avance | Qué falta |
|---|---|---|
| **Regularización:** aplicación andando con todos los compromisos implementados | 70 % | Compromisos del 03/03/2026 (registro), estado "vencido" de OT, Presupuestos y PracticaDeMantenimiento |
| Plan de pruebas | 40 % | Hay plan de servicios y de rendimiento; falta el de interfaz y unificarlos (el alcance pedido no está claro: figura con "???" en el Excel) |
| Pruebas de código estático | 100 % | — |
| Set de pruebas de servicios (Postman) | 90 % | Confirmar la cobertura ≥ 80 % de los RF de negocio (hoy son 5 casos), subir a Drive y grabar el video |
| Pruebas de rendimiento (JMeter) | 90 % | Video de la ejecución (con el gráfico en vivo o la reproducción de `rampa_500`) y subir a Drive. Opcional: optimizar los 5 listados del taller y volver a medir |
| Pruebas de interfaces gráficas | 60 % | Documento de plan, revisar los 6 casos omitidos, videos, subir a Drive y avisar por mail |
| Medición de 1 característica de calidad | 90 % | Hecha (Eficiencia de desempeño, documento + Excel con la comparación PBKDF2 vs Argon2id). Falta revisión del equipo, subir a Drive y explicarla en el video final |

Cada entrega de pruebas lleva **videos** de la ejecución y se sube a la carpeta de Drive de la cátedra.

### Compromisos por reunión

**18/11/2025**
- [~] Completar todos los RF y RNF de la ERS: el núcleo está hecho; faltan Presupuestos, PracticaDeMantenimiento, el estado "vencido" y los RNF de infraestructura (Docker, backup, HTTPS), que no tienen evidencia en el repo
- [~] Pruebas de rendimiento, servicios e interfaces: ver la tabla de arriba
- [ ] Métricas: elegir una característica de calidad o RNF y verificarla con una aplicación
- [ ] Documento con las tecnologías usadas en cada entrega (Postman, JMeter 5.6.3, Playwright, Katalon)
- [ ] Video explicativo de la problemática y la solución, con demo y explicación de las métricas
- [~] Detalle de avances (el Excel y este archivo)

**26/02/2026** (resueltos casi todos en los commits del 28/02 al 03/03/2026)
- [x] Validar y normalizar formatos en los formularios de entrada
- [x] Formato de las alertas de error (se eliminaron los `alert()`)
- [x] Nueva OT desde el taller: mostrar solo el nombre del cliente y como detalle los datos necesarios
- [x] Formularios responsivos (nuevo cliente, nuevo vehículo, configuración)
- [ ] Estado "vencido"/"superado" de la OT cuando el cliente no se presentó
- [x] Validación de contraseñas (longitud mínima y al menos una mayúscula)
- [x] App responsiva, sobre todo la parte del cliente
- [~] Módulo de notificaciones completo. Falta confirmar que la ERS aclare que se usa la fecha estimada y no el kilometraje

**03/03/2026**: pantalla de registro de cliente (`form-clientes`). Nada aplicado todavía.
- [ ] Etiquetas "Nombres" y "Apellidos" (hoy dicen "Nombre" y "Apellido")
- [ ] Usar DNI o mail como identificador y sacar el `username`, que hoy es obligatorio
- [ ] Marcar visualmente los campos obligatorios
- [ ] "Ojo" para ver la contraseña
- [ ] El teléfono no debe ser único (hoy `Usuario.telefono` tiene `unique=True`). Si se cambia, también hay que ajustar en la ERS el requisito CL de prevención de duplicados por teléfono
- [ ] Campo DNI con el tamaño justo (hoy ocupa todo el ancho y no limita la longitud)
- [~] Validar el email o el teléfono: hay validación de formato; falta confirmar si se pedía una verificación real
- [ ] Botones Aceptar / Cancelar (hoy solo existe "Registrar cliente")

Referencias: `[x]` cumplido · `[~]` parcial · `[ ]` pendiente

### Próximos pasos (por prioridad)
1. Cambios de la pantalla de registro (03/03/2026) y estado "vencido" de OT → cierra la regularización
2. Plan de pruebas de interfaz y revisión de la cobertura de servicios (≥ 80 % de los RF de negocio)
3. Videos de cada tipo de prueba (rendimiento: seguir `README_RENDIMIENTO.md`), el documento de tecnologías y el video final con la demo
4. Consultar a la cátedra qué significa "tiempo mínimo de una petición individual" en la consigna de rendimiento
5. (Opcional) Optimizar los 5 listados del taller sin paginar y volver a medir
6. (Opcional) Borrar las acciones rotas `tecnicos/{id}/crear_orden|actualizar_orden|eliminar_orden` (usan el campo `tecnico` retirado de `OrdenDeTrabajo`) y corregir el alta de cliente desde el técnico (teléfono vacío)

---

## Decisiones de diseño documentadas

- El equipo eligió agrupar entidades por funcionalidad en 7 apps Django (en vez de una app por entidad). Justificación en `BACKEND/estructuraAppsDeProyecto.md`
- El UML original (`BACKEND/UML/autologUML.puml`) incluía `SuperUsuario`, `Presupuesto` y `PracticaMantenimiento` con relaciones más ricas. La implementación actual es un subconjunto de ese diseño
- El campo `tecnico` en `OrdenDeTrabajo` fue cambiado de FK a `AdministradorTecnico` a un simple `CharField responsable_tecnico`
- La actualización optimista en `TaOrdenes` (frontend) actualiza la UI inmediatamente y hace rollback si el backend falla
