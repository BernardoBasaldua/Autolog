"""Genera el libro de medición de eficiencia de desempeño de AutoLog."""

import argparse
import csv
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import re
from statistics import median
import sys

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference, ScatterChart, Series
from openpyxl.chart.marker import Marker
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.dont_write_bytecode = True
from analizar_resultados import ERROR_LABELS, formar_resumen, percentil


CARPETA = Path(__file__).resolve().parent
UMBRAL_MS = 2000
VENTANA_SOSTENIDA_MS = 10_000
INTERVALO_MAXIMO_MS = 2000
NIVELES_ESTRES = (25, 50, 75, 100, 150, 200, 300, 400, 500)
CARPETA_FECHADA = re.compile(
    r"(?P<fecha>\d{8}-\d{4})_(?P<escenario>carga_(?:10|100)|pico_login_100|estres_[1-9]\d*|smoke)"
    r"(?:_(?P<variante>pbkdf2|argon2|sin[ _]variante))?(?:_rep(?P<repeticion>[1-9]\d*))?",
    re.IGNORECASE,
)
VARIANTES = {"pbkdf2": "PBKDF2", "argon2": "Argon2id", "sin variante": "sin variante"}
COMPARADAS = ("pbkdf2", "argon2")
DIMENSIONES = ("Variante", "Repetición")
PENDIENTE = "pendiente"

PROPIEDADES = (
    "usuarios", "rampup", "loops", "usuarios_taller", "loops_taller",
    "usuarios_login", "rampup_login", "login_simultaneos", "usuarios_estres",
    "rampup_estres", "loops_estres", "umbral_ms", "host", "port", "protocol",
)
RECURSOS = (
    "cpu_total_pct", "cpu_servidor_pct", "mem_servidor_mb",
    "cpu_jmeter_pct", "mem_jmeter_mb", "mem_disponible_mb",
)
METODOS_HTTP = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}
LIMITACIONES = (
    ("SQLite", "Las escrituras concurrentes pueden fallar con database is locked."),
    ("Django runserver", "request_queue_size=10. Una ráfaga puede causar Connection refused. "
     "El GIL limita el código Python intensivo en CPU en un solo proceso."),
    ("Servidor y generador", "JMeter y Django comparten CPU y RAM en la misma PC."),
    ("Autenticación", "PBKDF2-SHA256 con 1 000 000 de iteraciones o Argon2id con m=19 MiB, t=2, p=1."),
    ("Modelo de carga", "Think time de 0,5–1,5 s, grupos consecutivos y datos sintéticos."),
    ("Estrés", "La variabilidad cerca de la saturación requiere repeticiones."),
)


def leer_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}


def leer_csv(path):
    if path.is_file():
        with path.open(encoding="utf-8-sig", newline="") as archivo:
            yield from csv.DictReader(archivo)


def numero(texto):
    if texto is None or str(texto).strip() == "":
        return None
    return float(str(texto).replace(",", "."))


