#Requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_-]*$')]
    [string]$Escenario,

    [Parameter(Mandatory)]
    [string]$BaseSnapshot,

    [string[]]$JmeterProps = @(),
    [string]$Csv,
    [string]$JmeterHome = 'C:\apache-jmeter-5.6.3',

    # Módulo de settings de Django para el servidor (autolog.settings_pbkdf2 mide el "antes" de Argon2id).
    [ValidatePattern('^[A-Za-z_][A-Za-z0-9_.]*$')]
    [string]$SettingsModule = 'autolog.settings',

    [ValidateRange(1, 65535)]
    [int]$Puerto = 8000
)

$ErrorActionPreference = 'Stop'

# Evita que Windows suspenda el equipo durante la corrida (la suspensión invalida la medición).
Add-Type -Namespace AutoLog -Name EnergiaEscenario -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$null = [AutoLog.EnergiaEscenario]::SetThreadExecutionState([uint32]'0x80000003')

function Get-ExistingFile([string]$Path) {
    $item = Get-Item -LiteralPath $Path
    if ($item.PSIsContainer) { throw "Se esperaba un archivo: $Path" }
    return $item.FullName
}

function Stop-ProcessTree([System.Diagnostics.Process]$Process) {
    if ($Process -and -not $Process.HasExited) {
        try {
            & taskkill.exe /PID $Process.Id /T /F 2>$null | Out-Null
            $null = $Process.WaitForExit(5000)
        } catch {
            if (-not $Process.HasExited) { Write-Warning "No se pudo detener el PID $($Process.Id): $_" }
        }
    }
}

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).ProviderPath
$backend = Join-Path $root 'BACKEND'
$python = Get-ExistingFile (Join-Path $backend 'venv\Scripts\python.exe')
$plan = Get-ExistingFile (Join-Path $PSScriptRoot 'Autolog_Rendimiento.jmx')
$analizador = Get-ExistingFile (Join-Path $PSScriptRoot 'analizar_resultados.py')
$snapshot = Get-ExistingFile $BaseSnapshot
$db = Join-Path $backend 'db.sqlite3'
$jmeterBat = Get-ExistingFile (Join-Path $JmeterHome 'bin\jmeter.bat')
$jmeterJar = Get-ExistingFile (Join-Path $JmeterHome 'bin\ApacheJMeter.jar')
$jmeterDir = (Resolve-Path -LiteralPath $JmeterHome).ProviderPath

if (-not $env:JAVA_HOME) {
    $javaInstalado = Get-ChildItem -LiteralPath 'C:\Program Files\Eclipse Adoptium' -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^(jre|jdk)' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'bin\java.exe')) } |
        Select-Object -First 1
    if (-not $javaInstalado) { throw 'No se encontro Java en Eclipse Adoptium. Defini JAVA_HOME.' }
    $env:JAVA_HOME = $javaInstalado.FullName
}
$java = Get-ExistingFile (Join-Path $env:JAVA_HOME 'bin\java.exe')
$env:Path = "$(Split-Path -Parent $java);$env:Path"

$puertoPrueba = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Puerto)
try {
    $puertoPrueba.ExclusiveAddressUse = $true
    $puertoPrueba.Start()
} catch [System.Net.Sockets.SocketException] {
    throw "El puerto $Puerto no esta libre en 127.0.0.1. Detene el proceso que lo ocupa o usa -Puerto."
} finally {
    $puertoPrueba.Stop()
}

