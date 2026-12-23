# Reproducir las pruebas de rendimiento de AutoLog

Abrí PowerShell en la raíz del repositorio. Para grabar el video, mostrá la base y el CSV del escenario, ejecutá el escenario elegido con el gráfico en vivo abierto (sección 4) y abrí su `validez.json`, `resumen.md`, `grafico_actividad.html` y `reporte_html/index.html`. El Excel permite revisar las corridas juntas.

## 1. Prepará el entorno

- Usá **Python 3.13**, Git y Windows PowerShell 5.1 o posterior. El ejecutor busca el intérprete en `BACKEND\venv\Scripts\python.exe`.
- Descomprimí **Apache JMeter 5.6.3** en `C:\apache-jmeter-5.6.3`. El ejecutor usa `bin\jmeter.bat` en modo consola. Para otra ubicación, indicá `-JmeterHome` al ejecutar un escenario suelto.
- Instalá **Eclipse Temurin 21 JRE** con `winget install EclipseAdoptium.Temurin.21.JRE`. Abrí una nueva consola después de instalarlo. Si ya tenés `JAVA_HOME`, apuntalo al directorio raíz del JRE 21, que contiene `bin\java.exe`. Si la variable está vacía, el ejecutor busca Java en `C:\Program Files\Eclipse Adoptium`.
- Enchufá el equipo, dejá la tapa abierta y configurá Windows para mantenerlo despierto durante toda la serie. Cerrá aplicaciones que puedan competir por recursos y liberá el puerto 8000. Detené cualquier Django que esté usando `BACKEND\db.sqlite3` y mantené inactivo el envío de notificaciones.

```powershell
py -3.13 -m venv .\BACKEND\venv
.\BACKEND\venv\Scripts\python.exe -m pip install -r .\BACKEND\requirements.txt
```

El generador del Excel requiere `openpyxl` en el intérprete que uses. Si falta en el entorno virtual, instalalo con `.\BACKEND\venv\Scripts\python.exe -m pip install openpyxl`.

## 2. Prepará las bases

Prepará cuatro snapshots SQLite recién migrados. Elegí el módulo con `DJANGO_SETTINGS_MODULE` **antes del seed**, para que los usuarios queden guardados con el hash correspondiente. El seed crea un taller, una agenda, un técnico, un cliente auxiliar con un vehículo autorizado y un vehículo con tres órdenes finalizadas por cada cliente de prueba.

| Variante | Settings de Django | Snapshot de carga (100 clientes) | Snapshot de estrés (1000 clientes) |
|---|---|---|---|
| `argon2` | `autolog.settings`, configuración vigente con Argon2id | `bases/base_carga_100_argon2.sqlite3` | `bases/base_estres_1000_argon2.sqlite3` |
| `pbkdf2` | `autolog.settings_pbkdf2`, solo para el ensayo del «antes» | `bases/base_carga_100_pbkdf2.sqlite3` | `bases/base_estres_1000_pbkdf2.sqlite3` |

Se usa `usuarios.csv` para carga y `usuarios_estres.csv` para estrés en ambas variantes. Con bases recién migradas el seed asigna los mismos usuarios e IDs para cada tamaño. El bloque se detiene si ya existe alguno de los snapshots. Si necesitás regenerarlos, mové primero las bases y los CSV a un respaldo.

