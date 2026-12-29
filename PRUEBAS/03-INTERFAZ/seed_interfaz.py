"""
Crea la base de datos de las pruebas de interfaz (Katalon y Playwright).

Uso (en PowerShell, desde PRUEBAS/03-INTERFAZ):
    ..\\..\\BACKEND\\venv\\Scripts\\python.exe seed_interfaz.py

Trabaja solo sobre BACKEND/db_interfaz.sqlite3 (settings autolog.settings_interfaz).
Cada ejecución BORRA los datos de esa base y los vuelve a crear, así las pruebas parten
siempre del mismo estado y los turnos "futuros" siguen siendo futuros.

Los usuarios coinciden con playwright/tests/datos-prueba.js: si se cambian acá, cambiarlos allá.
"""
import os
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "BACKEND"
sys.path.insert(0, str(BACKEND))
os.environ["DJANGO_SETTINGS_MODULE"] = "autolog.settings_interfaz"

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone  # noqa: E402

from ordenes.models import OrdenDeTrabajo  # noqa: E402
from talleres.models import Taller  # noqa: E402
from usuarios.models import AdministradorTecnico, Cliente, Usuario  # noqa: E402
from vehiculos.models import Marca, Modelo, Vehiculo  # noqa: E402

PASSWORD = "AutoLog2025!"
MODELOS = {
    "Toyota": ["Corolla", "Hilux"],
    "Volkswagen": ["Gol", "Amarok"],
    "Ford": ["Fiesta", "Ranger"],
}


def dia_habil(dias):
    """Fecha a `dias` de hoy; si cae en fin de semana, sigue en la misma dirección."""
    fecha = timezone.localdate() + timedelta(days=dias)
    while fecha.weekday() >= 5:
        fecha += timedelta(days=1 if dias > 0 else -1)
    return fecha


def turno(fecha, hora):
    return timezone.make_aware(datetime.combine(fecha, time(hora)))


def crear_datos():
    taller = Taller.objects.create(  # la agenda la crea la señal de Django
        nombre="Taller Playwright", cuit="20409990021", telefono="+543513000003",
        direccion="Av. Testing 123", descripcion="Datos para las pruebas de interfaz",
    )
    u_tecnico = Usuario.objects.create_user(
        username="tecnico_playwright", password=PASSWORD, email="tecnico_playwright@test.com",
        first_name="Laura", last_name="Playwright", dni="40999002", telefono="+543513000002",
        direccion="Av. Testing 123", is_staff=True,
    )
    AdministradorTecnico.objects.create(usuario=u_tecnico, taller=taller)

    u_cliente = Usuario.objects.create_user(
        username="cliente_playwright", password=PASSWORD, email="cliente_playwright@test.com",
        first_name="Carlos", last_name="Playwright", dni="40999001", telefono="+543513000001",
        direccion="Calle Prueba 456",
    )
    cliente = Cliente.objects.create(usuario=u_cliente)

    modelos = {}
    for nombre_marca, nombres in MODELOS.items():
        marca = Marca.objects.create(nombre=nombre_marca)
        for nombre in nombres:
            modelos[nombre] = Modelo.objects.create(nombre=nombre, marca=marca)

    corolla = Vehiculo.objects.create(
        dominio="PW001AA", año=2020, modelo=modelos["Corolla"], propietario=cliente)
    gol = Vehiculo.objects.create(
        dominio="PW002AA", año=2018, modelo=modelos["Gol"], propietario=cliente)

    def orden(vehiculo, fecha, hora, km, tipo, detalle, entrega=None):
        return OrdenDeTrabajo.objects.create(
            cliente=cliente, vehiculo=vehiculo, taller=taller, agenda=taller.agenda,
            fecha_turno=turno(fecha, hora), fecha_entrega=entrega, kilometraje=km,
            mantenimiento=tipo, responsable_tecnico="Juan Pérez", observaciones_tecnicas=detalle,
        )

    preventivo, correctivo = OrdenDeTrabajo.PREVENTIVO, OrdenDeTrabajo.CORRECTIVO
    # El estado lo calcula el modelo según la fecha de turno y la de entrega.
    # Las preventivas finalizadas dan el próximo service de cada vehículo.
    hace_6_meses, hace_3_meses = dia_habil(-180), dia_habil(-90)
    orden(corolla, hace_6_meses, 9, 50000, preventivo, "Cambio de aceite y filtros", hace_6_meses)
    orden(gol, hace_3_meses, 11, 72000, preventivo, "Service general", hace_3_meses)
    orden(gol, dia_habil(-30), 10, 73000, correctivo, "Ruido en tren delantero").anular()
    # Dos en proceso: una para confirmar la anulación y otra para cancelarla (CP-TA-09).
    orden(corolla, dia_habil(-1), 9, 55000, correctivo, "Cambio de pastillas de freno")
    orden(gol, dia_habil(-1), 10, 74000, correctivo, "Revisión de batería")
    orden(corolla, dia_habil(14), 9, 56000, correctivo, "Alineación y balanceo")
    orden(gol, dia_habil(21), 10, 75000, correctivo, "Cambio de correa")


def main():
    nombre_base = Path(settings.DATABASES["default"]["NAME"]).name
    if nombre_base != "db_interfaz.sqlite3":  # flush borra todo: nunca sobre otra base
        raise SystemExit(f"Se esperaba db_interfaz.sqlite3 y la configuración apunta a {nombre_base}.")

    call_command("migrate", interactive=False, verbosity=0)
    with transaction.atomic():
        call_command("flush", interactive=False, verbosity=0)
        crear_datos()

    print(f"Base lista: {settings.DATABASES['default']['NAME']}")
    print(f"Usuarios: cliente_playwright y tecnico_playwright (contraseña {PASSWORD})")
    for o in OrdenDeTrabajo.objects.select_related("vehiculo").order_by("fecha_turno"):
        print(f"  OT {o.id}: {o.vehiculo.dominio}  "
              f"{timezone.localtime(o.fecha_turno):%d/%m/%Y %H:%M}  {o.get_estado_display()}")


if __name__ == "__main__":
    main()