@dataclass
class Corrida:
    carpeta: Path
    nombre: str
    variante: str
    repeticion: int
    fecha_carpeta: datetime
    metadata: dict
    resumen: dict
    recursos: list
    jtl: list
    tiempos: dict = field(init=False)
    logins_fallidos: int = field(init=False, default=0)

    def __post_init__(self):
        self.tiempos = {"api": [], "sin_login": [], "login": [], "exitosas_sin_login": []}
        for fila in self.jtl:
            label = fila["label"]
            if not es_http(label):
                continue
            tiempo = int(fila["elapsed"])
            self.tiempos["api"].append(tiempo)
            if es_login(label):
                self.tiempos["login"].append(tiempo)
                self.logins_fallidos += not exitosa(fila)
            else:
                self.tiempos["sin_login"].append(tiempo)
                if exitosa(fila):
                    self.tiempos["exitosas_sin_login"].append(tiempo)

    @property
    def fuente(self):
        return self.carpeta.name

    @property
    def fecha(self):
        return self.metadata.get("fecha") or self.fecha_carpeta.isoformat()

    @property
    def orden_fecha(self):
        return datetime.fromisoformat(self.fecha).timestamp()

    @property
    def dimensiones(self):
        return VARIANTES[self.variante], self.repeticion

    @property
    def total(self):
        return self.resumen.get("global", {})

    # El muestreador lee una vez por segundo: en corridas de pocos segundos (p. ej. la ráfaga
    # de logins) una o dos lecturas no representan la carga y se informan vacías.
    MIN_LECTURAS_RECURSOS = 3

    def recurso(self, clave, estadistico):
        datos = self.resumen.get("recursos", {}).get(clave, {})
        if datos.get("lecturas", 0) < self.MIN_LECTURAS_RECURSOS:
            return None
        return datos.get(estadistico)

    def memoria_disponible_minima(self):
        inicio = self.total.get("inicio_epoch_ms")
        fin = self.total.get("fin_epoch_ms")
        if inicio is None or fin is None:
            return None
        return min((r[-1] for r in self.recursos if r[-1] is not None
                    and inicio <= r[0].timestamp() * 1000 <= fin), default=None)


def parsear_carpeta(nombre):
    coincidencia = CARPETA_FECHADA.fullmatch(nombre)
    if not coincidencia:
        return None
    try:
        fecha = datetime.strptime(coincidencia["fecha"], "%Y%m%d-%H%M")
    except ValueError:
        return None
    variante = (coincidencia["variante"] or "sin variante").lower().replace("_", " ")
    return coincidencia["escenario"].lower(), variante, int(coincidencia["repeticion"] or 1), fecha


def cargar_corridas(carpeta, incluir_smoke):
    if not carpeta.is_dir():
        return []
    corridas = []
    for sub in sorted(carpeta.iterdir()):
        if not sub.is_dir() or leer_json(sub / "validez.json").get("valida") is not True:
            continue
        datos_nombre = parsear_carpeta(sub.name)
        if not datos_nombre or (datos_nombre[0] == "smoke" and not incluir_smoke):
            continue
        metadata = leer_json(sub / "escenario.json")
        resumen = leer_json(sub / "resumen.json")
        jtl = sub / "resultados.jtl"
        if not resumen and jtl.is_file():
            resumen = formar_resumen(sub)
        recursos = [
            (datetime.fromisoformat(fila["timestamp"]), *(numero(fila.get(k)) for k in RECURSOS))
            for fila in leer_csv(sub / "recursos.csv")
        ]
        corridas.append(Corrida(sub, *datos_nombre, metadata, resumen, recursos, list(leer_csv(jtl))))
    return sorted(corridas, key=lambda c: (c.orden_fecha, c.fuente))


def exitosa(fila):
    return fila["success"].strip().lower() == "true"


def es_login(label):
    return "token" in label.lower()


def es_http(label):
    return label.partition(" ")[0] in METODOS_HTTP


def p95(tiempos):
    return percentil(sorted(tiempos), 0.95) if tiempos else None


def porcentaje(numerador, denominador):
    return 100 * numerador / denominador if denominador else None


def sostenidos_sin_errores(corrida):
    cliente = [r for r in corrida.jtl if r["threadName"].startswith("01 - ")]
    if not cliente:
        return None
    if not all(map(exitosa, cliente)):
        return 0
    por_instante = {}
    for muestra in cliente:
        fin = int(muestra["timeStamp"]) + int(muestra["elapsed"])
        hilos = int(muestra["grpThreads"])
        por_instante[fin] = min(por_instante.get(fin, hilos), hilos)
    observaciones = sorted(por_instante.items())
    for nivel in sorted({hilos for _, hilos in observaciones}, reverse=True):
        inicio = anterior = None
        for fin, hilos in observaciones:
            if hilos < nivel:
                inicio = anterior = None
                continue
            if anterior is None or fin - anterior > INTERVALO_MAXIMO_MS:
                inicio = fin
            if fin - inicio >= VENTANA_SOSTENIDA_MS:
                return nivel
            anterior = fin
    return 0


