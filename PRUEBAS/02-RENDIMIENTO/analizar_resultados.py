"""Resume un JTL CSV y consolida corridas de rendimiento para Excel en es-AR."""

import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import re
from statistics import mean


JTL_COLUMNS = {
    "timeStamp", "elapsed", "label", "responseCode", "responseMessage",
    "threadName", "success", "grpThreads", "allThreads",
}
ERROR_LABELS = {
    "codigo_http": "Código HTTP inesperado",
    "conexion_timeout": "Conexión o timeout",
    "duracion": "Aserción de duración",
    "contenido": "Aserción de contenido",
    "otros": "Otros",
}
RECURSOS = {
    "cpu_total_pct": "CPU total (%)",
    "cpu_servidor_pct": "CPU servidor (%)",
    "mem_servidor_mb": "Memoria privada servidor (MiB)",
    "cpu_jmeter_pct": "CPU JMeter (%)",
    "mem_jmeter_mb": "Memoria privada JMeter (MiB)",
    "mem_disponible_mb": "Memoria disponible (MiB)",
}
METODO_PERCENTIL = "Percentiles con rango p × (n + 1), interpolación lineal y límite en los extremos."


def percentil(ordenados, p):
    """Método LEGACY de Commons Math, con p como fracción entre 0 y 1."""
    posicion = p * (len(ordenados) + 1)
    if posicion <= 1:
        return ordenados[0]
    if posicion >= len(ordenados):
        return ordenados[-1]
    entero = int(posicion)
    inferior, superior = ordenados[entero - 1:entero + 1]
    return inferior + (posicion - entero) * (superior - inferior)


def categoria_error(fila):
    codigo = fila["responseCode"].strip()
    respuesta = fila["responseMessage"].casefold()
    fallo = (fila.get("failureMessage") or "").casefold()
    if codigo == "CSV_INVALIDO":
        return "otros"
    if not codigo.isdecimal() or re.search(r"java\.net|org\.apache\.http", respuesta + " " + fallo):
        return "conexion_timeout"
    esperado = 201 if fila["label"].startswith("POST /api/ordenes/ (crear OT)") else 200
    if int(codigo) >= 400 or "response code" in fallo or "código de respuesta" in fallo:
        return "codigo_http"
    if fila["label"].startswith(("GET ", "POST ")) and int(codigo) != esperado:
        return "codigo_http"
    if re.search(r"duraci[oó]n|duration|dur[oó] demasiado|(?:lasted|took) too long", fallo):
        return "duracion"
    if re.search(r"contenido|content|jsonpath|json assertion|response text|response body", fallo):
        return "contenido"
    return "otros"


@dataclass
class Metricas:
    inicio: int | None = None
    fin: int | None = None
    tiempos: list[int] = field(default_factory=list)
    errores: Counter = field(default_factory=Counter)
    pico_hilos: int = 0
    picos_grupo: dict[str, int] = field(default_factory=dict)

    def agregar(self, inicio, elapsed, error, grupo, hilos_grupo, hilos_total):
        fin = inicio + elapsed
        self.inicio = inicio if self.inicio is None else min(self.inicio, inicio)
        self.fin = fin if self.fin is None else max(self.fin, fin)
        self.tiempos.append(elapsed)
        if error:
            self.errores[error] += 1
        self.pico_hilos = max(self.pico_hilos, hilos_total)
        self.picos_grupo[grupo] = max(self.picos_grupo.get(grupo, 0), hilos_grupo)

    def resumir(self, umbral):
        tiempos = sorted(self.tiempos)
        n = len(tiempos)
        errores = self.errores.total()
        ventana_ms = self.fin - self.inicio if n else 0
        return {
            "muestras": n,
            "errores": errores,
            "error_pct": 100 * errores / n if n else 0,
            "errores_por_categoria": {k: self.errores[k] for k in ERROR_LABELS},
            "promedio_ms": mean(tiempos) if n else None,
            "minimo_ms": tiempos[0] if n else None,
            "maximo_ms": tiempos[-1] if n else None,
            **{f"p{p}_ms": percentil(tiempos, p / 100) if n else None for p in (90, 95, 99)},
            "bajo_umbral_pct": 100 * sum(t < umbral for t in tiempos) / n if n else 0,
            "throughput_muestras_s": 1000 * n / ventana_ms if ventana_ms > 0 else None,
            "inicio_epoch_ms": self.inicio,
            "fin_epoch_ms": self.fin,
            "ventana_ms": ventana_ms,
            "pico_all_threads": self.pico_hilos,
            "pico_grp_threads": dict(sorted(self.picos_grupo.items())),
        }