```powershell
$perf = (Resolve-Path .\PRUEBAS\02-RENDIMIENTO).Path
$bases = Join-Path $perf 'bases'
New-Item -ItemType Directory -Force -Path $bases | Out-Null
$modulos = @{ argon2 = 'autolog.settings'; pbkdf2 = 'autolog.settings_pbkdf2' }
$datos = foreach ($variante in 'argon2', 'pbkdf2') {
    @{ Clientes = '100'; Base = "base_carga_100_$variante.sqlite3"; Csv = 'usuarios.csv'; Modulo = $modulos[$variante] }
    @{ Clientes = '1000'; Base = "base_estres_1000_$variante.sqlite3"; Csv = 'usuarios_estres.csv'; Modulo = $modulos[$variante] }
}
foreach ($d in $datos) {
    $ruta = Join-Path $bases $d.Base
    if (Test-Path -LiteralPath $ruta) { throw "Ya existe $ruta" }
}
$settingsPrevio = $env:DJANGO_SETTINGS_MODULE
$django = "import os, sys; from django.conf import settings; settings.DATABASES['default']['NAME'] = os.environ['AUTOLOG_PERF_DB']; from django.core.management import execute_from_command_line; execute_from_command_line(['manage.py', *sys.argv[1:]])"
Push-Location .\BACKEND
try {
    foreach ($d in $datos) {
        $env:DJANGO_SETTINGS_MODULE = $d.Modulo
        $env:AUTOLOG_PERF_DB = Join-Path $bases $d.Base
        $env:PERF_CLIENTES = $d.Clientes
        $env:PERF_CSV = Join-Path $perf $d.Csv
        .\venv\Scripts\python.exe -c $django migrate
        if ($LASTEXITCODE -ne 0) { throw 'Falló migrate' }
        .\venv\Scripts\python.exe -c $django shell -c "exec(open(r'../PRUEBAS/02-RENDIMIENTO/seed_rendimiento.py', encoding='utf-8').read())"
        if ($LASTEXITCODE -ne 0) { throw 'Falló el seed' }
    }
} finally {
    Pop-Location
    $env:DJANGO_SETTINGS_MODULE = $settingsPrevio
    Remove-Item Env:AUTOLOG_PERF_DB, Env:PERF_CLIENTES, Env:PERF_CSV -ErrorAction SilentlyContinue
}
```

El seed imprime los cinco IDs de JMeter. La serie usa el valor `1` para cada uno en una base recién migrada. Si el seed devuelve valores distintos, pasalos al ejecutor de escenario en `-JmeterProps`.

**El ejecutor reemplaza `BACKEND\db.sqlite3`.** Hacé una copia previa si ahí tenés datos de desarrollo. En cada corrida se copia el snapshot correspondiente antes de iniciar Django. El plan crea vehículos, órdenes y permisos, y una interrupción puede dejar operaciones a medio hacer. Restaurar la base mantiene comparables los datos iniciales y permite reutilizar las patentes generadas por el plan. El snapshot y la base de trabajo tienen que estar sin conexiones ni archivos auxiliares SQLite (`-wal`, `-shm`, `-journal`).

## 3. Elegí el escenario

El plan `Autolog_Rendimiento.jmx` ejecuta los grupos habilitados en secuencia. Un grupo se desactiva con su propiedad de usuarios en `0`. En la tabla, cada perfil indica **hilos / ramp-up en segundos / iteraciones por hilo**. Para el grupo 03 se indica también el tamaño de la barrera de arranque de login.

| Escenario | 01 Cliente | 02 Taller | 03 Login | 04 Estrés | Base y CSV | Objetivo |
|---|---|---|---|---|---|---|
| `carga_10` | 10 / 10 / 10 | 2 / 10 / 5 | 10 / 1 / 1, barrera 10 | Desactivado | Carga | Referencia de baja carga y verificación de los flujos. |
| `carga_100` | 100 / 30 / 10 | 10 / 30 / 5 | 100 / 60 / 1, barrera 1 | Desactivado | Carga | Medir tiempos, errores, recursos y concurrencia efectiva en la carga objetivo. |
| `pico_login_100` | Desactivado | Desactivado | 100 / 1 / 1, barrera 100 | Desactivado | Carga | Aislar el efecto de una ráfaga de autenticación. |
| `estres_N` con N = 25, 50, 75, 100, 150, 200, 300, 400 y 500 | Desactivado | Desactivado | Desactivado | N / 10 / 5 | Estrés | Localizar la saturación del perfil de consultas de cliente, que empieza con un login por hilo. |
| `rampa_500` | Desactivado | Desactivado | Desactivado | 500 / 500 / sin fin, 560 s en total | Estrés | Mostrar en una sola corrida a partir de cuántos usuarios se degrada el sistema: un usuario nuevo por segundo y un minuto de meseta. No entra en `-Solo todo`. |

### Propiedades `-J` del plan

El script recibe `clave=valor` en `-JmeterProps` y agrega el prefijo `-J`. Los siguientes valores son los predeterminados del plan. Los perfiles de la serie sobreescriben los indicados arriba.

