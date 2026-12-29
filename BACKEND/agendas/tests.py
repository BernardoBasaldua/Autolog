"""RF-TU-01: días y horarios de turnos definidos por cada taller."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from ordenes.models import OrdenDeTrabajo
from talleres.models import Taller
from usuarios.models import AdministradorTecnico, Cliente, Usuario
from vehiculos.models import Marca, Modelo, Vehiculo


class AgendaRFTU01Tests(APITestCase):
    def setUp(self):
        self.taller, self.tecnico = self.crear_taller(1)
        self.otro_taller, self.otro_tecnico = self.crear_taller(2)
        self.cliente = Cliente.objects.create(usuario=self.crear_usuario(3))
        modelo = Modelo.objects.create(nombre="Gol", marca=Marca.objects.create(nombre="VW"))
        self.vehiculo = Vehiculo.objects.create(
            dominio="AA000AA", año=2020, modelo=modelo, propietario=self.cliente)
        self.url = f"/api/agendas/{self.taller.agenda.id}/"
        # Próximo lunes, al menos una semana adelante
        hoy = timezone.localdate()
        self.lunes = hoy + timedelta(days=14 - hoy.weekday())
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

    def crear_orden(self, dias, hora):
        fecha = self.lunes + timedelta(days=dias)
        return self.client.post("/api/ordenes/", {
            "cliente": self.cliente.id, "vehiculo": self.vehiculo.id, "taller": self.taller.id,
            "fecha_turno": f"{fecha}T{hora}:00-03:00",
        }, format="json")

    def test_por_defecto_lunes_a_sabado(self):
        for dias in range(6):
            self.assertEqual(self.crear_orden(dias, "10:00").status_code, 201)
        r = self.crear_orden(6, "10:00")
        self.assertEqual(r.status_code, 400)
        self.assertIn("no atiende", str(r.data["fecha_turno"]))

    def test_horario_por_defecto_y_en_punto(self):
        for hora, esperado in (("06:00", 400), ("07:00", 201), ("18:00", 201),
                               ("19:00", 400), ("10:30", 400)):
            self.assertEqual(self.crear_orden(0, hora).status_code, esperado, hora)

    def test_cada_taller_define_dias_y_horarios(self):
        r = self.client.patch(self.url, {
            "sabado": False, "domingo": True,
            "horario_desde": "06:00", "horario_hasta": "23:00"}, format="json")
        self.assertEqual(r.status_code, 200)
        for dias, hora, esperado in ((0, "06:00", 201), (0, "23:00", 201),
                                     (5, "10:00", 400), (6, "10:00", 201)):
            self.assertEqual(self.crear_orden(dias, hora).status_code, esperado, (dias, hora))
        self.otro_taller.agenda.refresh_from_db()
        self.assertTrue(self.otro_taller.agenda.sabado)

    def test_varios_turnos_en_la_misma_franja(self):
        for _ in range(3):
            self.assertEqual(self.crear_orden(0, "10:00").status_code, 201)

    def test_configuracion_invalida(self):
        sin_dias = dict.fromkeys(
            ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"), False)
        for datos in ({"horario_desde": "05:00"}, {"horario_hasta": "23:30"},
                      {"horario_desde": "07:30"}, {"horario_desde": "18:00"}, sin_dias):
            self.assertEqual(
                self.client.patch(self.url, datos, format="json").status_code, 400, datos)

    def test_solo_el_taller_modifica_su_agenda(self):
        for usuario, esperado in ((None, 401), (self.cliente.usuario, 403), (self.otro_tecnico, 403)):
            self.client.force_authenticate(usuario)
            for metodo in (self.client.patch, self.client.put, self.client.delete):
                self.assertEqual(metodo(self.url, {"sabado": False}, format="json").status_code, esperado)

    def test_filtro_por_taller(self):
        r = self.client.get(f"/api/agendas/?taller={self.otro_taller.id}")
        self.assertEqual([a["id"] for a in r.data], [self.otro_taller.agenda.id])
        self.assertEqual(self.client.get("/api/agendas/?taller=x").data, [])

    def test_editar_una_orden_sin_mover_el_turno(self):
        orden = self.crear_orden(5, "10:00").data
        self.client.patch(self.url, {"sabado": False}, format="json")
        url = f"/api/ordenes/{orden['id']}/"
        datos = {"taller": self.taller.id, "fecha_turno": orden["fecha_turno"],
                 "observaciones_tecnicas": "x"}
        self.assertEqual(self.client.patch(url, datos, format="json").status_code, 200)
        datos["fecha_turno"] = f"{self.lunes + timedelta(days=5)}T11:00:00-03:00"
        self.assertEqual(self.client.patch(url, datos, format="json").status_code, 400)
        self.assertEqual(OrdenDeTrabajo.objects.count(), 1)

    def test_horario_de_atencion_del_taller(self):
        url = f"/api/talleres/{self.taller.id}/"
        self.assertEqual(self.client.get(url).data["horarioAtencion"], ["Lun a Sáb", "07:00", "18:00"])
        self.client.patch(self.url, {"martes": False, "horario_desde": "08:00"}, format="json")
        self.assertEqual(self.client.get(url).data["horarioAtencion"],
                         ["Lun, Mié, Jue, Vie, Sáb", "08:00", "18:00"])
