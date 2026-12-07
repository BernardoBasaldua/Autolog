# Medición de la eficiencia de desempeño de AutoLog

UTN FRD · Ingeniería y Calidad de Software

Característica de calidad del producto según **ISO/IEC 25010:2011, primera edición**.

## Objetivo de la medición

Evaluar los tiempos de respuesta, la capacidad y el uso de recursos de la API de AutoLog bajo carga nominal y creciente, desde la perspectiva de usuarios de cliente y taller y del equipo que opera el backend. La medición se aplica a los flujos HTTP cubiertos por el plan de JMeter en el entorno de ensayo descripto abajo.

| Pregunta GQM | Métricas que la responden |
|---|---|
| ¿Qué proporción de solicitudes responde en el tiempo de la ERS y dónde se concentra la latencia? | Porcentaje de solicitudes ≤ 2 s y < 2 s, p95 global sin login, p95 por endpoint y p95 del login nominal y en ráfaga. |
| ¿Cuántos usuarios están activos a la vez sin errores y a partir de qué nivel aparecen fallos generalizados? | Usuarios concurrentes sostenidos sin errores, tasa de error, throughput, punto de saturación y diagnósticos de estrés. |
| ¿Qué recursos usa el servidor con la carga esperada? | CPU promedio y memoria privada máxima del servidor. |

## Árbol de requisitos no funcionales

**Eficiencia de desempeño**

- **Comportamiento temporal → RNF-RD-02.** «El tiempo de respuesta de la API no deberá superar los 2 segundos en el 95% de las solicitudes.» El criterio textual es `≤ 2000 ms` para al menos el 95 %. También se reporta el criterio operativo estricto `< 2000 ms`.
- **Capacidad → RNF-RD-03.** «La aplicación deberá soportar al menos 100 usuarios concurrentes sin afectar su desempeño.» Se operacionaliza con al menos 100 hilos de cliente observados en simultáneo durante 10 s, con una separación de hasta 2 s entre observaciones y cero fallos en el grupo. Para interpretar «sin afectar su desempeño» se consideran además RNF-RD-02 y la tasa de error nominal. El pico aislado de hilos se reporta como diagnóstico.
- **Utilización de recursos → metas propuestas para el ensayo.** La ERS no fija un RNF explícito de consumo. Se propone **CPU promedio de Django < 70 %** de la capacidad lógica total del equipo y **memoria privada máxima < 512 MiB** bajo carga nominal. La primera meta reserva margen de CPU para picos y la segunda fija un presupuesto de medio GiB para el proceso Django que se pueda controlar entre corridas del mismo entorno.