def hoja(libro, nombre, columnas):
    hoja_nueva = libro.create_sheet(nombre)
    hoja_nueva.append(columnas)
    hoja_nueva.freeze_panes = "B2"
    for celda in hoja_nueva[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="204760")
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    hoja_nueva.row_dimensions[1].height = 32
    return hoja_nueva


def formatear(hoja_actual, anchos, formatos=None, filtro=True):
    for indice, ancho in enumerate(anchos, 1):
        hoja_actual.column_dimensions[get_column_letter(indice)].width = ancho
    if filtro:
        hoja_actual.auto_filter.ref = hoja_actual.dimensions
    for columna, formato in (formatos or {}).items():
        for fila in hoja_actual.iter_rows(min_row=2, min_col=columna, max_col=columna):
            fila[0].number_format = formato


def agregar_corridas(libro, corridas):
    tabla = hoja(libro, "Corridas", [
        "Corrida", "Escenario", "Fecha ISO 8601", *PROPIEDADES, "Hilos pico", "Muestras", "% error",
        *ERROR_LABELS.values(), "Promedio (ms)", "p90 (ms)", "p95 (ms)", "p99 (ms)", "Máximo (ms)",
        "% < umbral", "Throughput (muestras/s)", "CPU servidor prom. (%)", "CPU servidor máx. (%)",
        "Memoria servidor máx. (MiB)", "CPU total prom. (%)", "Memoria disponible mín. (MiB)", "Válida",
        *DIMENSIONES,
    ])
    claves = ("promedio_ms", "p90_ms", "p95_ms", "p99_ms", "maximo_ms", "bajo_umbral_pct", "throughput_muestras_s")
    for c in corridas:
        props = c.metadata.get("props", {})
        total = c.total
        tabla.append([
            c.fuente, c.nombre, c.fecha,
            *(props.get(k) if k in {"host", "protocol"} else numero(props.get(k)) for k in PROPIEDADES),
            total.get("pico_all_threads"), total.get("muestras"), total.get("error_pct"),
            *(total.get("errores_por_categoria", {}).get(k) for k in ERROR_LABELS),
            *(total.get(k) for k in claves), c.recurso("cpu_servidor_pct", "promedio"),
            c.recurso("cpu_servidor_pct", "maximo"), c.recurso("mem_servidor_mb", "maximo"),
            c.recurso("cpu_total_pct", "promedio"), c.memoria_disponible_minima(), True, *c.dimensiones,
        ])
    error_col = 6 + len(PROPIEDADES)
    formatos = {error_col: "0.00", **{i: "0.00" for i in range(error_col + 6, tabla.max_column - 2)}}
    formatear(tabla, [36, 21, 38] + [17] * (tabla.max_column - 3), formatos)


def agregar_endpoints(libro, corridas):
    tabla = hoja(libro, "Endpoints", [
        "Corrida", "Escenario", "Label", "Muestras", "% error", "Promedio (ms)", "p95 (ms)",
        "Máximo (ms)", "% < umbral", "Umbral (ms)", *DIMENSIONES,
    ])
    claves = ("muestras", "error_pct", "promedio_ms", "p95_ms", "maximo_ms", "bajo_umbral_pct")
    for c in corridas:
        for label, metricas in c.resumen.get("por_label", {}).items():
            tabla.append([c.fuente, c.nombre, label, *(metricas.get(k) for k in claves),
                          c.resumen.get("umbral_ms"), *c.dimensiones])
    formatear(tabla, [42, 21, 76, 12, 12, 15, 15, 15, 15, 15, 17, 14],
              {i: "0.00" for i in range(5, 10)})