def leer_jtl(path):
    total = Metricas()
    por_label = defaultdict(Metricas)
    with path.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo)
        faltantes = JTL_COLUMNS.difference(lector.fieldnames or ())
        if faltantes:
            raise ValueError(f"{path} carece de las columnas {', '.join(sorted(faltantes))}")
        for fila in lector:
            try:
                estado = fila["success"].strip().casefold()
                if estado not in {"true", "false"}:
                    raise ValueError("success debe ser true o false")
                muestra = (
                    int(fila["timeStamp"]),
                    int(fila["elapsed"]),
                    categoria_error(fila) if estado == "false" else None,
                    fila["threadName"].rsplit(" ", 1)[0],
                    int(fila["grpThreads"]),
                    int(fila["allThreads"]),
                )
                total.agregar(*muestra)
                por_label[fila["label"]].agregar(*muestra)
            except (AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"{path}, fila {lector.line_num}: {error}") from error
    return total, por_label


def leer_recursos(path, inicio, fin):
    if not path.is_file() or inicio is None:
        return {}
    valores = {clave: [] for clave in RECURSOS}
    with path.open(encoding="utf-8-sig", newline="") as archivo:
        for fila in csv.DictReader(archivo):
            instante = datetime.fromisoformat(fila["timestamp"]).timestamp() * 1000
            if inicio <= instante <= fin:
                for clave, lecturas in valores.items():
                    valor = fila.get(clave)
                    if valor and valor.strip():
                        lecturas.append(float(valor.replace(",", ".")))
    return {
        k: {"promedio": mean(v), "maximo": max(v), "lecturas": len(v)}
        for k, v in valores.items() if v
    }


def formar_resumen(carpeta, umbral=None):
    metadata = carpeta / "escenario.json"
    escenario = json.loads(metadata.read_text(encoding="utf-8-sig")) if metadata.is_file() else {}
    if umbral is None:
        umbral = int(escenario.get("props", {}).get("umbral_ms", 2000))
    total, por_label = leer_jtl(carpeta / "resultados.jtl")
    return {
        "escenario": escenario.get("escenario", carpeta.name),
        "metadata": escenario,
        "umbral_ms": umbral,
        "metodo_percentil": METODO_PERCENTIL,
        "global": total.resumir(umbral),
        "por_label": {k: v.resumir(umbral) for k, v in sorted(por_label.items())},
        "recursos": leer_recursos(carpeta / "recursos.csv", total.inicio, total.fin),
    }


def numero(valor):
    if valor is None:
        return ""
    if isinstance(valor, float):
        return f"{valor:.2f}".replace(".", ",")
    return str(valor)


def tabla(encabezado, filas):
    def fila_md(fila):
        celdas = [numero(celda).replace("|", r"\|").replace("\n", " ") or "—" for celda in fila]
        return "| " + " | ".join(celdas) + " |"

    return "\n".join([fila_md(encabezado), fila_md(["---"] * len(encabezado)), *map(fila_md, filas)])