| Propiedad | Valor por defecto | Grupo / uso |
|---|---|---|
| `host` | `127.0.0.1` | Todos, host HTTP. El ejecutor levanta Django en loopback. |
| `port` | `8000` | Todos, puerto HTTP. Con el ejecutor, cambialo mediante `-Puerto`. |
| `protocol` | `http` | Todos, protocolo HTTP. |
| `umbral_ms` | `2000` | Todos, umbral temporal en ms. |
| `csv` | `usuarios.csv` | Todos, CSV de datos. Para estrés usá `-Csv` con `usuarios_estres.csv`. |
| `usuarios` | `100` | 01, hilos de cliente. |
| `rampup` | `60` | 01 y 02, segundos de ramp-up compartidos. |
| `loops` | `5` | 01, iteraciones por hilo. |
| `usuarios_taller` | `10` | 02, hilos de taller. |
| `loops_taller` | `5` | 02, iteraciones por hilo. |
| `tecnico_user` | `tecnico_perf` | 02, usuario técnico del seed. |
| `tecnico_pass` | `Perf2025!` | 02, contraseña sintética del seed. |
| `usuarios_login` | `100` | 03, hilos, con una iteración fija. |
| `rampup_login` | `10` | 03, segundos de ramp-up. |
| `login_simultaneos` | `1` | 03, tamaño de la barrera de sincronización de login, con espera máxima de 60 s. |
| `usuarios_estres` | `0` | 04, hilos de estrés. |
| `rampup_estres` | `10` | 04, segundos de ramp-up. |
| `loops_estres` | `5` | 04, iteraciones por hilo. `-1` repite sin fin hasta `duracion_estres`. |
| `duracion_estres` | `86400` | 04, duración máxima del grupo en segundos (ramp-up + meseta). Obligatoria con `loops_estres=-1`. |
| `taller_id` | `1` | 01 y 02, taller del seed. |
| `agenda_id` | `1` | 02, agenda del taller. |
| `tecnico_id` | `1` | 02, PK de `AdministradorTecnico`. |
| `modelo_id` | `1` | 01 y 02, modelo de vehículo del seed. |
| `vehiculo_autorizado_id` | `1` | 02, vehículo del cliente auxiliar. |

## 4. Ejecutá y revisá la evidencia

Desde la raíz del repo, elegí `-Variante argon2` (valor por defecto) o `-Variante pbkdf2`. La serie elige el snapshot y el módulo correspondientes y agrega el sufijo a cada nombre. Para seleccionar un subconjunto, pasá nombres base con `-Nombres` o usá `-Solo carga`, `-Solo estres` o `-Solo rampa`. Si combinás ambos filtros, se ejecuta la intersección. Revisá los códigos de salida porque la serie continúa con el escenario siguiente.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\PRUEBAS\02-RENDIMIENTO\ejecutar_serie.ps1 -Variante argon2
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\PRUEBAS\02-RENDIMIENTO\ejecutar_serie.ps1 -Variante pbkdf2
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\PRUEBAS\02-RENDIMIENTO\ejecutar_serie.ps1 -Variante argon2 -Nombres 'carga_100,estres_50'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\PRUEBAS\02-RENDIMIENTO\ejecutar_serie.ps1 -Variante argon2 -Solo rampa
```

Para una repetición, llamá al ejecutor de escenario con el mismo snapshot, CSV, módulo y propiedades. Nombrá la corrida `<escenario>_<variante>_repK`, con K = 2, 3, etc. El nombre sin ese sufijo indica la primera ejecución. `-SettingsModule` tiene por defecto `autolog.settings` y el valor efectivo queda en `escenario.json` como `settings_django`.

```powershell
$perf = (Resolve-Path .\PRUEBAS\02-RENDIMIENTO).Path
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$perf\ejecutar_escenario.ps1" `
    -Escenario estres_75_pbkdf2_rep2 -BaseSnapshot "$perf\bases\base_estres_1000_pbkdf2.sqlite3" `
    -SettingsModule autolog.settings_pbkdf2 `
    -Csv "$perf\usuarios_estres.csv" `
    -JmeterProps 'usuarios=0,usuarios_taller=0,usuarios_login=0,usuarios_estres=75,rampup_estres=10,loops_estres=5'
```

La serie entregada repitió 75 y 100 usuarios con PBKDF2 y 200 y 300 con Argon2id. Para repetir Argon2id, cambiá en el ejemplo el nombre, el snapshot, el módulo y el nivel de `usuarios_estres` como corresponda.