def mediana(valores):
    presentes = [valor for valor in valores if valor is not None]
    return median(presentes) if presentes else None


def agregar_curva(tabla, datos, columna, titulo, eje_y, inicio, posicion):
    for fila, valores in enumerate([("Usuarios", *[VARIANTES[v] for v in COMPARADAS]), *datos], inicio):
        for indice, valor in enumerate(valores, columna):
            tabla.cell(fila, indice, valor)
    grafico = ScatterChart()
    grafico.scatterStyle = "lineMarker"
    grafico.title = titulo
    grafico.x_axis.title = "Usuarios configurados"
    grafico.y_axis.title = eje_y
    for indice, variante in enumerate(COMPARADAS, columna + 1):
        serie = Series(
            Reference(tabla, min_col=indice, min_row=inicio + 1, max_row=inicio + len(datos)),
            Reference(tabla, min_col=columna, min_row=inicio + 1, max_row=inicio + len(datos)),
            title=VARIANTES[variante],
        )
        serie.marker = Marker(symbol="circle", size=5)
        grafico.series.append(serie)
    tabla.add_chart(grafico, posicion)


def resultados_estres(corridas):
    grupos = {}
    for corrida in corridas:
        if corrida.nombre.startswith("estres_"):
            nivel = int(corrida.nombre.removeprefix("estres_"))
            grupos.setdefault((nivel, corrida.variante), []).append(corrida)
    return grupos


def datos_estres(corrida):
    return (
        corrida.total.get("error_pct"), porcentaje(corrida.logins_fallidos, len(corrida.tiempos["login"])),
        p95(corrida.tiempos["exitosas_sin_login"]), corrida.total.get("throughput_muestras_s"),
        corrida.recurso("cpu_servidor_pct", "maximo"),
    )


def agregar_estres(libro, grupos):
    tabla = hoja(libro, "Estrés", [
        "Corrida", "Usuarios", *DIMENSIONES, "% error", "% logins fallidos",
        "p95 exitosas sin login (ms)", "Throughput (muestras/s)", "CPU servidor máx. (%)",
    ])
    medianas = {}
    for (nivel, variante), corridas in sorted(grupos.items()):
        valores = [datos_estres(c) for c in corridas]
        for corrida, datos in zip(corridas, valores):
            tabla.append([corrida.fuente, nivel, *corrida.dimensiones, *datos])
        med = tuple(map(mediana, zip(*valores)))
        medianas[nivel, variante] = med
        tabla.append(["Mediana", nivel, VARIANTES[variante], repeticiones(corridas), *med])
    formatear(tabla, [42, 12, 16, 20, 13, 19, 24, 20, 21], {i: "0.00" for i in range(5, 10)})
    if not medianas:
        return
    for indice, titulo, unidad, posicion in (
        (0, "Error mediano", "%", "K2"),
        (3, "Throughput mediano", "Muestras/s", "K19"),
        (1, "Logins fallidos · mediana", "%", "K36"),
    ):
        datos = [(nivel, *(medianas.get((nivel, v), (None,) * 5)[indice] for v in COMPARADAS))
                 for nivel in sorted({nivel for nivel, _ in medianas})]
        agregar_curva(tabla, datos, 21, titulo, unidad, int(posicion[1:]), posicion)


def capacidad(grupos, variante):
    errores = {
        nivel: mediana(c.total.get("error_pct") for c in corridas if c.total.get("muestras"))
        for (nivel, v), corridas in grupos.items() if v == variante
    }
    niveles = sorted(set(NIVELES_ESTRES) | errores.keys())
    ultimo_cero = max((nivel for nivel, error in errores.items() if error == 0), default=None)
    alerta = [nivel for nivel in niveles if errores.get(nivel) is not None and 15 < errores[nivel] <= 20]
    saturacion = None
    fuentes = []
    for nivel in niveles:
        if errores.get(nivel) is None:
            break
        fuentes.extend(grupos[nivel, variante])
        if errores[nivel] > 20:
            saturacion = nivel
            break
    else:
        saturacion = f"> {max(niveles)}"
    return ultimo_cero, saturacion, alerta, fuentes