Los códigos y las citas se verificaron en la página 18 de la [ERS AutoLog 1.0.0](../ERS_AutoLog_1.0.0.pdf#page=18).

## Métricas y criterios

Todas las escalas son de **razón**, con cero interpretable. Los conteos de usuarios son discretos y los porcentajes se expresan de 0 a 100. Para el p95 se ordena `elapsed` en ms y se aplica el método LEGACY de Commons Math, con rango `0,95 × (n + 1)`, interpolación lineal y límites en los extremos. Se agrupa por label para el p95 por endpoint. Los labels que contienen `token` identifican el login en este plan.

| Subcaracterística | Métrica | Fórmula y unidad | Método y escenario | Criterio de aceptación |
|---|---|---|---|---|
| Comportamiento temporal | p95 global sin login | Percentil 95 de `elapsed` de las solicitudes HTTP sin login, en ms. | JMeter, JTL de `carga_100`. Incluye solicitudes fallidas. | ≤ 2000 ms, diagnóstico operativo. |
| Comportamiento temporal | p95 de login nominal | Percentil 95 de `elapsed` de los logins, en ms. | JMeter, JTL de `carga_100`, logins de los grupos activos. Incluye solicitudes fallidas. | ≤ 2000 ms, diagnóstico operativo. |
| Comportamiento temporal | p95 de login en ráfaga | Percentil 95 de `elapsed` de los logins, en ms. | JMeter, JTL de `pico_login_100`. Incluye solicitudes fallidas. | Diagnóstico sin umbral de aceptación. |
| Comportamiento temporal | p95 por endpoint | Percentil 95 de `elapsed` por label, en ms. | JMeter, `resumen.json/por_label` de `carga_100`, con éxitos y fallos. | ≤ 2000 ms por label, diagnóstico operativo. |
| Comportamiento temporal | % de solicitudes < 2 s | `100 × solicitudes con elapsed < 2000 / solicitudes HTTP`. | JMeter, JTL de `carga_100`. Incluye login y fallos. | ≥ 95 %, criterio operativo estricto. |
| Comportamiento temporal | % de solicitudes ≤ 2 s | `100 × solicitudes con elapsed ≤ 2000 / solicitudes HTTP`. | JMeter, JTL de `carga_100`. Incluye login y fallos. | ≥ 95 %, criterio textual de RNF-RD-02. |
| Capacidad | % error nominal | `100 × muestras con success=false / muestras`. | JMeter, resumen global de `carga_100`. Cuenta fallos HTTP, de conexión y de aserciones. | 0 %, criterio operativo. |
| Comportamiento temporal | Throughput nominal | `muestras / segundos entre el primer inicio y el último fin`, en muestras/s. | JMeter, resumen global de `carga_100`. La ventana incluye los intervalos entre grupos. | Diagnóstico sin umbral de aceptación. |
| Capacidad | Usuarios concurrentes sostenidos sin errores | Máximo de los mínimos de `grpThreads` en ventanas observadas de ≥ 10 s del grupo 01. | JMeter, JTL de `carga_100`. Se ordenan observaciones por `timeStamp + elapsed`. Un hueco > 2 s corta la ventana. Si el grupo registra un fallo se computa 0. | ≥ 100, criterio operativo para RNF-RD-03. |
| Capacidad | Punto de saturación | Primer nivel de usuarios cuya mediana de % error supere 20 %. | JMeter, serie `estres_N_<variante>`, con `estres_N_<variante>_repK` cuando existan. Se verifica que estén medidos los escalones previstos hasta el cruce. | Saturación por encima de 100 usuarios, criterio operativo. Entre más de 15 % y hasta 20 % se considera zona de alerta. |
| Utilización de recursos | CPU servidor promedio | Media de las lecturas de CPU del proceso, normalizadas por procesadores lógicos, en %. | Windows CIM y `resumen.json` de `carga_100`, en la ventana del JTL. | < 70 %, propuesto. |
| Utilización de recursos | Memoria privada máxima del servidor | `máximo de WorkingSetPrivate / 2^20`, en MiB. | Windows CIM y `resumen.json` de `carga_100`, en la ventana del JTL. | < 512 MiB, propuesto. |

El porcentaje temporal usa muestras HTTP identificadas por el método en el label. Las muestras de control como `CSV_INVALIDO` quedan fuera de ese denominador y se reflejan como fallos en el resumen global. Un error rápido puede quedar dentro de dos segundos, por lo que el porcentaje temporal se lee junto con la tasa de error. Los p95, porcentajes y estados se calculan antes del redondeo visual del Excel.

La hoja **Estrés** agrega diagnósticos por corrida. `% logins fallidos` es `100 × logins con success=false / logins` y el `p95 exitosas sin login` usa solo solicitudes HTTP con `success=true` de los demás endpoints. El throughput y la CPU máxima usan la ventana del resumen. Si ningún nivel supera el 20 % y se completó la serie, se informa un límite inferior de saturación (`> mayor nivel medido`). En una serie parcial, un escalón faltante previo al cruce deja la saturación sin determinar.

## Procedimiento de medición

1. **Entorno de referencia.** La evidencia de `20261206-1132_carga_100_argon2/escenario.json` registra Intel Core i5-1135G7 de 11.ª generación a 2,40 GHz, 4 núcleos y 8 procesadores lógicos, 12 564 410 368 bytes de RAM (aprox. 11,70 GiB), Windows 11 Pro de 64 bits `10.0.26300`, Python `3.13.7`, Django `5.2.4`, JMeter `5.6.3`, Java Temurin `21.0.13.1+2` LTS y commit `f8a06ef`. Para cada ejecución, registrar la configuración real en `escenario.json` y comprobar su comparabilidad en **Entorno**.
2. **Datos.** Preparar cuatro snapshots SQLite, uno de carga y otro de estrés por variante, con `DJANGO_SETTINGS_MODULE` seleccionado antes del seed. Usar 100 clientes para carga y 1000 para estrés, cada uno con un vehículo y tres órdenes de historial. Restaurar el snapshot antes de cada corrida para controlar los cambios de estado del plan. Seguir el [instructivo de reproducción](../PRUEBAS/02-RENDIMIENTO/README_RENDIMIENTO.md).
3. **Escenarios.** Correr `carga_10` como referencia, `carga_100` para medición nominal y `pico_login_100` para medir una ráfaga de autenticación. Para cada variante, ejecutar la serie `estres_N` en 25, 50, 75, 100, 150, 200, 300, 400 y 500 hilos, con 10 s de ramp-up y cinco iteraciones. JMeter opera en consola y ejecuta los grupos activos sucesivamente. El muestreador CIM intenta registrar recursos cada segundo.
4. **Validez.** Correr con el equipo conectado a corriente, tapa abierta y suspensión deshabilitada. Revisar el código de salida, comprobar que JTL, HTML y recursos estén completos y contrastar el intervalo con `validez.json`. Los eventos Kernel-Power 506/507 marcan cambios de espera moderna. El bajo consumo y las pausas alteran el ritmo de ejecución, los tiempos y los contadores. Tras el incidente del 05/12 se agregó el control de espera moderna. `validez.json` indica si la corrida empezó en espera moderna o registró eventos durante su intervalo. El [historial de descartes](../PRUEBAS/02-RENDIMIENTO/resultados_descartadas/README.md) registra 13 invalidadas y tres válidas de la etapa anterior. El Excel usa las corridas válidas de `resultados/`.
5. **Repeticiones.** Repetir con el mismo snapshot, propiedades, versiones y condiciones de energía. El sufijo `_repK` identifica cada repetición. Se repitieron 75 y 100 usuarios con PBKDF2 y 200 y 300 con Argon2id. En el Excel, las métricas nominales, la ráfaga y las series de recursos toman la última corrida válida del perfil por variante. Para cada escalón de estrés se conservan las ejecuciones individuales y se calcula la mediana por variante.

## Amenazas a la validez

| Amenaza | Efecto en la interpretación |
|---|---|
| SQLite | El bloqueo entre escrituras puede aumentar fallos o tiempos en el perfil nominal. Los resultados describen este motor y snapshot. |
| `runserver` | La cola de conexiones y la ejecución en un solo proceso limitan cuánto puede absorber una ráfaga. El costo de PBKDF2 también afecta al login bajo contención. |
| JMeter y Django en la misma PC | Compiten por recursos. La CPU total y la memoria disponible permiten contextualizar la CPU y memoria propias del servidor. |
| Think time y secuencia de grupos | Un *think time* de 0,5–1,5 s modula la tasa de llegadas. Los perfiles de cliente, taller y login se suceden, por lo que el resultado corresponde a esa mezcla temporal. |
| Datos y flujos sintéticos | Las distribuciones de información, los permisos y la cobertura de rutas pueden diferir del uso real. La matriz delimita qué operaciones están medidas. |
| Variabilidad cerca de la saturación | Un único resultado por nivel puede ubicar el cruce en un escalón distinto. Las repeticiones ayudan a estimar la estabilidad del cruce. |
| Concurrencia y muestreo | El número de hilos activos se observa al terminar muestras y mide usuarios virtuales, con períodos de espera entre solicitudes. La permanencia entre observaciones se estima con la ventana definida. |

## Resultados

La serie válida del 06/12/2026 contiene 24 corridas de carga y estrés, cuatro repeticiones de estrés y dos pruebas de humo. Cada prueba de humo completó 90 muestras sin errores. Las hojas **Corridas**, **Endpoints** y **Recursos** conservan la evidencia por ejecución. El [informe de rendimiento](PRUEBAS_RENDIMIENTO.md#evidencia-por-corrida) enlaza los 30 reportes de JMeter.

| Escenario | Muestras por variante | Error PBKDF2 → Argon2id | p95 global PBKDF2 → Argon2id | Throughput PBKDF2 → Argon2id (muestras/s) |
|---|---:|---:|---:|---:|
| `carga_10` | 1 344 | 0,00 % → 0,00 % | 281,00 → 55,75 ms | 5,36 → 5,40 |
| `carga_100` | 12 370 | 1,56 % → 1,51 % | 230,45 → 167,00 ms | 28,17 → 27,71 |
| `pico_login_100` | 100 | 97,00 % → 89,00 % | 2 060,55 → 430,95 ms | 45,79 → 197,63 |

En `carga_100` el grupo 01 registró **11 200 muestras sin fallos** y llegó a 100 hilos sostenidos según la ventana definida, con ambas variantes. El grupo 02 tuvo 193 fallos con PBKDF2 y 187 con Argon2id, todos por duración en cinco listados con HTTP 200. El grupo 03, con logins escalonados, completó 100 muestras sin fallos por variante.

En la ráfaga, el *backlog* de `runserver` (`request_queue_size=10`) explica los **88 rechazos de conexión de PBKDF2 y los 89 de Argon2id**. PBKDF2 sumó nueve respuestas HTTP 200 que superaron los 2 s. El p95 y el throughput de la tabla incluyen los rechazos rápidos. El ensayo produjo 3 y 11 logins exitosos, respectivamente. Cada ráfaga tuvo una sola lectura CIM dentro de la ventana, por lo que la comparación de recursos se basa en carga nominal.

## Mejora aplicada: Argon2id (antes/después)

El backend pasó de PBKDF2-SHA256 con 1 000 000 de iteraciones (Django 5.2.4) a Argon2id con **m = 19 MiB (19 456 KiB), t = 2 y p = 1**. Argon2id exige memoria por intento y encarece los ataques de adivinación masiva con GPU. La configuración usa uno de los mínimos recomendados por OWASP. Los hashes PBKDF2 existentes se actualizan automáticamente al próximo login exitoso con los settings vigentes. [Hasher de AutoLog](../BACKEND/autolog/hashers.py), [orden de hashers](../BACKEND/autolog/settings.py), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id).

El costo pasa a incluir **19 MiB de memoria de trabajo por verificación concurrente**, además de los demás consumos del proceso. La cola de escucha acota las conexiones pendientes de admisión durante una ráfaga. El límite de 10 se refiere al *backlog*, mientras que las solicitudes ya aceptadas pueden verificarse en hilos concurrentes. Al repetir el microbenchmark en este equipo con la mediana de siete verificaciones secuenciales aisladas por algoritmo se obtuvo **418,45 ms con PBKDF2 y 24,58 ms con Argon2id**. La prueba aislada mide la verificación de un hash ya generado. Los tiempos de JMeter incluyen HTTP, contención y emisión de tokens.

| Métrica de `carga_100` | PBKDF2 | Argon2id | Diferencia | Variación relativa |
|---|---:|---:|---:|---:|
| Error nominal | 1,56 % | 1,51 % | −0,05 pp | −3,11 % |
| p95 de login | 1 292,95 ms | 113,90 ms | −1 179,05 ms | −91,19 % |
| p95 sin login | 167,00 ms | 168,00 ms | +1,00 ms | +0,60 % |
| Solicitudes ≤ 2 s | 98,44 % | 98,49 % | +0,05 pp | +0,05 % |
| Throughput | 28,17 muestras/s | 27,71 muestras/s | −0,46 muestras/s | −1,62 % |
| CPU promedio del servidor | 13,97 % | 9,98 % | −3,98 pp | −28,53 % |
| CPU máxima del servidor | 72,50 % | 29,38 % | −43,12 pp | −59,48 % |
| Memoria privada máxima | 131,59 MiB | 148,88 MiB | +17,29 MiB | +13,14 % |
| Logins fallidos | 0 | 0 | 0 | — |

Las diferencias se calculan sobre los datos sin redondear. La variación relativa queda vacía cuando la base es cero. La hoja **Comparación Argon2** muestra estas métricas por escenario y las curvas de error y p95 de login.

| Usuarios de estrés | Mediana de error PBKDF2 | Mediana de error Argon2id |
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

El **último escalón con 0 % de error pasó de 50 a 150 usuarios**. El **primer escalón con mediana > 20 % pasó de 100 a 300**. Ninguna mediana cayó en la zona de alerta (> 15 % y ≤ 20 %). Dos ejecuciones individuales dieron 16,00 %, a 75 usuarios con PBKDF2 y a 200 con Argon2id. Las repeticiones mantienen el cruce de saturación en los mismos escalones.

## Análisis y conclusiones

- **RNF-RD-02, resultado global.** Cumple en carga nominal. Argon2id obtuvo **98,49 % ≤ 2 s** y el mismo valor con el criterio estricto (< 2 s), sobre la meta de 95 %. El p95 sin login fue 168,00 ms y el de login nominal, 113,90 ms. La ráfaga se interpreta junto con el 89 % de errores.
- **RNF-RD-02, diagnóstico por endpoint.** Cinco listados GET sin paginar superaron el diagnóstico de p95 ≤ 2 s con 10 hilos de taller. Queda pendiente incorporar paginación, optimizar las relaciones con `select_related` y `prefetch_related` y usar serializers livianos para los listados.

  | Listado (bajo `/api`) | p95 PBKDF2 | p95 Argon2id | Fallos con Argon2id |
  |---|---:|---:|---:|
  | `/talleres/{id}/clientes/` | 7 294,90 ms | 7 581,80 ms | 46/50 |
  | `/clientes/` | 7 158,30 ms | 7 556,40 ms | 42/50 |
  | `/tecnicos/{id}/ordenes_del_taller/` | 6 154,25 ms | 6 420,20 ms | 38/50 |
  | `/vehiculo/` | 5 791,35 ms | 6 179,90 ms | 42/50 |
  | `/talleres/{id}/vehiculos/` | 3 413,95 ms | 3 592,70 ms | 19/50 |

- **RNF-RD-03.** Cumple el criterio de concurrencia del grupo 01 (100 hilos durante al menos 10 s, con cero fallos) y el criterio temporal global. El 1,51 % de error nominal del taller incumple el criterio operativo de cero fallos del escenario completo. El cumplimiento de capacidad queda demostrado para el perfil de cliente ensayado y la evidencia del escenario mixto es parcial.
- **Recursos.** Argon2id cumple las dos metas propuestas en carga nominal, con CPU promedio de **9,98 % < 70 %** y memoria privada máxima de **148,88 MiB < 512 MiB**. El máximo muestral de CPU bajó de 72,50 % a 29,38 %. La CPU se normaliza por los ocho procesadores lógicos del equipo, por lo que una media baja es compatible con contención dentro de un solo proceso.
- **Saturación.** Argon2id cumple el criterio de saturar por encima de 100 usuarios. A 150, 200 y 300 usuarios el p95 mediano de consultas exitosas pasó por **194,95 ms**, **1 056,88 ms** y **1 559,15 ms**. A 200, los logins fallidos fueron HTTP 500 por bloqueo de SQLite al persistir el token y las consultas dependientes devolvieron 401. A 300 aparecieron 148 y 159 timeouts de lectura de unos 15 s, 350 fallos de aserción temporal en GET en cada ejecución y 3 137 y 3 725 respuestas 401. También hubo rechazos de conexión. A 500 los rechazos (635) volvieron a superar a los timeouts (328). La cola, la contención de CPU y SQLite condicionan esta curva. El ensayo mide el efecto combinado y no cuantifica la contribución aislada de cada uno. [Ejemplos de bloqueo a 200 usuarios](../PRUEBAS/02-RENDIMIENTO/resultados/20261206-1146_estres_200_argon2/servidor.stderr.log#L1521).

El throughput cuenta muestras fallidas. A 300 hilos, PBKDF2 procesó 185,41 muestras/s con 85,67 % de error y Argon2id 115,93 muestras/s con 62,89 % de error. Los rechazos y los 401 rápidos pueden elevar el throughput aparente.

## Referencias

- Modelo de calidad del producto. [ISO/IEC 25010:2011](https://www.iso.org/standard/35733.html).
- Requisitos de rendimiento. [ERS AutoLog 1.0.0, pág. 18](../ERS_AutoLog_1.0.0.pdf#page=18).
- Operaciones incluidas y defectos detectados. [Matriz de cobertura](../PRUEBAS/02-RENDIMIENTO/MATRIZ_COBERTURA.md).
- Preparación de los snapshots, parámetros y ejecución. [README de rendimiento](../PRUEBAS/02-RENDIMIENTO/README_RENDIMIENTO.md).
- Registro y cálculo de las métricas. [Mediciones_Eficiencia_Desempeno.xlsx](../PRUEBAS/02-RENDIMIENTO/Mediciones_Eficiencia_Desempeno.xlsx).
