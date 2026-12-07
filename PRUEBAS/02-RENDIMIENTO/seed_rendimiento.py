"""
Seed de datos para las pruebas de rendimiento de AutoLog (JMeter).

Crea:
  - 1 taller "Taller Rendimiento" con 1 técnico (tecnico_perf / Perf2025!)
  - 1 cliente auxiliar fuera del CSV con un vehículo autorizado para el taller
  - N clientes (cliente_perf001 ... cliente_perfNNN / Perf2025!), cada uno con 1 vehículo
  - 3 órdenes de trabajo finalizadas por vehículo (historial para consultar)
  - usuarios.csv con las credenciales y los IDs que JMeter asigna a cada hilo

Uso (desde la carpeta BACKEND, con el venv activo, en PowerShell):
    python manage.py shell -c "exec(open(r'../PRUEBAS/02-RENDIMIENTO/seed_rendimiento.py', encoding='utf-8').read())"

Variables opcionales de entorno:
    PERF_CLIENTES=100   cantidad de clientes a crear (RNF-RD-03 pide 100 concurrentes;
                        para la prueba de estrés se generan 1000, uno por hilo)
    PERF_CSV=ruta       dónde escribir el CSV (por defecto, usuarios.csv junto al .jmx)

Es idempotente: si los usuarios ya existen, no los duplica. Para que las corridas sean
comparables conviene partir siempre de una base recién migrada (ver README_RENDIMIENTO.md).
"""
import csv
import os
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone

from agendas.models import Agenda
from ordenes.models import OrdenDeTrabajo
from talleres.models import Taller
from usuarios.models import AdministradorTecnico, Cliente, PermisoDeAcceso, Usuario
from vehiculos.models import Marca, Modelo, Vehiculo

PASSWORD = "Perf2025!"
N = int(os.environ.get("PERF_CLIENTES", "100"))
CSV_PATH = Path(os.environ.get("PERF_CSV", Path.cwd().parent / "PRUEBAS" / "02-RENDIMIENTO" / "usuarios.csv"))
if N > 9999:
    raise SystemExit("PERF_CLIENTES admite hasta 9999 (la patente tiene 7 caracteres).")

# El hash se calcula una sola vez: con 1000 usuarios, hashear cada contraseña tardaría minutos.
# El login de JMeter igual verifica el hash completo en cada request, como en uso real.
PASSWORD_HASH = make_password(PASSWORD)


def get_or_create_user(username, email, dni, telefono, **extra):
    user = Usuario.objects.filter(username=username).first()
    if user:
        return user
    user = Usuario(
        username=username, email=email, dni=dni, telefono=telefono,
        first_name=username, last_name="Perf", direccion="Calle Rendimiento 123", **extra,
    )
    user.password = PASSWORD_HASH
    user.save()
    return user


with transaction.atomic():
    taller, _ = Taller.objects.get_or_create(
        nombre="Taller Rendimiento",
        defaults={"telefono": "1149990000", "direccion": "Av. Carga 1000",
                  "descripcion": "Datos para pruebas JMeter"},
    )
    agenda, _ = Agenda.objects.get_or_create(taller=taller)  # normalmente la crea un signal
    u_tec = get_or_create_user("tecnico_perf", "tecnico_perf@autolog.test",
                               "39000000", "1149990001", is_staff=True)
    tecnico, _ = AdministradorTecnico.objects.get_or_create(usuario=u_tec, defaults={"taller": taller})

    marca, _ = Marca.objects.get_or_create(nombre="VOLKSWAGEN")
    modelo, _ = Modelo.objects.get_or_create(nombre="Gol", marca=marca)

    # Crearlo primero mantiene vehiculo_autorizado_id=1 en una base limpia para cualquier N.
    u_aux = get_or_create_user("cliente_perf_aux", "cliente_perf_aux@autolog.test",
                               "39000001", "1149990002")
    cliente_aux, _ = Cliente.objects.get_or_create(usuario=u_aux)
    vehiculo_aux, _ = Vehiculo.objects.get_or_create(
        dominio="AUX00PF",
        defaults={"año": 2018, "modelo": modelo, "propietario": cliente_aux},
    )
    PermisoDeAcceso.objects.get_or_create(
        autoriza=cliente_aux,
        vehiculo_autorizado=vehiculo_aux,
        taller_autorizado=taller,
        cliente_autorizado=None,
        defaults={"fecha_autorizacion": timezone.localdate()},
    )

    filas = []
    ahora = timezone.now()
    for i in range(1, N + 1):
        # Se conserva el formato de 3 dígitos hasta 999 para no cambiar los nombres de la corrida anterior.
        username = f"cliente_perf{i:03d}"
        u = get_or_create_user(username, f"{username}@autolog.test",
                               f"{40000000 + i}", f"11500{i:05d}")
        cliente, _ = Cliente.objects.get_or_create(usuario=u)
        dominio = f"PF{i:03d}AA" if i < 1000 else f"P{i:04d}AA"  # siempre 7 caracteres, sin colisiones
        veh, creado = Vehiculo.objects.get_or_create(
            dominio=dominio,
            defaults={"año": 2018, "modelo": modelo, "propietario": cliente},
        )
        if creado:
            for k in range(3):
                OrdenDeTrabajo.objects.create(
                    cliente=cliente, vehiculo=veh, taller=taller, agenda=agenda,
                    fecha_turno=ahora - timedelta(days=120 * (k + 1)),
                    fecha_entrega=(ahora - timedelta(days=120 * (k + 1) - 1)).date(),
                    kilometraje=30000 + 10000 * k, mantenimiento="preventivo",
                    responsable_tecnico="Técnico Perf",
                    observaciones_tecnicas="Service de rutina (seed rendimiento)",
                )
        filas.append([username, PASSWORD, cliente.id, veh.id])

CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["username", "password", "cliente_id", "vehiculo_id"])
    w.writerows(filas)

print(f"Taller id={taller.id} | Agenda id={agenda.id} | técnico=tecnico_perf | clientes={len(filas)}")
print(f"CSV escrito en: {CSV_PATH}")
print(f"JMeter: -Jtaller_id={taller.id} -Jagenda_id={agenda.id} -Jtecnico_id={tecnico.id} "
      f"-Jmodelo_id={modelo.id} -Jvehiculo_autorizado_id={vehiculo_aux.id}")