def repeticiones(corridas):
    return ", ".join(str(c.repeticion) for c in sorted(corridas, key=lambda c: c.repeticion)) or None


def asociar_carga(corridas):
    ultimas = {}
    for corrida in corridas:
        if not corrida.nombre.startswith("estres_"):
            ultimas[corrida.nombre, corrida.variante] = corrida
    return ultimas


def solicitudes_bajo_umbral(corrida, inclusivo=True):
    tiempos = corrida.tiempos["api"]
    limite = UMBRAL_MS if inclusivo else UMBRAL_MS - 1
    return porcentaje(sum(t <= limite for t in tiempos), len(tiempos))


def datos_comparacion(corrida):
    return (
        corrida.total.get("error_pct"),
        p95(corrida.tiempos["login"]),
        p95(corrida.tiempos["sin_login"]),
        solicitudes_bajo_umbral(corrida),
        corrida.total.get("throughput_muestras_s"),
        corrida.recurso("cpu_servidor_pct", "promedio"),
        corrida.recurso("cpu_servidor_pct", "maximo"),
        corrida.recurso("mem_servidor_mb", "maximo"),
        corrida.logins_fallidos if corrida.tiempos["login"] else None,
    )


def diferencia(antes, despues):
    if isinstance(antes, (int, float)) and isinstance(despues, (int, float)):
        return despues - antes
    return None


def agregar_comparacion(libro, ultimas, grupos):
    tabla = hoja(libro, "Comparación Argon2", [
        "Escenario", "Métrica", *DIMENSIONES, "PBKDF2", "Argon2id",
        "Diferencia (Argon2id − PBKDF2)", "Variación relativa (%)",
    ])
    metricas = (
        "% error", "p95 login (ms)", "p95 sin login (ms)", "% ≤ 2 s", "Throughput (muestras/s)",
        "CPU servidor prom. (%)", "CPU servidor máx. (%)", "Memoria servidor máx. (MiB)", "Logins fallidos (n)",
    )
    perfiles = [n for n in ("carga_10", "carga_100", "pico_login_100", "smoke") if any((n, v) in ultimas for v in COMPARADAS)]
    niveles = sorted({nivel for nivel, variante in grupos if variante in COMPARADAS})
    niveles_por_nombre = {f"estres_{nivel}": nivel for nivel in niveles}
    resumen = {}
    variantes = "PBKDF2 / Argon2id"
    for nombre in [*perfiles, *niveles_por_nombre]:
        nivel = niveles_por_nombre.get(nombre)
        corridas = [
            grupos.get((nivel, v), []) if nivel is not None
            else [ultimas[nombre, v]] if (nombre, v) in ultimas else []
            for v in COMPARADAS
        ]
        columnas = []
        for ejecuciones in corridas:
            mediciones = [datos_comparacion(c) for c in ejecuciones]
            columnas.append(tuple(map(mediana, zip(*mediciones))) if mediciones else (None,) * len(metricas))
        resumen[nombre] = columnas
        reps = " / ".join(repeticiones(c) or "—" for c in corridas)
        for metrica, antes, despues in zip(metricas, *columnas):
            cambio = diferencia(antes, despues)
            tabla.append([nombre, metrica, variantes, reps, antes, despues, cambio,
                          100 * cambio / antes if cambio is not None and antes else None])
    mediciones_capacidad = [capacidad(grupos, v) for v in COMPARADAS]
    for indice, metrica in enumerate(("Último nivel con mediana de 0 %", "Primer nivel con mediana > 20 %",
                                     "Zona de alerta (mediana > 15 % y ≤ 20 %)")):
        antes, despues = [c[indice] for c in mediciones_capacidad]
        cambio = diferencia(antes, despues)
        if indice == 2:
            antes, despues = [", ".join(map(str, v)) or ("Ningún escalón" if grupos else None)
                              for v in (antes, despues)]
        tabla.append(["Capacidad", metrica, variantes, "Por nivel", antes, despues, cambio,
                      100 * cambio / antes if cambio is not None and antes else None])
    formatear(tabla, [22, 46, 23, 20, 16, 16, 24, 24], {i: "0.00" for i in range(5, 9)})
    tabla["J1"] = "Estrés: mediana por nivel y variante. Diferencias entre tasas en puntos porcentuales."
    tabla["J2"] = "Variación relativa vacía si la base es cero o falta un valor. Repeticiones en orden PBKDF2 / Argon2id."
    if niveles:
        datos = [(nivel, *(v[0] for v in resumen[f"estres_{nivel}"])) for nivel in niveles]
        agregar_curva(tabla, datos, 21, "Error mediano por usuarios de estrés", "% error", 2, "J4")
    if resumen:
        encabezado = 19
        for fila, valores in enumerate([("Escenario", *[VARIANTES[v] for v in COMPARADAS]),
                                        *((n, *(v[1] for v in datos)) for n, datos in resumen.items())], encabezado):
            for columna, valor in enumerate(valores, 21):
                tabla.cell(fila, columna, valor)
        grafico = BarChart()
        grafico.title = "p95 de login por escenario"
        grafico.y_axis.title = "ms"
        grafico.width = 21
        fin = encabezado + len(resumen)
        grafico.add_data(Reference(tabla, min_col=22, max_col=23, min_row=encabezado, max_row=fin),
                         titles_from_data=True)
        grafico.set_categories(Reference(tabla, min_col=21, min_row=encabezado + 1, max_row=fin))
        tabla.add_chart(grafico, "J21")



