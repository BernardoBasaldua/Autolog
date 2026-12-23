#Requires -Version 5.1
# Ejecuta la serie completa de corridas de carga y estrés de la entrega.
# Cada corrida restaura su base, levanta Django, corre JMeter y deja su carpeta en resultados\.
#
# Uso:
#   powershell -ExecutionPolicy Bypass -File .\ejecutar_serie.ps1 -Variante argon2
#   powershell -ExecutionPolicy Bypass -File .\ejecutar_serie.ps1 -Variante pbkdf2 -Nombres carga_100,estres_50
#
# -Variante elige el algoritmo de contraseñas que se mide (comparación antes/después):
#   argon2  configuración vigente (autolog.settings, Argon2id) con bases\*_argon2.sqlite3
#   pbkdf2  configuración anterior (autolog.settings_pbkdf2) con bases\*_pbkdf2.sqlite3
# El nombre de cada corrida lleva la variante como sufijo (por ejemplo carga_100_argon2).
#
# Mientras corre, le pide a Windows que no suspenda el equipo ni apague la pantalla
# (una suspensión a mitad de una corrida invalida los resultados). Cerrar la tapa igual suspende.
param(
    [ValidateSet('argon2', 'pbkdf2')][string]$Variante = 'argon2',
    # 'rampa' corre solo la rampa continua de estrés (0 a 500 usuarios en ~9 min), que no entra en 'todo'.
    [ValidateSet('todo', 'carga', 'estres', 'rampa')][string]$Solo = 'todo',
    [string[]]$Nombres = @()
)

$ErrorActionPreference = 'Continue'
$aqui = $PSScriptRoot
$runner = Join-Path $aqui 'ejecutar_escenario.ps1'
$baseCarga = Join-Path $aqui "bases\base_carga_100_$Variante.sqlite3"
$baseEstres = Join-Path $aqui "bases\base_estres_1000_$Variante.sqlite3"
$csvEstres = Join-Path $aqui 'usuarios_estres.csv'
$settings = @{ argon2 = 'autolog.settings'; pbkdf2 = 'autolog.settings_pbkdf2' }[$Variante]
foreach ($b in $baseCarga, $baseEstres) {
    if (-not (Test-Path -LiteralPath $b)) { throw "Falta la base $b (ver README_RENDIMIENTO.md, 'Preparar las bases')." }
}

$corridas = @()
if ($Solo -in 'todo', 'carga') {
    $corridas += @{ n = 'carga_10'; base = $baseCarga; props = 'usuarios=10,rampup=10,loops=10,usuarios_taller=2,loops_taller=5,usuarios_login=10,rampup_login=1,login_simultaneos=10,usuarios_estres=0' }
    $corridas += @{ n = 'carga_100'; base = $baseCarga; props = 'usuarios=100,rampup=30,loops=10,usuarios_taller=10,loops_taller=5,usuarios_login=100,rampup_login=60,login_simultaneos=1,usuarios_estres=0' }
    $corridas += @{ n = 'pico_login_100'; base = $baseCarga; props = 'usuarios=0,usuarios_taller=0,usuarios_login=100,rampup_login=1,login_simultaneos=100,usuarios_estres=0' }
}
if ($Solo -in 'todo', 'estres') {
    foreach ($u in 25, 50, 75, 100, 150, 200, 300, 400, 500) {
        $corridas += @{ n = "estres_$u"; base = $baseEstres; csv = $csvEstres; props = "usuarios=0,usuarios_taller=0,usuarios_login=0,usuarios_estres=$u,rampup_estres=10,loops_estres=5" }
    }
}
$Nombres = @($Nombres | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
# Rampa continua: un usuario nuevo por segundo hasta 500, un minuto de meseta y fin por tiempo.
# Muestra en una sola corrida a partir de cuántos usuarios el sistema se degrada (ver grafico_actividad.py).
# autoflush escribe cada muestra al .jtl en el momento, para que el gráfico en vivo no se atrase.
if ($Solo -eq 'rampa' -or 'rampa_500' -in $Nombres) {
    $corridas += @{ n = 'rampa_500'; base = $baseEstres; csv = $csvEstres; props = 'usuarios=0,usuarios_taller=0,usuarios_login=0,usuarios_estres=500,rampup_estres=500,loops_estres=-1,duracion_estres=560,jmeter.save.saveservice.autoflush=true' }
}
if ($Nombres.Count -gt 0) { $corridas = @($corridas | Where-Object { $_.n -in $Nombres }) }

Add-Type -Namespace AutoLog -Name Energia -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
# ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
$null = [AutoLog.Energia]::SetThreadExecutionState([uint32]'0x80000003')
try {
    foreach ($c in $corridas) {
        $nombre = "$($c.n)_$Variante"
        Write-Host "=== $nombre ($(Get-Date -Format HH:mm:ss)) ==="
        $argumentos = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $runner, '-Escenario', $nombre,
            '-BaseSnapshot', $c.base, '-SettingsModule', $settings, '-JmeterProps', $c.props)
        if ($c.csv) { $argumentos += @('-Csv', $c.csv) }
        & powershell.exe @argumentos | Out-Null
        Write-Host "    codigo de salida: $LASTEXITCODE"
        Start-Sleep -Seconds 15   # deja que el puerto y la CPU se liberen entre corridas
    }
} finally {
    $null = [AutoLog.Energia]::SetThreadExecutionState([uint32]'0x80000000')   # ES_CONTINUOUS: vuelve al comportamiento normal
}
