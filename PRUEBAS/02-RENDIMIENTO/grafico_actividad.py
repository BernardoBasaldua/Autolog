"""Gráfico de actividad de una corrida de JMeter, al estilo de Locust.

Muestra en paneles alineados por tiempo los usuarios activos, las peticiones y los errores por
segundo, los tiempos de respuesta (mediana y percentil 95) y la CPU del equipo y de Django.
Marca dos puntos:
  - Caudal máximo: el segundo con más respuestas correctas por segundo. Si después se siguen sumando
    usuarios y el caudal no crece, el servidor está saturado.
  - Quiebre: el primer momento en que, durante --sostenido segundos seguidos, el percentil 95
    de la ventana móvil supera el umbral (RNF-RD-02) o los errores superan --error-max %.

En vivo, el botón "Detener corrida" le envía a JMeter la orden Shutdown (o StopTestNow con
"Cortar ya") por su puerto UDP; ejecutar_escenario.ps1 termina normalmente y anota la detención en
validez.json. Con la corrida terminada, "Reproducir" la repite acelerada (×5 a ×60), como un video.

Uso (desde PRUEBAS\\02-RENDIMIENTO, con el Python del venv):
  python grafico_actividad.py resultados\\<carpeta>     HTML estático en la carpeta de la corrida
  python grafico_actividad.py --vivo                    en vivo: toma la corrida en curso o espera la próxima
  python grafico_actividad.py --vivo resultados\\<carpeta>
"""

import argparse
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import re
import secrets
import socket
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from analizar_resultados import percentil

AQUI = Path(__file__).resolve().parent
PLANTILLA = AQUI / "plantilla_grafico.html"
SALIDA = "grafico_actividad.html"
DETENCION = "detencion.json"  # lo escribe el botón Detener; ejecutar_escenario.ps1 lo pasa a validez.json


class LectorIncremental:
    """Devuelve las filas completas nuevas de un CSV que otro proceso sigue escribiendo."""

    def __init__(self, path):
        self.path = path
        self.offset = 0
        self.resto = b""
        self.columnas = None

    def filas(self):
        try:
            with self.path.open("rb") as archivo:
                archivo.seek(self.offset)
                nuevo = archivo.read()
        except FileNotFoundError:
            return []
        self.offset += len(nuevo)
        datos = self.resto + nuevo
        corte = datos.rfind(b"\n")
        # Un salto de línea dentro de un campo entre comillas no cierra la fila.
        while corte >= 0 and datos.count(b'"', 0, corte + 1) % 2:
            corte = datos.rfind(b"\n", 0, corte)
        if corte < 0:
            self.resto = datos
            return []
        self.resto = datos[corte + 1:]
        filas = list(csv.reader(io.StringIO(datos[:corte + 1].decode("utf-8"))))
        if self.columnas is None and filas:
            self.columnas = [c.lstrip("\ufeff") for c in filas.pop(0)]
        return [dict(zip(self.columnas, fila)) for fila in filas if fila]


