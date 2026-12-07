# Informe de pruebas de rendimiento de AutoLog

UTN FRD · Ingeniería y Calidad de Software

Serie comparativa del 06/12/2026 · Apache JMeter 5.6.3

## Objetivo y cobertura

Medir los tiempos de respuesta, la tasa de error, la concurrencia efectiva y el consumo de recursos de AutoLog. La carga nominal permite evaluar los RNF-RD-02 y RNF-RD-03. El estrés caracteriza la degradación por escalón y permite comparar el efecto del cambio de hash de contraseñas.

El plan cubre **34 de 42 operaciones HTTP de negocio (80,95 %)**. Por separado, incluye el login JWT. Se ejercitan lecturas y escrituras de clientes y taller, entre ellas consultas de vehículos y órdenes de trabajo (OT), altas, permisos y operaciones del taller. El perfil de estrés reduce la mezcla a un login por hilo y cinco iteraciones de cuatro consultas de cliente. Los grupos activos se ejecutan sucesivamente. [Matriz de cobertura y operaciones excluidas](../PRUEBAS/02-RENDIMIENTO/MATRIZ_COBERTURA.md#cobertura-actual).

## Entorno y metodología

El ensayo se ejecutó en Windows 11 Pro de 64 bits (10.0.26300), Intel Core i5-1135G7 con cuatro núcleos y ocho procesadores lógicos y 11,70 GiB de RAM. Django 5.2.4 se ejecutó con Python 3.13.7 y `runserver --noreload`. JMeter se ejecutó en la misma PC con Java Temurin 21.0.13.1+2. Las corridas consignan el commit `f8a06ef` y el módulo de settings en `escenario.json`.

Se prepararon snapshots SQLite independientes por variante, con 100 clientes para carga y 1000 para estrés. Cada cliente de prueba tiene un vehículo y tres órdenes de historial. La base se restauró antes de cada corrida. Se registraron JTL, reporte HTML, resumen y muestreo CIM de CPU y memoria. La comparación utiliza las 30 corridas válidas del 06/12, incluidas cuatro repeticiones y dos pruebas de humo de 90 muestras sin fallos. [Procedimiento de reproducción](../PRUEBAS/02-RENDIMIENTO/README_RENDIMIENTO.md).

| Escenario | Perfil de JMeter |
|---|---|
| `carga_10` | 10 clientes y 2 hilos de taller, con 10 y 5 iteraciones respectivamente y ramp-up de 10 s. El grupo 03 agrupa 10 logins en una barrera. |
| `carga_100` | 100 clientes y 10 hilos de taller, con 10 y 5 iteraciones respectivamente y ramp-up de 30 s. El grupo 03 escala 100 logins en 60 s, con barrera de 1. |
| `pico_login_100` | 100 hilos de login con ramp-up de 1 s y barrera de 100. |
| `estres_N` | 25, 50, 75, 100, 150, 200, 300, 400 y 500 hilos, con ramp-up de 10 s y 5 iteraciones. |

## Resultados de carga

Cada celda con dos valores muestra **PBKDF2 → Argon2id**. El p95 global incluye todas las muestras y el p95 de login agrupa solo autenticación. El throughput cuenta muestras exitosas y fallidas.

| Escenario | Muestras por variante | Errores | p95 global (ms) | p95 login (ms) | Solicitudes ≤ 2 s | Muestras/s |
|---|---:|---:|---:|---:|---:|---:|
| `carga_10` | 1 344 | 0,00 % → 0,00 % | 281,00 → 55,75 | 1 456,20 → 325,20 | 100,00 % → 100,00 % | 5,36 → 5,40 |
| `carga_100` | 12 370 | 1,56 % → 1,51 % | 230,45 → 167,00 | 1 292,95 → 113,90 | 98,44 % → 98,49 % | 28,17 → 27,71 |
| `pico_login_100` | 100 | 97,00 % → 89,00 % | 2 060,55 → 430,95 | 2 060,55 → 430,95 | 91,00 % → 100,00 % | 45,79 → 197,63 |

En `carga_100`, el grupo 01 completó 11 200 muestras sin fallos con cada variante y alcanzó 100 hilos sostenidos durante al menos 10 s según el criterio de observación. El grupo de taller concentró los errores, 193 y 187, todos por aserción de duración sobre respuestas HTTP 200. Los 100 logins escalonados del grupo 03 fueron exitosos en las dos corridas.

El **RNF-RD-02 cumple globalmente** en carga nominal. El p95 de cinco listados supera el criterio diagnóstico de 2 s. Para el **RNF-RD-03**, se demuestra la concurrencia del perfil cliente y el criterio temporal global, con cumplimiento parcial en la evaluación conjunta por los errores del taller.

En el pico sincronizado, el *backlog* de 10 conexiones de `runserver` coincidió con 88 rechazos de conexión con PBKDF2 y 89 con Argon2id. PBKDF2 agregó nueve fallos por duración de respuestas HTTP 200. Hubo 3 y 11 logins exitosos, respectivamente. Los rechazos rápidos quedan dentro del umbral temporal y cuentan en el throughput.

## Resultados de estrés

Los porcentajes centrales son las medianas por escalón y variante. Cuando hubo dos corridas, se muestran ambas tasas entre paréntesis en orden de ejecución.

| Usuarios | Error PBKDF2 | Error Argon2id |
|---:|---:|---:|
| 25 | 0,00 % | 0,00 % |
| 50 | 0,00 % | 0,00 % |
| 75 | 14,67 % (16,00 % / 13,33 %) | 0,00 % |
| 100 | 46,50 % (40,00 % / 53,00 %) | 0,00 % |
| 150 | 70,00 % | 0,00 % |
| 200 | 73,00 % | 11,75 % (7,50 % / 16,00 %) |
| 300 | 85,67 % | 62,89 % (57,89 % / 67,89 %) |
| 400 | 88,50 % | 77,18 % |
| 500 | 92,60 % | 84,16 % |

El último nivel observado con 0 % de error subió de **50 a 150** usuarios. El primer escalón con mediana superior al 20 % pasó de **100 a 300**. Las dos ejecuciones de cada escalón repetido quedan del mismo lado del 20 %. Ninguna mediana cayó en la zona de alerta (> 15 % y ≤ 20 %), aunque se observaron corridas individuales al 16,00 % con PBKDF2 a 75 y con Argon2id a 200.

Con PBKDF2, los rechazos de login produjeron respuestas 401 en las consultas dependientes. Con Argon2id se observaron 315 y 672 fallos a 200 hilos, compuestos por 15 y 32 respuestas HTTP 500 en los logins y 300 y 640 respuestas 401 en las consultas dependientes. A 300 hilos aparecieron 148 y 159 timeouts de lectura de ~15 s, junto con 350 fallos de duración en GET en cada corrida. Los 401 siguieron siendo la categoría más numerosa. A 500 hilos, hubo 635 rechazos de conexión y 328 timeouts. [Reporte de 200 hilos con Argon2id](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1146_estres_200_argon2/reporte_html/index.html), [reporte de 300 hilos con Argon2id](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1147_estres_300_argon2/reporte_html/index.html).

El p95 mediano de las consultas exitosas con Argon2id subió de **194,95 ms** a 150 hilos a **1 056,88 ms** a 200 y **1 559,15 ms** a 300. El throughput a 300 hilos fue de 115,93 muestras/s con Argon2id y 185,41 con PBKDF2, con tasas respectivas de error de 62,89 % y 85,67 %. Los fallos rápidos explican por qué una tasa mayor de muestras procesadas puede acompañar una caída en el desempeño.

## Comparación de autenticación y recursos

Argon2id usa 19 MiB por verificación concurrente, dos pasadas y paralelismo 1. PBKDF2-SHA256 usaba 1 000 000 de iteraciones. En carga nominal, el p95 de login mejoró **91,19 %** y la CPU promedio del servidor bajó de **13,97 % a 9,98 %**. El p95 sin login pasó de 167,00 a 168,00 ms. El máximo muestral de CPU bajó de 72,50 % a 29,38 % y la memoria privada máxima subió de **131,59 a 148,88 MiB**. Argon2id cumple las metas propuestas de CPU promedio < 70 % y memoria privada máxima < 512 MiB. [Definiciones, parámetros y resultados por RNF](MEDICION_EFICIENCIA_DESEMPENO.md), [Excel de medición](../PRUEBAS/02-RENDIMIENTO/Mediciones_Eficiencia_Desempeno.xlsx).

## Hallazgos y defectos

- **Listados del taller sin paginar.** Con Argon2id, `GET /api/talleres/{id}/clientes/` tuvo p95 de 7 581,80 ms, `GET /api/clientes/` 7 556,40 ms, `GET /api/tecnicos/{id}/ordenes_del_taller/` 6 420,20 ms, `GET /api/vehiculo/` 6 179,90 ms y `GET /api/talleres/{id}/vehiculos/` 3 592,70 ms. En el listado de vehículos el serializer carga historial de OT y marca con modelos por vehículo, lo que favorece consultas N+1 y respuestas voluminosas. Quedan pendientes la paginación, las cargas de relaciones con `select_related` y `prefetch_related` y serializers livianos para los listados.
- **Acciones de OT del técnico.** Las rutas `tecnicos/{id}/crear_orden`, `actualizar_orden` y `eliminar_orden` siguen usando `tecnico` o `tecnico_id`, campos retirados de la OT. El flujo vigente usa `/api/ordenes/`. [Clasificación de la matriz](../PRUEBAS/02-RENDIMIENTO/MATRIZ_COBERTURA.md#decisiones-de-clasificación).
- **Alta de cliente desde el técnico.** El serializer valida los datos dentro de `usuario`. La vista los busca fuera del objeto y entrega al modelo un teléfono vacío que impide el guardado. [Clasificación de la matriz](../PRUEBAS/02-RENDIMIENTO/MATRIZ_COBERTURA.md#decisiones-de-clasificación).
- **Bloqueos de SQLite.** Se registró `database is locked` en corridas anteriores y también en la serie válida, por ejemplo a 200 hilos con Argon2id al guardar `OutstandingToken`. [Log histórico de carga](../PRUEBAS/02-RENDIMIENTO/resultados_descartadas/20261205-1738_carga_100/servidor.stderr.log#L1505), [log de estrés válido](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1146_estres_200_argon2/servidor.stderr.log#L1521).
- **Cola de `runserver` y contención.** Los rechazos de conexión dominaron la ráfaga de 100 logins. En estrés con Argon2id también se observó degradación de los GET y timeouts de login de 15 s. La cola de escucha, la contención de CPU y las escrituras concurrentes en SQLite condicionan el límite observado.

## Limitaciones

Django y JMeter comparten CPU y memoria en una única máquina. El servidor de desarrollo usa un solo proceso con hilos y SQLite serializa escrituras. Los niveles observados caracterizan este entorno y este plan, con los grupos en secuencia y *think time* de 0,5–1,5 s donde corresponde. La ERS prevé PostgreSQL para producción. La mezcla sintética, los endpoints excluidos y las pocas repeticiones cerca del cruce delimitan la generalización de la capacidad medida. En la ráfaga, el resumen de recursos tiene una sola lectura CIM por variante.

## Historial

**08/10/2026.** El plan original registró **2 510 solicitudes, 0 % de error, p95 global de 193,45 ms** (193 ms redondeado) y 11,01 solicitudes/s. El JTL confirma un pico real de **39 hilos** y un máximo de **1 hilo activo en el grupo 03**. Se incorpora la fila de detalle de OT omitida en la tabla anterior. La concurrencia observada en esa corrida quedó por debajo de la meta de 100. [Reporte JMeter de octubre](../PRUEBAS/02-RENDIMIENTO/reporte_html/index.html), [JTL de octubre](../PRUEBAS/02-RENDIMIENTO/resultados.jtl).

| Operación de octubre | Muestras | Prom. (ms) | p90 (ms) | p95 (ms) | p99 (ms) | Máx. (ms) |
|---|---:|---:|---:|---:|---:|---:|
| GET /api/talleres/{id}/vehiculos/ | 50 | 389,98 | 662,10 | 703,70 | 779,00 | 779,00 |
| POST /api/token/ (login) | 110 | 206,59 | 249,60 | 260,45 | 303,79 | 305,00 |
| POST /api/token/ (login concurrente) | 100 | 185,62 | 191,90 | 198,85 | 216,99 | 217,00 |
| GET /api/ordenes/ (listado OT del taller) | 50 | 30,98 | 60,30 | 71,15 | 77,00 | 77,00 |
| POST /api/ordenes/ (crear OT) | 50 | 27,84 | 49,30 | 63,35 | 89,00 | 89,00 |
| GET /api/agendas/{id}/turnos-asignados/ | 50 | 10,44 | 15,00 | 30,45 | 39,00 | 39,00 |
| GET /api/ordenes/vehiculo/{id}/historial/ | 50 | 13,02 | 17,70 | 20,70 | 179,00 | 179,00 |
| GET /api/clientes/vehiculos/ (mis vehículos) | 500 | 10,03 | 15,00 | 19,00 | 28,98 | 60,00 |
| GET /api/ordenes/{id}/ (detalle OT creada) | 50 | 8,92 | 13,00 | 15,90 | 36,00 | 36,00 |
| GET /api/clientes/{id}/historial/ (historial del vehículo) | 500 | 7,83 | 12,00 | 15,00 | 35,97 | 52,00 |
| GET /api/clientes/{id}/service/ (próximo mantenimiento) | 500 | 5,81 | 9,00 | 11,00 | 25,92 | 35,00 |
| GET /api/talleres/ (listado de talleres) | 500 | 4,86 | 8,00 | 9,00 | 16,97 | 31,00 |
| Total | 2510 | 31,72 | 180,00 | 193,45 | 377,67 | 779,00 |

**05/12/2026 y madrugada del 06/12.** Trece corridas iniciaron durante la espera moderna de Windows. Los eventos Kernel-Power 506/507 permitieron identificarlas y agregar el control que registra `validez.json`. Tres corridas PBKDF2 del 05/12 (`smoke3`, `carga_10` y `pico_login_100`) ya usaban el plan completo y pasaron el control de energía, pero son anteriores a la organización por variantes. Estas 16 carpetas quedan como historial fuera de la comparación. [Detalle y reportes de las corridas archivadas](../PRUEBAS/02-RENDIMIENTO/resultados_descartadas/README.md).

## Evidencia por corrida

Cada enlace abre el `reporte_html/index.html` de la ejecución. En la misma carpeta se conservan el JTL, los JSON de escenario, validez y resumen y la serie de recursos.

| Escenario | PBKDF2 | PBKDF2 rep. 2 | Argon2id | Argon2id rep. 2 |
|---|---|---|---|---|
| `smoke` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1102_smoke_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1103_smoke_argon2/reporte_html/index.html) | — |
| `carga_10` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1105_carga_10_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1128_carga_10_argon2/reporte_html/index.html) | — |
| `carga_100` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1109_carga_100_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1132_carga_100_argon2/reporte_html/index.html) | — |
| `pico_login_100` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1117_pico_login_100_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1140_pico_login_100_argon2/reporte_html/index.html) | — |
| `estres_25` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1118_estres_25_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1141_estres_25_argon2/reporte_html/index.html) | — |
| `estres_50` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1119_estres_50_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1142_estres_50_argon2/reporte_html/index.html) | — |
| `estres_75` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1120_estres_75_pbkdf2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1152_estres_75_pbkdf2_rep2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1143_estres_75_argon2/reporte_html/index.html) | — |
| `estres_100` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1121_estres_100_pbkdf2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1153_estres_100_pbkdf2_rep2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1144_estres_100_argon2/reporte_html/index.html) | — |
| `estres_150` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1122_estres_150_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1145_estres_150_argon2/reporte_html/index.html) | — |
| `estres_200` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1123_estres_200_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1146_estres_200_argon2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1154_estres_200_argon2_rep2/reporte_html/index.html) |
| `estres_300` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1124_estres_300_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1147_estres_300_argon2/reporte_html/index.html) | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1156_estres_300_argon2_rep2/reporte_html/index.html) |
| `estres_400` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1125_estres_400_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1149_estres_400_argon2/reporte_html/index.html) | — |
| `estres_500` | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1126_estres_500_pbkdf2/reporte_html/index.html) | — | [HTML](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1150_estres_500_argon2/reporte_html/index.html) | — |