El ejecutor restaura la base, inicia Django con `--noreload`, muestrea recursos con CIM y ejecuta JMeter en consola. Al terminar, cierra el servidor y el muestreador. Cada carpeta `resultados/aaaammdd-hhmm_<escenario>_<variante>[_repK]/` contiene la evidencia de esa ejecución.

| Archivo | Qué revisar |
|---|---|
| `escenario.json` | Nombre, fecha, propiedades, módulo de Django, snapshot, CSV, commit, equipo, SO y versiones. |
| `validez.json` | Estado del control de espera moderna, eventos detectados e intervalo de la corrida. |
| `recursos.csv` | Serie temporal UTC de CPU total, CPU y memoria privada de Django y JMeter, y memoria disponible. |
| `resultados.jtl` | CSV de muestras JMeter con tiempos, labels, aserciones y recuentos de hilos. |
| `reporte_html/index.html` | Panel JMeter con solicitudes, percentiles, errores y throughput. |
| `grafico_actividad.html` | Usuarios activos, respuestas correctas y errores por segundo, mediana y p95, y CPU en paneles alineados por tiempo, con el caudal máximo y el punto de quiebre marcados. |
| `resumen.md` y `resumen.json` | Estadísticas globales y por label, categorías de error, hilos y resúmenes de recursos. |
| `jmeter.log`, `jmeter.stdout.log`, `jmeter.stderr.log`, `servidor.stdout.log`, `servidor.stderr.log` | Diagnóstico del generador y del servidor. |

Podés regenerar el resumen indicando la carpeta de una corrida a `analizar_resultados.py`. Para consolidar en CSV, mantené en `resultados/` las corridas que quieras consolidar. `--consolidar` lee cada subcarpeta con JTL. El [historial de descartes](resultados_descartadas/README.md) registra las corridas invalidadas por espera moderna y las tres válidas anteriores a la serie por variantes.

```powershell
python .\PRUEBAS\02-RENDIMIENTO\analizar_resultados.py --consolidar .\PRUEBAS\02-RENDIMIENTO\resultados --salida .\PRUEBAS\02-RENDIMIENTO\consolidado.csv
python .\PRUEBAS\02-RENDIMIENTO\generar_mediciones.py --incluir-smoke
```

El segundo comando reproduce el alcance del Excel entregado, con las 30 corridas válidas de `resultados/`. Omití `--incluir-smoke` para generar el Excel de carga y estrés con 28 corridas. Cerrá el Excel antes de regenerarlo. La comparación y los gráficos de estrés usan la mediana por nivel y variante. La hoja **Estrés** conserva además cada ejecución. **Métricas ISO 25010** evalúa Argon2id e incluye los valores anteriores con PBKDF2.

### Gráfico de actividad en vivo

`grafico_actividad.py` dibuja la corrida al estilo de Locust. El ejecutor genera la versión estática en cada carpeta. Para verla mientras corre JMeter, abrí otra consola **antes** de lanzar el escenario:

```powershell
cd .\PRUEBAS\02-RENDIMIENTO
..\..\BACKEND\venv\Scripts\python.exe grafico_actividad.py --vivo
```

Se abre `http://127.0.0.1:8089`, que espera la próxima carpeta de `resultados/` (o toma la corrida en curso) y se actualiza cada 2 s. Cada punto resume los últimos 10 s. Marca el **caudal máximo** (si después se suman usuarios y el caudal no crece, el servidor está saturado) y el **quiebre**: el primer momento en que el p95 supera `umbral_ms` o los errores superan el 1 % durante 5 s seguidos. Los criterios se cambian con `--ventana`, `--sostenido`, `--error-max` y `--umbral`. Para regenerar el estático de una corrida: `grafico_actividad.py resultados\<carpeta>`.

- **Detener corrida** (solo en vivo): le envía a JMeter la orden `Shutdown` por su puerto UDP (4445). JMeter deja terminar las peticiones en curso y el ejecutor cierra todo normalmente: reporte, resumen y gráfico con los datos hasta ese momento. `validez.json` registra `detenida_manualmente`. Si tarda, **Cortar ya** envía `StopTestNow`. Es la forma segura de cortar: cerrar la consola o apretar Ctrl+C deja a Django ocupando el puerto 8000 y la corrida sin `validez.json`.
- **Reproducir** (con la corrida terminada, en vivo o en el HTML estático): repite la corrida a ×1, ×5, ×10, ×20 o ×60, con una barra para saltar a cualquier momento. Los recuadros muestran los valores exactos de cada instante y el encabezado indica «Reproducción ×N de la corrida grabada». Sirve para el video sin esperar los 10 minutos de la rampa; aclaralo en la narración.