def agregar_metricas(libro, ultimas, grupos):
    tabla = hoja(libro, "Métricas ISO 25010", [
        "Subcaracterística", "Métrica", "Fórmula", "Criterio de aceptación",
        "Valor medido (Argon2id)", "Antes (PBKDF2)", "Mejora (Argon2id − PBKDF2)",
        "Cumple (Argon2id)", *DIMENSIONES, "Corridas fuente (PBKDF2 / Argon2id)",
    ])
    temporal = "Comportamiento temporal"
    capacidad_iso = "Capacidad"
    recursos = "Utilización de recursos"
    carga = [ultimas.get(("carga_100", v)) for v in COMPARADAS]
    pico = [ultimas.get(("pico_login_100", v)) for v in COMPARADAS]

    def fila(grupo, metrica, formula, criterio, valores, fuentes, evaluar=None):
        antes, valor = valores
        estado = PENDIENTE if valor is None else "No aplica" if evaluar is None else "Sí" if evaluar(valor) else "No"
        tabla.append([
            grupo, metrica, formula, criterio, PENDIENTE if valor is None else valor,
            PENDIENTE if antes is None else antes, diferencia(antes, valor), estado, "PBKDF2 / Argon2id",
            " / ".join(repeticiones(c) or "—" for c in fuentes),
            " / ".join(", ".join(c.fuente for c in lecturas) or "—" for lecturas in fuentes),
        ])

    def medir(grupo, metrica, formula, criterio, calculo, evaluar=None, corridas=carga):
        fila(grupo, metrica, formula, criterio, [calculo(c) if c else None for c in corridas],
             [[c] if c else [] for c in corridas], evaluar)

    p95_form = "Percentil 95 de elapsed, método LEGACY de Commons Math"
    criterio_temporal = "≤ 2000 ms (diagnóstico operativo)"
    for metrica, categoria in (("p95 global sin login (ms)", "sin_login"), ("p95 de login nominal (ms)", "login")):
        medir(temporal, metrica, p95_form, criterio_temporal, lambda c: p95(c.tiempos[categoria]),
              lambda v: v <= UMBRAL_MS)
    medir(temporal, "p95 de login en ráfaga (ms)", p95_form, "Diagnóstico sin umbral de aceptación",
          lambda c: p95(c.tiempos["login"]), corridas=pico)
    labels = sorted({label for c in carga if c for label in c.resumen.get("por_label", {}) if es_http(label)})
    for label in labels:
        medir(temporal, f"p95 por endpoint (ms) · {label}", p95_form, criterio_temporal,
              lambda c: c.resumen.get("por_label", {}).get(label, {}).get("p95_ms"), lambda v: v <= UMBRAL_MS)
    medir(temporal, "% de solicitudes < 2 s", "100 × solicitudes con elapsed < 2000 / solicitudes HTTP",
          "≥ 95 % (criterio operativo estricto)", lambda c: solicitudes_bajo_umbral(c, inclusivo=False),
          lambda v: v >= 95)
    medir(temporal, "% de solicitudes ≤ 2 s", "100 × solicitudes con elapsed ≤ 2000 / solicitudes HTTP",
          "≥ 95 % (RNF-RD-02 según ERS)", solicitudes_bajo_umbral, lambda v: v >= 95)
    medir(capacidad_iso, "% error nominal", "100 × muestras con success=false / muestras", "0 % (criterio operativo)",
          lambda c: c.total.get("error_pct") if c.total.get("muestras") else None, lambda v: v == 0)
    medir(temporal, "Throughput nominal (muestras/s)", "Muestras / segundos entre primer inicio y último fin",
          "Diagnóstico sin umbral de aceptación", lambda c: c.total.get("throughput_muestras_s"))
    medir(capacidad_iso, "Usuarios concurrentes sostenidos sin errores",
          "Máximo mínimo de grpThreads en una ventana observada ≥ 10 s del grupo 01 sin fallos",
          "≥ 100 (criterio operativo para RNF-RD-03)", sostenidos_sin_errores, lambda v: v >= 100)
    lecturas = [capacidad(grupos, v) for v in COMPARADAS]
    fila(capacidad_iso, "Punto de saturación (usuarios)", "Primer nivel con mediana de % error > 20 %",
         "> 100 usuarios (criterio operativo)", [c[1] for c in lecturas], [c[3] for c in lecturas],
         lambda v: (v if isinstance(v, int) else int(v[2:])) > 100)
    medir(recursos, "CPU servidor promedio (%)", "Media de lecturas CIM de CPU del proceso / CPU lógicas",
          "< 70 % (propuesto)", lambda c: c.recurso("cpu_servidor_pct", "promedio"), lambda v: v < 70)
    medir(recursos, "Memoria privada máxima del servidor (MiB)", "Máximo de WorkingSetPrivate del proceso / 2^20",
          "< 512 MiB (propuesto)", lambda c: c.recurso("mem_servidor_mb", "maximo"), lambda v: v < 512)
    formatear(tabla, [26, 51, 58, 39, 20, 19, 22, 17, 23, 21, 72],
              {i: "0.00" for i in range(5, 8)})
    for fila_datos in tabla.iter_rows(min_row=2):
        for celda in fila_datos:
            celda.alignment = Alignment(vertical="center", wrap_text=True)
        origen = str(fila_datos[-1].value)
        tabla.row_dimensions[fila_datos[0].row].height = max(32, 15 * (len(origen) // 65 + 1))


def agregar_recursos(libro, cargas):
    tabla = hoja(libro, "Recursos", [
        "Corrida", *DIMENSIONES, "Timestamp ISO 8601", "Tiempo desde primera lectura (s)",
        "CPU total (%)", "CPU servidor (%)", "Memoria servidor (MiB)", "CPU JMeter (%)",
        "Memoria JMeter (MiB)", "Memoria disponible (MiB)",
    ])
    rangos = []
    for carga in cargas:
        if not carga or not carga.recursos:
            continue
        lecturas = sorted(carga.recursos, key=lambda r: r[0])
        inicio = lecturas[0][0]
        primera = tabla.max_row + 1
        for instante, *valores in lecturas:
            tabla.append([carga.fuente, *carga.dimensiones, instante.isoformat(timespec="milliseconds"),
                          (instante - inicio).total_seconds(), *valores])
        rangos.append((VARIANTES[carga.variante], primera, tabla.max_row))
    for columna, titulo, unidad, posicion in (
        (7, "CPU del servidor", "%", "M2"),
        (8, "Memoria privada del servidor", "MiB", "M19"),
    ):
        grafico = ScatterChart()
        grafico.scatterStyle = "line"
        grafico.title = titulo
        grafico.x_axis.title = "Segundos desde la primera lectura"
        grafico.y_axis.title = unidad
        for variante, inicio, fin in rangos:
            tiempos = Reference(tabla, min_col=5, min_row=inicio, max_row=fin)
            valores = Reference(tabla, min_col=columna, min_row=inicio, max_row=fin)
            grafico.series.append(Series(valores, tiempos, title=variante))
        if grafico.series:
            tabla.add_chart(grafico, posicion)
    formatear(tabla, [42, 16, 14, 35, 22, 17, 17, 19, 17, 19, 19],
              {i: "0.00" for i in range(5, 12)})


def agregar_entorno(libro, corridas):
    tabla = hoja(libro, "Entorno", ["Corrida", "Dato", "Valor", *DIMENSIONES])
    grupos = {"cpu": "CPU", "so": "SO", "versiones": "Versión"}
    for c in corridas:
        for clave, titulo in (("commit", "Commit"), ("ram_total_bytes", "RAM total (bytes)"),
                              ("snapshot", "Snapshot"), ("csv", "CSV"), ("settings_django", "Settings Django")):
            tabla.append([c.fuente, titulo, c.metadata.get(clave), *c.dimensiones])
        for grupo, titulo in grupos.items():
            for clave, valor in c.metadata.get(grupo, {}).items():
                tabla.append([c.fuente, f"{titulo} · {clave}",
                              valor.replace("\r\n", "\n") if isinstance(valor, str) else valor, *c.dimensiones])
    for tema, detalle in LIMITACIONES:
        tabla.append(["Limitación del entorno", tema, detalle])
    formatear(tabla, [42, 28, 92, 16, 14], filtro=False)
    for (celda,) in tabla.iter_rows(min_row=2, min_col=3, max_col=3):
        celda.alignment = Alignment(vertical="center", wrap_text=True)
        valor = str(celda.value or "")
        tabla.row_dimensions[celda.row].height = 15 * max(valor.count("\n") + 1, len(valor) // 86 + 1)


def crear_libro(corridas):
    libro = Workbook()
    libro.remove(libro.active)
    ultimas = asociar_carga(corridas)
    grupos = resultados_estres(corridas)
    agregar_comparacion(libro, ultimas, grupos)
    agregar_corridas(libro, corridas)
    agregar_endpoints(libro, corridas)
    agregar_estres(libro, grupos)
    agregar_metricas(libro, ultimas, grupos)
    agregar_recursos(libro, [ultimas.get(("carga_100", v)) for v in COMPARADAS])
    agregar_entorno(libro, corridas)
    return libro


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--incluir-smoke", action="store_true", help="Incluye las corridas smoke válidas")
    args = parser.parse_args()
    corridas = cargar_corridas(CARPETA / "resultados", args.incluir_smoke)
    salida = CARPETA / "Mediciones_Eficiencia_Desempeno.xlsx"
    crear_libro(corridas).save(salida)
    print(f"{salida} ({len(corridas)} corridas válidas)")


if __name__ == "__main__":
    main()