def markdown(resumen):
    total = resumen["global"]
    datos = list(resumen["por_label"].items())
    filas = [("Global", total), *datos]
    columnas = {
        "muestras": "Muestras", "errores": "Errores", "error_pct": "% error",
        "promedio_ms": "Prom. ms", "minimo_ms": "Mín. ms", "maximo_ms": "Máx. ms",
        "p90_ms": "p90 ms", "p95_ms": "p95 ms", "p99_ms": "p99 ms",
        "bajo_umbral_pct": f"% < {resumen['umbral_ms']} ms",
        "throughput_muestras_s": "Muestras/s", "pico_all_threads": "Pico hilos totales",
    }
    secciones = [
        f"# Rendimiento de {resumen['escenario']}",
        METODO_PERCENTIL + " El caudal usa la ventana desde el primer inicio hasta el último fin de cada fila.",
        tabla(["Solicitud", *columnas.values()], ([nombre, *(m[k] for k in columnas)] for nombre, m in filas)),
        "## Errores por categoría",
        tabla(
            ["Solicitud", *ERROR_LABELS.values()],
            ([nombre, *(m["errores_por_categoria"][k] for k in ERROR_LABELS)] for nombre, m in filas),
        ),
        "## Picos de hilos activos por grupo",
        tabla(["Solicitud", "Grupo", "Pico"], (
            (nombre, grupo, pico) for nombre, m in filas for grupo, pico in m["pico_grp_threads"].items()
        )),
    ]
    if resumen["recursos"]:
        secciones.extend([
            "## Recursos durante la ventana de carga",
            tabla(["Métrica", "Promedio", "Máximo", "Lecturas"], (
                (RECURSOS[k], v["promedio"], v["maximo"], v["lecturas"]) for k, v in resumen["recursos"].items()
            )),
        ])
    return "\n\n".join(secciones) + "\n"


def consolidar(carpeta, salida):
    corridas = [
        formar_resumen(d) for d in sorted(carpeta.iterdir())
        if d.is_dir() and (d / "resultados.jtl").is_file()
    ]
    props = sorted({k for corrida in corridas for k in corrida["metadata"].get("props", {})})
    columnas = [
        "muestras", "error_pct", "p95_ms", "promedio_ms", "maximo_ms",
        "bajo_umbral_pct", "throughput_muestras_s", "pico_all_threads",
    ]
    with salida.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.writer(archivo, delimiter=";")
        escritor.writerow([
            "escenario", "fecha", *(f"prop_{k}" for k in props), "umbral_ms", *columnas,
            "cpu_servidor_prom_pct", "cpu_servidor_max_pct", "mem_servidor_max_mb",
        ])
        for corrida in corridas:
            meta = corrida["metadata"]
            recursos = corrida["recursos"]
            cpu = recursos.get("cpu_servidor_pct", {})
            memoria = recursos.get("mem_servidor_mb", {})
            escritor.writerow(map(numero, [
                corrida["escenario"], meta.get("fecha"),
                *(meta.get("props", {}).get(k) for k in props),
                corrida["umbral_ms"], *(corrida["global"][k] for k in columnas),
                cpu.get("promedio"), cpu.get("maximo"), memoria.get("maximo"),
            ]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("carpeta", nargs="?", type=Path, help="Carpeta de una corrida")
    modo.add_argument("--consolidar", type=Path, metavar="CARPETA", help="Carpeta que contiene las corridas")
    parser.add_argument("--umbral", type=int, help="Umbral en ms (propiedad umbral_ms de la corrida o 2000)")
    parser.add_argument("--salida", type=Path, default=Path("consolidado.csv"))
    args = parser.parse_args()
    try:
        if args.consolidar:
            if args.umbral is not None:
                parser.error("--umbral se usa con una sola corrida")
            consolidar(args.consolidar, args.salida)
            print(f"Consolidado guardado en {args.salida}")
        else:
            resumen = formar_resumen(args.carpeta, args.umbral)
            (args.carpeta / "resumen.json").write_text(
                json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            texto = markdown(resumen)
            (args.carpeta / "resumen.md").write_text(texto, encoding="utf-8")
            print(texto, end="")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error al analizar resultados: {error}\n")


if __name__ == "__main__":
    main()