$defaults = [ordered]@{
    usuarios = '100'; usuarios_taller = '10'; usuarios_login = '100'; usuarios_estres = '0'
    loops = '5'; loops_taller = '5'; loops_estres = '5'; rampup = '60'; rampup_login = '10'; rampup_estres = '10'; login_simultaneos = '1'
    duracion_estres = '86400'
    umbral_ms = '2000'; host = '127.0.0.1'; port = [string]$Puerto; protocol = 'http'
    taller_id = '1'; agenda_id = '1'
    tecnico_id = '1'; modelo_id = '1'; vehiculo_autorizado_id = '1'
}
$props = [System.Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
foreach ($key in $defaults.Keys) { $props[$key] = $defaults[$key] }
$overrides = [System.Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
# Con powershell -File, "a=1,b=2" llega como un solo string: se separa por comas.
$JmeterProps = @($JmeterProps | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
foreach ($pair in $JmeterProps) {
    if ($pair -cnotmatch '^([A-Za-z0-9_.-]+)=([^"\r\n]*)$') {
        throw 'Propiedad invalida. Usa clave=valor sin comillas dobles ni saltos de linea.'
    }
    $overrides[$Matches[1]] = $Matches[2]
}
if ($overrides.Contains('port') -and $overrides['port'] -ne [string]$Puerto) {
    throw 'La propiedad port debe coincidir con -Puerto.'
}
if (-not $Csv) { $Csv = $overrides['csv'] }
if (-not $Csv) { $Csv = Join-Path $PSScriptRoot 'usuarios.csv' }
$csvPath = Get-ExistingFile $Csv
$overrides['csv'] = $csvPath
$overrides['port'] = [string]$Puerto
foreach ($key in $overrides.Keys) { $props[$key] = $overrides[$key] }
if ($props['loops_estres'] -eq '-1' -and -not $overrides.Contains('duracion_estres')) {
    throw 'Con loops_estres=-1 (rampa sin fin) hay que indicar duracion_estres en segundos (rampa + meseta).'
}
[long]$umbral = 0
if (-not [long]::TryParse($props['umbral_ms'], [ref]$umbral) -or $umbral -lt 0) {
    throw 'umbral_ms debe ser un entero no negativo.'
}

if ($snapshot -eq $db) { throw 'El snapshot debe ser un archivo distinto de BACKEND\db.sqlite3.' }

$fecha = Get-Date
$out = Join-Path (Join-Path $PSScriptRoot 'resultados') ($fecha.ToString('yyyyMMdd-HHmm') + "_$Escenario")
if (Test-Path -LiteralPath $out) { throw "Ya existe la carpeta de esta corrida: $out" }
$null = New-Item -ItemType Directory -Path $out
$jtl = Join-Path $out 'resultados.jtl'
$html = Join-Path $out 'reporte_html'
$recursos = Join-Path $out 'recursos.csv'
$serverOut = Join-Path $out 'servidor.stdout.log'
$serverErr = Join-Path $out 'servidor.stderr.log'

$cpu = @(Get-CimInstance Win32_Processor)
$nucleos = ($cpu | Measure-Object NumberOfCores -Sum).Sum
$logicos = ($cpu | Measure-Object NumberOfLogicalProcessors -Sum).Sum
$ram = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
$so = Get-CimInstance Win32_OperatingSystem
$commit = & git -C $root rev-parse --short HEAD
if ($LASTEXITCODE -ne 0) { throw 'No se pudo obtener el commit Git.' }
$entornoPython = & $python -B -c 'import platform, django; print(platform.python_version()); print(django.get_version())'
if ($LASTEXITCODE -ne 0) { throw 'No se pudo obtener la version de Python y Django del entorno virtual.' }
# Java informa la version en stderr.
$javaInfo = New-Object System.Diagnostics.ProcessStartInfo
$javaInfo.FileName = $java
$javaInfo.Arguments = '-version'
$javaInfo.UseShellExecute = $false
$javaInfo.CreateNoWindow = $true
$javaInfo.RedirectStandardError = $true
$javaProceso = [System.Diagnostics.Process]::Start($javaInfo)
try {
    $versionJava = $javaProceso.StandardError.ReadToEnd().Trim()
    $javaProceso.WaitForExit()
    if ($javaProceso.ExitCode -ne 0) { throw 'No se pudo obtener la version de Java.' }
} finally {
    $javaProceso.Dispose()
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$jar = [System.IO.Compression.ZipFile]::OpenRead($jmeterJar)
try {
    $lector = [System.IO.StreamReader]::new($jar.GetEntry('META-INF/MANIFEST.MF').Open())
    try {
        $manifest = $lector.ReadToEnd()
    } finally {
        $lector.Dispose()
    }
    if ($manifest -notmatch '(?m)^Implementation-Version:\s*([^\r\n]+)') {
        throw 'No se encontro la version de JMeter en ApacheJMeter.jar.'
    }
    $versionJmeter = $Matches[1].Trim()
} finally {
    $jar.Dispose()
}

[ordered]@{
    escenario = $Escenario
    settings_django = $SettingsModule
    fecha = $fecha.ToString('o')
    props = $props
    csv = $csvPath
    snapshot = $snapshot
    commit = [string]$commit
    cpu = @{ nombre = ($cpu.Name | Select-Object -Unique) -join ' / '; nucleos = $nucleos; logicos = $logicos }
    ram_total_bytes = $ram
    versiones = @{ python = $entornoPython[0]; django = $entornoPython[1]; java = $versionJava; jmeter = $versionJmeter }
    so = @{ nombre = $so.Caption; version = $so.Version; arquitectura = $so.OSArchitecture }
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $out 'escenario.json') -Encoding UTF8

$server = $null
$serverListener = $null
$medidor = $null
$jmeter = $null
$jmeterExit = $null
$analisisExit = $null
$runError = $null
$dbLock = $null
$dbLockTomado = $false
$envAnteriorHome = $env:JMETER_HOME
$envAnteriorComando = $env:AUTOLOG_JMETER_COMMAND
$envAnteriorInicio = $env:JM_START
$envAnteriorBytecode = $env:PYTHONDONTWRITEBYTECODE
$envAnteriorSettings = $env:DJANGO_SETTINGS_MODULE
$envAnteriorUtf8 = $env:PYTHONUTF8
try {
    # El servicio "Adaptador de rendimiento de WMI" (wmiApSrv) arranca a demanda y la primera consulta
    # de contadores puede tardar más de 20 s. Se lo despierta acá, antes de levantar Django y medir.
    Write-Host 'Preparando los contadores de rendimiento de Windows (la primera vez puede tardar 1 o 2 minutos)...'
    $relojWmi = [System.Diagnostics.Stopwatch]::StartNew()
    $null = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'"
    $null = Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -Filter "IDProcess=$PID"
    $null = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory
    Write-Host ("Contadores de rendimiento listos en {0:N1} s." -f $relojWmi.Elapsed.TotalSeconds)

    $hash = [System.Security.Cryptography.SHA256]::Create()
    try {
        $rutaDbBytes = [System.Text.Encoding]::UTF8.GetBytes($db.ToUpperInvariant())
        $lockId = [BitConverter]::ToString($hash.ComputeHash($rutaDbBytes)).Replace('-', '')
    } finally {
        $hash.Dispose()
    }
    $dbLock = [System.Threading.Mutex]::new($false, "Local\AutoLogRendimiento_$lockId")
    try {
        $dbLockTomado = $dbLock.WaitOne(0)
    } catch [System.Threading.AbandonedMutexException] {
        $dbLockTomado = $true
    }
    if (-not $dbLockTomado) { throw "Hay otra corrida usando $db." }

    foreach ($base in @($snapshot, $db)) {
        foreach ($suffix in @('-wal', '-shm', '-journal')) {
            if (Test-Path -LiteralPath ($base + $suffix)) {
                throw "SQLite tiene un archivo auxiliar ($base$suffix). Cerra las conexiones a esa base antes de restaurar."
            }
        }
    }
    Copy-Item -LiteralPath $snapshot -Destination $db -Force
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:DJANGO_SETTINGS_MODULE = $SettingsModule   # lo hereda el proceso de Django
    # Con la salida redirigida a un archivo, Python usa la página de códigos de Windows (cp1252) y un
    # print() con caracteres fuera de ella (emojis) lanza UnicodeEncodeError y la vista responde 500.
    # El modo UTF-8 evita que la configuración regional del equipo altere el resultado de la prueba.
    $env:PYTHONUTF8 = '1'
    $server = Start-Process -FilePath $python -ArgumentList @('manage.py', 'runserver', "127.0.0.1:$Puerto", '--noreload') `
        -WorkingDirectory $backend -WindowStyle Hidden -RedirectStandardOutput $serverOut -RedirectStandardError $serverErr -PassThru

    $reloj = [System.Diagnostics.Stopwatch]::StartNew()
    do {
        if ($server.HasExited) { throw "Django termino antes de responder. Consulta $serverErr" }
        $respondio = $false
        try {
            $null = Invoke-WebRequest -Uri "http://127.0.0.1:$Puerto/api/talleres/" -UseBasicParsing -TimeoutSec 2
            $respondio = $true
        } catch [System.Net.WebException] {
            if ($_.Exception.Response -is [System.Net.HttpWebResponse]) {
                $respondio = $true
                $_.Exception.Response.Dispose()
            }
        }
        if ($respondio) { break }
        Start-Sleep -Milliseconds 300
    } while ($reloj.Elapsed.TotalSeconds -lt 60)
    if (-not $respondio) { throw "Django no respondio en 60 segundos. Consulta $serverErr" }

    # El lanzador python.exe de un venv de Windows puede tener un hijo. Medir el PID que escucha.
    $listenerPid = Get-NetTCPConnection -LocalAddress '127.0.0.1' -LocalPort $Puerto -State Listen |
        Select-Object -First 1 -ExpandProperty OwningProcess
    $ancestro = $listenerPid
    while ($ancestro -and $ancestro -ne $server.Id) {
        $proceso = Get-CimInstance Win32_Process -Filter "ProcessId=$ancestro"
        if (-not $proceso -or $proceso.ParentProcessId -eq $ancestro) {
            $ancestro = $null
            break
        }
        $ancestro = $proceso.ParentProcessId
    }
    if ($ancestro -ne $server.Id) { throw "El proceso que escucha en $Puerto no pertenece al Django iniciado." }
    $serverListener = Get-Process -Id $listenerPid

    $medidor = Start-Job -ArgumentList $recursos, $listenerPid, $jtl, ([int]$logicos) -ScriptBlock {
        param($Archivo, $ServidorPid, $Jtl, $Logicos)
        $ErrorActionPreference = 'Stop'
        $invariante = [System.Globalization.CultureInfo]::InvariantCulture
        $header = 'timestamp,cpu_total_pct,cpu_servidor_pct,mem_servidor_mb,cpu_jmeter_pct,mem_jmeter_mb,mem_disponible_mb'
        $javaPid = $null
        $salida = [System.IO.StreamWriter]::new($Archivo, $false, [System.Text.UTF8Encoding]::new($false))
        $salida.AutoFlush = $true
        try {
            $salida.WriteLine($header)
            while ($true) {
                $lapso = [System.Diagnostics.Stopwatch]::StartNew()
                $instante = [DateTimeOffset]::UtcNow.ToString('o', $invariante)
                if (-not $javaPid) {
                    $javaPid = Get-CimInstance Win32_Process -Filter "Name='java.exe' OR Name='javaw.exe'" |
                        Where-Object { $_.CommandLine -and $_.CommandLine.IndexOf($Jtl, [StringComparison]::OrdinalIgnoreCase) -ge 0 } |
                        Select-Object -First 1 -ExpandProperty ProcessId
                }
                $filtro = "IDProcess=$ServidorPid"
                if ($javaPid) { $filtro += " OR IDProcess=$javaPid" }
                $proc = @(Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -Filter $filtro)
                $srv = $proc | Where-Object { $_.IDProcess -eq $ServidorPid } | Select-Object -First 1
                $jm = $proc | Where-Object { $_.IDProcess -eq $javaPid } | Select-Object -First 1
                $total = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'"
                $mem = Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory
                $valores = @(
                    $instante
                    $total.PercentProcessorTime
                    $(if ($srv) { [double]$srv.PercentProcessorTime / $Logicos } else { $null })
                    $(if ($srv) { [double]$srv.WorkingSetPrivate / 1MB } else { $null })
                    $(if ($jm) { [double]$jm.PercentProcessorTime / $Logicos } else { $null })
                    $(if ($jm) { [double]$jm.WorkingSetPrivate / 1MB } else { $null })
                    $mem.AvailableMBytes
                )
                $campos = foreach ($valor in $valores) {
                    if ($valor -is [double]) { $valor.ToString('0.00', $invariante) } else { [string]$valor }
                }
                $salida.WriteLine(($campos -join ','))
                $espera = 1000 - [int]$lapso.ElapsedMilliseconds
                if ($espera -gt 0) { Start-Sleep -Milliseconds $espera }
            }
        } finally {
            $salida.Dispose()
        }
    }
    $reloj.Restart()
    do {
        if ($medidor.State -in @('Failed', 'Stopped', 'Completed')) {
            Receive-Job -Job $medidor
            throw 'El muestreador termino antes de la carga.'
        }
        $muestraInicial = (Test-Path -LiteralPath $recursos) -and @(Get-Content -LiteralPath $recursos -TotalCount 2).Count -eq 2
        if ($muestraInicial) { break }
        Start-Sleep -Milliseconds 200
    } while ($reloj.Elapsed.TotalSeconds -lt 60)
    if (-not $muestraInicial) { throw 'El muestreador CIM no produjo la primera lectura en 60 segundos.' }

    $argsJmeter = @('-n', '-t', $plan, '-l', $jtl, '-j', (Join-Path $out 'jmeter.log'), '-e', '-o', $html)
    foreach ($key in $overrides.Keys) { $argsJmeter += "-J$key=$($overrides[$key])" }
    $env:JMETER_HOME = $jmeterDir
    $env:JM_START = ''
    # Una sola expansion de cmd preserva los signos % de rutas y propiedades.
    # <nul evita que jmeter.bat quede esperando una tecla si Java sale con error.
    $argumentosCitados = foreach ($arg in (@($jmeterBat) + $argsJmeter)) {
        '"' + ($arg -replace '(\\+)$', '$1$1') + '"'
    }
    $env:AUTOLOG_JMETER_COMMAND = $argumentosCitados -join ' '
    Write-Host "Ejecutando $Escenario. Resultados en $out"
    $jmeter = Start-Process -FilePath $env:ComSpec -ArgumentList '/d /v:off /s /c "%AUTOLOG_JMETER_COMMAND% <nul"' `
        -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $out 'jmeter.stdout.log') `
        -RedirectStandardError (Join-Path $out 'jmeter.stderr.log')
    # Mantener el handle abierto para consultar ExitCode tras la salida en PowerShell 5.1.
    $null = $jmeter.Handle
    while (-not $jmeter.WaitForExit(500)) {}
    $jmeterExit = $jmeter.ExitCode
} catch {
    $runError = $_
} finally {
    if ($medidor) {
        if ($medidor.State -eq 'Failed') {
            $detalle = $medidor.ChildJobs[0].JobStateInfo.Reason
            Write-Warning "El muestreador fallo durante la corrida. recursos.csv puede estar incompleto. $detalle"
        }
        Stop-Job -Job $medidor -ErrorAction SilentlyContinue
        Remove-Job -Job $medidor -Force -ErrorAction SilentlyContinue
    }
    Stop-ProcessTree $jmeter
    Stop-ProcessTree $serverListener
    Stop-ProcessTree $server
    if ($dbLockTomado) { $dbLock.ReleaseMutex() }
    if ($dbLock) { $dbLock.Dispose() }
    $env:JMETER_HOME = $envAnteriorHome
    $env:JM_START = $envAnteriorInicio
    $env:AUTOLOG_JMETER_COMMAND = $envAnteriorComando
    $env:PYTHONDONTWRITEBYTECODE = $envAnteriorBytecode
    $env:DJANGO_SETTINGS_MODULE = $envAnteriorSettings
    $env:PYTHONUTF8 = $envAnteriorUtf8
    $null = [AutoLog.EnergiaEscenario]::SetThreadExecutionState([uint32]'0x80000000')
}

# Validez de la corrida: en suspensión moderna Windows limita la CPU y la medición deja de ser representativa.
# Se consulta el registro de sistema (Kernel-Power 506 = entra, 507 = sale de la espera moderna).
$fin = Get-Date
$eventosEnergia = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-Kernel-Power'; Id = 506, 507; StartTime = $fecha.AddDays(-7); EndTime = $fin } -ErrorAction SilentlyContinue)
$ultimoAntes = $eventosEnergia | Where-Object { $_.TimeCreated -le $fecha } | Sort-Object TimeCreated | Select-Object -Last 1
$durante = @($eventosEnergia | Where-Object { $_.TimeCreated -gt $fecha })
$suspendidaAlInicio = [bool]($ultimoAntes -and $ultimoAntes.Id -eq 506)
$validez = [ordered]@{
    valida = (-not $suspendidaAlInicio) -and ($durante.Count -eq 0)
    suspendida_al_inicio = $suspendidaAlInicio
    eventos_espera_durante = $durante.Count
    inicio = $fecha.ToString('o')
    fin = $fin.ToString('o')
    criterio = 'Invalida si el equipo estaba o entro en espera moderna (Kernel-Power 506/507) durante la corrida.'
}
# Errores internos de Django (HTTP 500): no invalidan la corrida, pero se listan para distinguir
# un defecto de la aplicación o del entorno de una falta de capacidad bajo carga.
$errores500 = 0
$excepciones = [ordered]@{}
if (Test-Path -LiteralPath $serverErr -PathType Leaf) {
    foreach ($linea in [System.IO.File]::ReadLines($serverErr, [System.Text.Encoding]::UTF8)) {
        if ($linea.StartsWith('Internal Server Error:')) { $errores500++ }
        elseif ($linea -cmatch '^([A-Za-z_][\w.]*(?:Error|Exception))(?::|$)') {
            $excepciones[$Matches[1]] = 1 + [int]$excepciones[$Matches[1]]
        }
    }
}
$validez['errores_500_servidor'] = $errores500
$validez['excepciones_servidor'] = $excepciones
# El botón Detener de grafico_actividad.py deja este archivo: la corrida es válida pero quedó incompleta.
$detencion = Join-Path $out 'detencion.json'
if (Test-Path -LiteralPath $detencion -PathType Leaf) {
    $validez['detenida_manualmente'] = Get-Content -LiteralPath $detencion -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-Warning "La corrida se detuvo a mano ($($validez['detenida_manualmente'].orden)). Los resultados cubren solo hasta ese momento."
}
$validez | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $out 'validez.json') -Encoding UTF8
if (-not $validez.valida) {
    Write-Warning "CORRIDA INVALIDA: el equipo estuvo en espera moderna (suspendido al inicio: $suspendidaAlInicio, eventos durante: $($durante.Count)). Repetila con el equipo despierto y la tapa abierta."
}
if ($errores500 -gt 0 -or $excepciones.Count -gt 0) {
    $detalleExcepciones = ($excepciones.Keys | ForEach-Object { "$_ x$($excepciones[$_])" }) -join ', '
    Write-Warning "Django registro $errores500 errores internos (500). Excepciones: $detalleExcepciones. Revisa $serverErr"
}

if (Test-Path -LiteralPath $jtl -PathType Leaf) {
    & $python -B -X utf8 $analizador $out --umbral $umbral
    $analisisExit = $LASTEXITCODE
    # Gráfico de actividad al estilo Locust (grafico_actividad.html). Si falla no invalida la corrida.
    $grafico = Join-Path $PSScriptRoot 'grafico_actividad.py'
    if (Test-Path -LiteralPath $grafico -PathType Leaf) {
        & $python -B -X utf8 $grafico $out --umbral $umbral --no-abrir
        if ($LASTEXITCODE -ne 0) { Write-Warning "No se pudo generar el grafico de actividad de $out." }
    }
}
if ($runError) { throw $runError }
if ($jmeterExit -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $html 'index.html'))) {
    throw "JMeter no termino con un reporte HTML (codigo $jmeterExit). Consulta los logs en $out."
}
if ($null -eq $analisisExit -or $analisisExit -ne 0) { throw "No se pudo generar el resumen de $out." }
