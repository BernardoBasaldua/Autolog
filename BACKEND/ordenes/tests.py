"""Creación de órdenes: permisos, titularidad, fecha de entrega y próximo service."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from ordenes.models import OrdenDeTrabajo
from talleres.models import Taller
from usuarios.models import AdministradorTecnico, Cliente, Usuario
from vehiculos.models import Marca, Modelo, Vehiculo


class CrearOrdenTests(APITestCase):
    def setUp(self):
        self.taller, self.tecnico = self.crear_taller(1)
        self.otro_taller, self.otro_tecnico = self.crear_taller(2)
        self.cliente = Cliente.objects.create(usuario=self.crear_usuario(3))
        self.otro_cliente = Cliente.objects.create(usuario=self.crear_usuario(4))
        modelo = Modelo.objects.create(nombre="Gol", marca=Marca.objects.create(nombre="VW"))
        self.vehiculo = Vehiculo.objects.create(
            dominio="AA000AA", año=2020, modelo=modelo, propietario=self.cliente)
        hoy = timezone.localdate()
        self.futuro = hoy + timedelta(days=14 - hoy.weekday())  # lunes
        self.pasado = self.futuro - timedelta(days=28)
        self.client.force_authenticate(self.tecnico)

    def crear_usuario(self, n, **extra):
        return Usuario.objects.create_user(
            username=f"u{n}", email=f"u{n}@test.com", password="AutoLog2025!",
            dni=f"4000000{n}", telefono=f"+54351300000{n}", **extra)

    def crear_taller(self, n):
        taller = Taller.objects.create(nombre=f"Taller {n}", telefono="1", direccion="x")
        usuario = self.crear_usuario(n, is_staff=True)
        AdministradorTecnico.objects.create(usuario=usuario, taller=taller)
        return taller, usuario

    def crear(self, fecha=None, **datos):
        return self.client.post("/api/ordenes/", {
            "cliente": self.cliente.id, "vehiculo": self.vehiculo.id, "taller": self.taller.id,
            "fecha_turno": f"{fecha or self.futuro}T10:00:00-03:00", "kilometraje": 50000, **datos,
        }, format="json")

    def finalizar(self, orden_id, fecha):
        return self.client.patch(
            f"/api/ordenes/{orden_id}/", {"fecha_entrega": str(fecha)}, format="json")

    def proximo_service(self):
        self.vehiculo.refresh_from_db()
        return self.vehiculo.fecha_prox_servicio, self.vehiculo.kilometraje_prox_servicio

    def test_solo_el_personal_del_taller_crea_ordenes(self):
        for usuario, esperado in ((None, 401), (self.cliente.usuario, 403),
                                  (self.otro_tecnico, 403), (self.tecnico, 201)):
            self.client.force_authenticate(usuario)
            self.assertEqual(self.crear().status_code, esperado, usuario)
        self.assertEqual(OrdenDeTrabajo.objects.count(), 1)

    def test_taller_y_agenda_son_los_del_tecnico(self):
        r = self.crear(taller=None, agenda=self.otro_taller.agenda.id)
        self.assertEqual(r.status_code, 201)
        self.assertEqual((r.data["taller"], r.data["agenda"]), (self.taller.id, self.taller.agenda.id))

    def test_no_se_puede_pasar_una_orden_a_otro_taller(self):
        orden = self.crear().data
        r = self.client.patch(
            f"/api/ordenes/{orden['id']}/", {"taller": self.otro_taller.id}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_superusuario_indica_el_taller(self):
        self.client.force_authenticate(self.crear_usuario(5, is_superuser=True))
        self.assertEqual(self.crear().status_code, 201)
        self.assertEqual(self.crear(taller=None).status_code, 400)

    def test_el_vehiculo_debe_ser_del_cliente(self):
        r = self.crear(cliente=self.otro_cliente.id)
        self.assertEqual(r.status_code, 400)
        self.assertIn("vehiculo", r.data)

    def test_editar_una_orden_de_un_vehiculo_transferido(self):
        orden = self.crear().data
        self.vehiculo.propietario = self.otro_cliente
        self.vehiculo.save()
        r = self.client.patch(
            f"/api/ordenes/{orden['id']}/", {"observaciones_tecnicas": "x"}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_mover_el_turno_siempre_valida_la_agenda(self):
        orden = self.crear().data
        domingo = self.futuro + timedelta(days=6)
        r = self.client.patch(f"/api/ordenes/{orden['id']}/",
                              {"fecha_turno": f"{domingo}T10:00:00-03:00"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_fecha_de_entrega(self):
        for turno, entrega, esperado in (
            (self.futuro, self.futuro, 400),
            (self.pasado, self.pasado - timedelta(days=1), 400),
            (self.pasado, self.pasado, 201),
        ):
            r = self.crear(turno, fecha_entrega=str(entrega))
            self.assertEqual(r.status_code, esperado, (turno, entrega))
        self.assertEqual(r.data["estado"], "finalizada")

        futura = self.crear().data
        self.assertEqual(self.finalizar(futura["id"], self.futuro).status_code, 400)

    def test_el_proximo_service_cambia_al_finalizar(self):
        orden = self.crear(self.pasado).data
        self.assertEqual(orden["kilometraje_siguiente_servicio"], 60000)
        self.assertEqual(self.proximo_service(), (None, None))

        self.assertEqual(self.finalizar(orden["id"], self.pasado).status_code, 200)
        fecha, km = self.proximo_service()
        self.assertEqual((str(fecha), km), (orden["fecha_siguiente_servicio"], 60000))

    def test_agendar_o_eliminar_no_cambia_el_proximo_service(self):
        self.crear(self.pasado, fecha_entrega=str(self.pasado))
        antes = self.proximo_service()
        orden = self.crear(kilometraje=90000).data
        self.client.delete(f"/api/ordenes/{orden['id']}/")
        self.crear(self.pasado, mantenimiento="correctivo", fecha_entrega=str(self.pasado))
        self.assertEqual(self.proximo_service(), antes)

    def test_un_preventivo_anterior_no_pisa_al_ultimo(self):
        self.crear(self.pasado, fecha_entrega=str(self.pasado))
        antes = self.proximo_service()
        viejo = self.pasado - timedelta(days=28)
        self.crear(viejo, kilometraje=40000, fecha_entrega=str(viejo))
        self.assertEqual(self.proximo_service(), antes)

    def test_sin_odometro_no_se_estima_el_kilometraje(self):
        r = self.crear(self.pasado, kilometraje=0, fecha_entrega=str(self.pasado))
        self.assertIsNone(r.data["kilometraje_siguiente_servicio"])
        fecha, km = self.proximo_service()
        self.assertIsNotNone(fecha)
        self.assertIsNone(km)