La rampa escribe el JTL con `jmeter.save.saveservice.autoflush=true` para que el gráfico no se atrase. El gráfico en vivo corre en el mismo equipo y consume algo de CPU, igual que el navegador.

## 5. Controlá la validez

Windows registra la entrada y salida de espera moderna (*Modern Standby*) con los eventos Kernel-Power 506 y 507. El ejecutor marca inválida la corrida si el último evento anterior al inicio indica que ya estaba en espera moderna o si detecta eventos durante la corrida. El estado de bajo consumo puede limitar o pausar la ejecución y alterar tanto los tiempos y las ráfagas de JMeter como el muestreo de CPU y memoria. Repetí cualquier corrida invalidada con la misma base y las mismas propiedades.

El ejecutor le pide a Windows que mantenga el equipo y la pantalla activos. En **Configuración → Sistema → Energía y batería**, deshabilitá temporalmente los tiempos de suspensión y apagado de pantalla mientras está enchufado. Mantené la tapa abierta y evitá suspender manualmente. Un `valida: true` acredita el control de energía registrado. Verificá también que el ejecutor termine correctamente, que haya JTL y reporte completos y que `recursos.csv` cubra la ventana de carga.

## 6. Interpretá las aserciones y la asignación de datos

- **Código HTTP.** Cada sampler espera el código de su operación, por ejemplo 200 en consultas, 201 en altas y 204 en bajas.
- **Duración.** La aserción acepta `elapsed ≤ umbral_ms`. El resumen también informa el porcentaje estrictamente menor al umbral. Una solicitud que dura exactamente 2000 ms satisface la aserción con el umbral por defecto y queda fuera del porcentaje estricto.
- **Contenido.** Se validan datos de negocio según la operación. Por ejemplo, el JWT y el rol esperado en el login, el ID en una ficha y el cuerpo vacío en una baja 204. Los temporizadores de los flujos aplican *think time* de 0,5 a 1,5 s entre solicitudes donde corresponda.
- **Fila CSV.** Dentro de cada grupo, el hilo 1 usa la primera fila de datos, el hilo 2 la segunda y así sucesivamente, sin contar la cabecera y sin reciclar filas. La asignación es independiente entre grupos y se conserva para todas las iteraciones del hilo. El taller usa el CSV para elegir cliente y vehículo, y se autentica con el técnico del seed. Si la fila falta o es inválida, se registra `CSV_INVALIDO` y se detiene ese hilo.

## 7. Limitaciones y defectos conocidos

- **SQLite.** Las escrituras concurrentes pueden producir `database is locked`.
- **Django `runserver`.** Tiene `request_queue_size=10`, por lo que una ráfaga puede causar `Connection refused`. Atiende solicitudes con hilos en un solo proceso. El GIL limita a un hilo a la vez la ejecución de código Python intensivo en CPU.
- **Una sola PC.** JMeter y Django compiten por CPU y memoria con Windows y con el muestreador.
- **Autenticación.** Las variantes comparan PBKDF2-SHA256 con 1 000 000 de iteraciones y Argon2id con 19 MiB por verificación concurrente, dos pasadas y paralelismo 1. El primer login exitoso bajo la configuración vigente actualiza un hash PBKDF2 existente. Durante el ensayo, el snapshot de cada variante ya tiene el hash correspondiente.
- **Acciones de OT del técnico.** `crear_orden` intenta usar el campo `tecnico` retirado y `actualizar_orden` y `eliminar_orden` consultan `tecnico_id`, también retirado. El flujo vigente usa `/api/ordenes/`. [Matriz de cobertura, «Decisiones de clasificación»](MATRIZ_COBERTURA.md#decisiones-de-clasificación).
- **Alta de cliente desde el técnico.** La vista busca el teléfono fuera del objeto `usuario` que valida el serializer, por lo que entrega un teléfono vacío al modelo y falla el guardado. [Matriz de cobertura, «Decisiones de clasificación»](MATRIZ_COBERTURA.md#decisiones-de-clasificación).