class Actividad:
    """Agrupa las muestras por segundo (según el instante en que terminan, como Locust)."""

    def __init__(self, umbral=2000, error_max=1.0, ventana=10, sostenido=5, min_muestras=20):
        self.umbral = umbral
        self.error_max = error_max
        self.ventana = ventana
        self.sostenido = sostenido
        self.min_muestras = min_muestras
        self.t0 = None
        self.ultimo_fin = None
        self.cubetas = {}  # segundo -> [muestras, errores, tiempos, hilos activos]
        self.recursos = []  # (epoch ms, cpu total, cpu servidor)

    def agregar_muestra(self, fila):
        inicio = int(fila["timeStamp"])  # JMeter guarda el instante de inicio
        fin = inicio + int(fila["elapsed"])
        if self.t0 is None:
            self.t0 = inicio - inicio % 1000
        self.ultimo_fin = fin if self.ultimo_fin is None else max(self.ultimo_fin, fin)
        cubeta = self.cubetas.setdefault(max(0, (fin - self.t0) // 1000), [0, 0, [], 0])
        cubeta[0] += 1
        if fila["success"].strip().casefold() != "true":
            cubeta[1] += 1
        cubeta[2].append(int(fila["elapsed"]))
        cubeta[3] = max(cubeta[3], int(fila["allThreads"]))

    def agregar_recurso(self, fila):
        try:
            instante = datetime.fromisoformat(fila["timestamp"]).timestamp() * 1000
            total = float(fila["cpu_total_pct"]) if fila.get("cpu_total_pct") else None
            servidor = float(fila["cpu_servidor_pct"]) if fila.get("cpu_servidor_pct") else None
        except (KeyError, ValueError):
            return
        self.recursos.append((instante, total, servidor))

    def serializar(self, parcial=False):
        datos = {
            "umbral": self.umbral, "error_max": self.error_max, "ventana": self.ventana,
            "sostenido": self.sostenido, "t": [], "usuarios": [], "rps": [], "ok": [], "eps": [],
            "error_pct": [], "p50": [], "p95": [], "cpu_total": [], "cpu_servidor": [],
            "resumen": None, "quiebre": None, "caudal_max": None, "inicio": None,
        }
        if self.t0 is None:
            return datos
        ultimo = max(self.cubetas)
        if parcial:  # el segundo en curso todavía recibe muestras
            ultimo = min(ultimo, (self.ultimo_fin - self.t0) // 1000 - 2)
        if ultimo < 0:
            return datos

        cpu = {}
        for instante, total, servidor in self.recursos:
            segundo = int((instante - self.t0) // 1000)
            if 0 <= segundo <= ultimo:
                cpu.setdefault(segundo, []).append((total, servidor))

        def promedio(valores):
            valores = [v for v in valores if v is not None]
            return round(sum(valores) / len(valores), 1) if valores else None

        usuarios = 0
        racha = 0
        ultima_cpu, edad_cpu = (None, None), 0
        todos = []
        for segundo in range(ultimo + 1):
            cubeta = self.cubetas.get(segundo)
            if cubeta:
                todos.extend(cubeta[2])
                if cubeta[3]:
                    usuarios = cubeta[3]
            desde = max(0, segundo - self.ventana + 1)
            ventana = [self.cubetas[s] for s in range(desde, segundo + 1) if s in self.cubetas]
            n = sum(c[0] for c in ventana)
            errores = sum(c[1] for c in ventana)
            tiempos = sorted(t for c in ventana for t in c[2])
            largo = segundo + 1 - desde
            p95 = percentil(tiempos, 0.95) if n else None
            error_pct = 100 * errores / n if n else None
            datos["t"].append(segundo)
            datos["usuarios"].append(usuarios)
            datos["rps"].append(round(n / largo, 2))
            datos["ok"].append(round((n - errores) / largo, 2))
            datos["eps"].append(round(errores / largo, 2))
            datos["error_pct"].append(None if error_pct is None else round(error_pct, 2))
            datos["p50"].append(round(percentil(tiempos, 0.5), 1) if n else None)
            datos["p95"].append(None if p95 is None else round(p95, 1))
            # El medidor lee cada ~1 s con algo de deriva: un segundo sin lectura repite la anterior.
            lecturas = cpu.get(segundo)
            if lecturas:
                ultima_cpu = (promedio(t for t, _ in lecturas), promedio(s for _, s in lecturas))
                edad_cpu = 0
            else:
                edad_cpu += 1
                if edad_cpu > 2:
                    ultima_cpu = (None, None)
            datos["cpu_total"].append(ultima_cpu[0])
            datos["cpu_servidor"].append(ultima_cpu[1])

            supera_tiempo = p95 is not None and p95 > self.umbral
            supera_errores = error_pct is not None and error_pct > self.error_max
            if n >= self.min_muestras and (supera_tiempo or supera_errores):
                racha += 1
            else:
                racha = 0
            if racha == self.sostenido and datos["quiebre"] is None:
                i = segundo - self.sostenido + 1
                datos["quiebre"] = {
                    "t": i, "usuarios": datos["usuarios"][i],
                    "p95": datos["p95"][i], "error_pct": datos["error_pct"][i],
                }

        completos = [i for i in datos["t"] if i >= self.ventana - 1] or datos["t"]
        # Caudal útil: solo respuestas correctas. Bajo saturación las lentas también cuentan como
        # respuestas, pero fallan la aserción de duración y no son trabajo que sirva al usuario.
        mejor = max(completos, key=lambda i: datos["ok"][i])
        datos["caudal_max"] = {"t": mejor, "rps": datos["ok"][mejor], "usuarios": datos["usuarios"][mejor]}

        todos.sort()
        muestras = len(todos)
        errores = sum(c[1] for s, c in self.cubetas.items() if s <= ultimo)
        primer_error = next((s for s in range(ultimo + 1) if self.cubetas.get(s, (0, 0))[1]), None)
        datos["resumen"] = {
            "muestras": muestras,
            "errores": errores,
            "error_pct": round(100 * errores / muestras, 2) if muestras else 0,
            "p95": round(percentil(todos, 0.95), 1) if muestras else None,
            "pico_usuarios": max(datos["usuarios"]),
            "duracion": ultimo + 1,
            "primer_error": None if primer_error is None else {
                "t": primer_error, "usuarios": datos["usuarios"][primer_error],
            },
        }
        datos["inicio"] = datetime.fromtimestamp(self.t0 / 1000).isoformat(timespec="seconds")
        if not parcial:  # la reproducción acelerada necesita los totales exactos de cada instante
            datos.update(self.acumulados(ultimo))
        return datos

    def acumulados(self, ultimo):
        """Muestras, errores y p95 desde el inicio hasta cada segundo, con un histograma por ms."""
        maximo = max((max(c[2]) for s, c in self.cubetas.items() if s <= ultimo and c[2]), default=0)
        histograma = [0] * (maximo + 1)
        muestras = errores = 0
        salida = {"acum_muestras": [], "acum_errores": [], "acum_p95": []}
        for segundo in range(ultimo + 1):
            cubeta = self.cubetas.get(segundo)
            if cubeta:
                muestras += cubeta[0]
                errores += cubeta[1]
                for tiempo in cubeta[2]:
                    histograma[tiempo] += 1
            salida["acum_muestras"].append(muestras)
            salida["acum_errores"].append(errores)
            p95 = percentil_histograma(histograma, muestras, 0.95) if muestras else None
            salida["acum_p95"].append(None if p95 is None else round(p95, 1))
        return salida


def percentil_histograma(histograma, n, p):
    """Mismo método que analizar_resultados.percentil, sobre un histograma de valores enteros."""
    posicion = p * (n + 1)
    if posicion <= 1:
        posiciones = [1]
    elif posicion >= n:
        posiciones = [n]
    else:
        posiciones = [int(posicion), int(posicion) + 1]
    valores = []
    acumulado = 0
    for valor, cuenta in enumerate(histograma):
        acumulado += cuenta
        while len(valores) < len(posiciones) and acumulado >= posiciones[len(valores)]:
            valores.append(valor)
        if len(valores) == len(posiciones):
            break
    if len(valores) == 1:
        return valores[0]
    return valores[0] + (posicion - int(posicion)) * (valores[1] - valores[0])


def leer_umbral(carpeta, por_defecto):
    try:
        escenario = json.loads((carpeta / "escenario.json").read_text(encoding="utf-8-sig"))
        return int(escenario["props"]["umbral_ms"]), escenario.get("escenario", carpeta.name)
    except (OSError, ValueError, KeyError, TypeError):
        return por_defecto, carpeta.name


def nueva_actividad(carpeta, args):
    umbral, nombre = leer_umbral(carpeta, args.umbral or 2000)
    if args.umbral:
        umbral = args.umbral
    return Actividad(umbral, args.error_max, args.ventana, args.sostenido, args.min_muestras), nombre


def pagina(modo, datos=None, token=""):
    contenido = json.dumps(datos, ensure_ascii=False).replace("<", "\\u003c")
    return (PLANTILLA.read_text(encoding="utf-8").replace("__MODO__", modo).replace("__TOKEN__", token)
            .replace("/*__DATOS__*/null", contenido))


def generar_estatico(carpeta, args):
    jtl = carpeta / "resultados.jtl"
    if not jtl.is_file():
        raise FileNotFoundError(f"No existe {jtl}")
    actividad, nombre = nueva_actividad(carpeta, args)
    for fila in LectorIncremental(jtl).filas():
        actividad.agregar_muestra(fila)
    for fila in LectorIncremental(carpeta / "recursos.csv").filas():
        actividad.agregar_recurso(fila)
    datos = actividad.serializar()
    try:
        detencion = json.loads((carpeta / DETENCION).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        detencion = None
    datos.update(estado="estatico", corrida=nombre, carpeta=carpeta.name, detencion=detencion)
    salida = carpeta / SALIDA
    salida.write_text(pagina("estatico", datos), encoding="utf-8")
    return salida, datos


class Seguidor:
    """Sigue una corrida en curso. Sin carpeta, toma la que esté corriendo o espera la próxima."""

    def __init__(self, carpeta, resultados, args):
        self.args = args
        self.resultados = resultados
        self.lock = threading.Lock()
        self.existentes = {d.name for d in resultados.iterdir() if d.is_dir()} if resultados.is_dir() else set()
        self.carpeta = None
        if carpeta:
            self.abrir(carpeta)

    def abrir(self, carpeta):
        self.carpeta = carpeta
        self.actividad, self.nombre = nueva_actividad(carpeta, self.args)
        self.jtl = LectorIncremental(carpeta / "resultados.jtl")
        self.recursos = LectorIncremental(carpeta / "recursos.csv")
        print(f"Siguiendo la corrida {carpeta.name}")

    def buscar(self):
        if not self.resultados.is_dir():
            return
        ahora = time.time()
        candidatas = []
        for d in self.resultados.iterdir():
            if not d.is_dir() or (d / "validez.json").exists():
                continue
            jtl = d / "resultados.jtl"
            if d.name not in self.existentes or (jtl.is_file() and ahora - jtl.stat().st_mtime < 30):
                candidatas.append(d)
        if candidatas:
            self.abrir(max(candidatas, key=lambda d: d.name))

    def datos(self):
        with self.lock:
            if self.carpeta is None:
                self.buscar()
            if self.carpeta is None:
                return {"estado": "esperando", "corrida": None, "t": []}
            # Las muestras viejas pesan poco; se leen antes de mirar si terminó para no perder el final.
            terminada = (self.carpeta / "validez.json").exists()
            for fila in self.jtl.filas():
                self.actividad.agregar_muestra(fila)
            for fila in self.recursos.filas():
                self.actividad.agregar_recurso(fila)
            datos = self.actividad.serializar(parcial=not terminada)
            datos.update(estado="terminada" if terminada else "corriendo", corrida=self.nombre,
                         carpeta=self.carpeta.name, detencion=self.leer_detencion())
            return datos

    def leer_detencion(self):
        try:
            return json.loads((self.carpeta / DETENCION).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def detener(self, orden):
        """Pide a JMeter que termine. Shutdown deja terminar las peticiones en curso; StopTestNow corta ya."""
        if orden not in ("Shutdown", "StopTestNow"):
            raise ValueError("Orden desconocida")
        with self.lock:
            if self.carpeta is None or (self.carpeta / "validez.json").exists():
                raise ValueError("No hay una corrida en curso")
            # JMeter en consola informa el puerto UDP donde escucha estas órdenes (4445 por defecto).
            try:
                salida = (self.carpeta / "jmeter.stdout.log").read_text(encoding="utf-8", errors="replace")
            except OSError:
                salida = ""
            puertos = re.findall(r"message on port (\d+)", salida)
            if not puertos:
                raise ValueError("JMeter todavía no arrancó")
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.sendto(orden.encode("ascii"), ("127.0.0.1", int(puertos[-1])))
            registro = {"orden": orden, "solicitada": datetime.now().isoformat(timespec="seconds")}
            anterior = self.leer_detencion()
            if anterior and anterior.get("orden") == "Shutdown" and orden == "StopTestNow":
                registro["shutdown_solicitado"] = anterior.get("solicitada")
            (self.carpeta / DETENCION).write_text(json.dumps(registro, ensure_ascii=False), encoding="utf-8")
            print(f"{orden} enviado a JMeter (puerto {puertos[-1]})")
            return registro


def servir_en_vivo(seguidor, puerto, abrir):
    token = secrets.token_urlsafe(24)
    html = pagina("vivo", token=token).encode("utf-8")

    class Manejador(BaseHTTPRequestHandler):
        def responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_POST(self):
            # La clave va en una cabecera propia: otra página del navegador no puede enviarla sin
            # una verificación CORS previa que este servidor nunca autoriza.
            if self.path != "/detener" or not secrets.compare_digest(self.headers.get("X-Token", ""), token):
                self.send_error(403)
                return
            try:
                largo = min(int(self.headers.get("Content-Length", "0")), 1024)
                orden = json.loads(self.rfile.read(largo) or b"{}").get("orden", "Shutdown")
                resultado = {"ok": True, **seguidor.detener(orden)}
                codigo = 200
            except (ValueError, OSError, AttributeError) as error:
                resultado, codigo = {"ok": False, "error": str(error)}, 409
            self.responder(codigo, json.dumps(resultado, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self.responder(200, html, "text/html; charset=utf-8")
            elif self.path.startswith("/datos"):
                self.responder(200, json.dumps(seguidor.datos(), ensure_ascii=False).encode("utf-8"))
            else:
                self.send_error(404)

        def log_message(self, *_):
            pass

    # En Windows, SO_REUSEADDR (activo por defecto en http.server) deja que dos procesos escuchen en
    # el mismo puerto y las peticiones van a cualquiera de los dos: se desactiva para que falle claro.
    class Servidor(ThreadingHTTPServer):
        allow_reuse_address = False

    try:
        servidor = Servidor(("127.0.0.1", puerto), Manejador)
    except OSError as error:
        raise OSError(f"el puerto {puerto} está ocupado (¿ya hay un gráfico en vivo abierto?). "
                      f"Cerralo o usá --puerto. Detalle: {error}") from error
    url = f"http://127.0.0.1:{puerto}/"
    print(f"Gráfico en vivo en {url} (Ctrl+C para cerrarlo)")
    if seguidor.carpeta is None:
        print(f"Esperando una corrida en {seguidor.resultados}")
    if abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("carpeta", nargs="?", type=Path, help="Carpeta de la corrida")
    parser.add_argument("--vivo", action="store_true", help="Servir el gráfico y actualizarlo mientras corre JMeter")
    parser.add_argument("--resultados", type=Path, default=AQUI / "resultados",
                        help="Carpeta donde --vivo busca la corrida (por defecto resultados\\)")
    parser.add_argument("--puerto", type=int, default=8089)
    parser.add_argument("--umbral", type=int, help="Umbral de p95 en ms (por defecto el de la corrida o 2000)")
    parser.add_argument("--error-max", type=float, default=1.0, help="Porcentaje de errores que marca el quiebre")
    parser.add_argument("--ventana", type=int, default=10, help="Segundos de la ventana móvil")
    parser.add_argument("--sostenido", type=int, default=5, help="Segundos seguidos fuera de criterio para el quiebre")
    parser.add_argument("--min-muestras", type=int, default=20, help="Muestras mínimas en la ventana para evaluar")
    parser.add_argument("--no-abrir", action="store_true", help="No abrir el navegador")
    args = parser.parse_args()
    if args.ventana < 1 or args.sostenido < 1:
        parser.error("--ventana y --sostenido deben ser al menos 1")

    try:
        if args.vivo:
            carpeta = args.carpeta.resolve() if args.carpeta else None
            servir_en_vivo(Seguidor(carpeta, args.resultados.resolve(), args), args.puerto, not args.no_abrir)
        elif args.carpeta:
            salida, datos = generar_estatico(args.carpeta.resolve(), args)
            quiebre = datos["quiebre"]
            print(f"Gráfico guardado en {salida}")
            if quiebre:
                print(f"Quiebre a los {quiebre['t']} s con {quiebre['usuarios']} usuarios activos")
            if not args.no_abrir:
                webbrowser.open(salida.as_uri())
        else:
            parser.error("indicá la carpeta de una corrida o usá --vivo")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error al generar el gráfico: {error}\n")


if __name__ == "__main__":
    main()
