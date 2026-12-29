from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone

from .models import OrdenDeTrabajo
from agendas.models import Agenda


class OrdenDeTrabajoSerializer(serializers.ModelSerializer):

    fecha_siguiente_servicio = serializers.DateField(read_only=True)
    kilometraje_siguiente_servicio = serializers.IntegerField(read_only=True)

     # ✅ para el front: muestra pendiente/en_proceso por reloj si no es terminal
    estado_actual = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = OrdenDeTrabajo
        fields = "__all__"
        read_only_fields = (
            "estado",  # ✅ nadie lo setea manualmente
        )

    def get_estado_actual(self, obj: OrdenDeTrabajo):
        # terminal manda
        if obj.estado in (OrdenDeTrabajo.FINALIZADA, OrdenDeTrabajo.ANULADA):
            return obj.estado
        # si no, por tiempo
        return obj.estado_por_tiempo

    def _taller_de_la_orden(self, attrs, instance):
        """Cada técnico trabaja solo con órdenes de su taller; el superusuario indica cuál."""
        taller = attrs.get("taller") or (instance.taller if instance else None)
        user = self.context["request"].user
        if user.is_superuser:
            if taller is None:
                raise serializers.ValidationError({"taller": "Indicá el taller de la orden."})
            return taller

        tecnico = getattr(user, "tecnico", None)
        if tecnico is None:
            raise PermissionDenied("Solo el personal de un taller puede registrar órdenes.")
        if taller is not None and taller != tecnico.taller:
            raise PermissionDenied("No podés registrar órdenes de otro taller.")
        return tecnico.taller

    def _validar_titular(self, attrs, instance):
        cliente = attrs.get("cliente") or instance.cliente
        vehiculo = attrs.get("vehiculo") or instance.vehiculo
        # Al editar sin cambiarlos no se revalida: el vehículo pudo haberse transferido después
        if instance and cliente == instance.cliente and vehiculo == instance.vehiculo:
            return
        if vehiculo.propietario_id != cliente.id:
            raise serializers.ValidationError(
                {"vehiculo": "El vehículo no pertenece al cliente seleccionado."})

    def _validar_entrega(self, attrs, instance):
        fecha_entrega = attrs.get("fecha_entrega")
        if fecha_entrega is None:
            return
        turno = attrs.get("fecha_turno") or instance.fecha_turno
        if turno > timezone.now():
            raise serializers.ValidationError({
                "fecha_entrega": "El turno todavía no ocurrió: dejá vacía la fecha de entrega."})
        if fecha_entrega < timezone.localdate(turno):
            raise serializers.ValidationError({
                "fecha_entrega": "La fecha de entrega no puede ser anterior al turno."})

    def validate(self, attrs):
        instance = getattr(self, "instance", None)

        taller = attrs["taller"] = self._taller_de_la_orden(attrs, instance)
        fecha_turno = attrs.get("fecha_turno")

        # 🔒 Si es update, bloqueos por estado terminal
        if instance is not None:
            if instance.estado in (OrdenDeTrabajo.FINALIZADA, OrdenDeTrabajo.ANULADA):
                raise serializers.ValidationError(
                    "No se puede editar una orden finalizada o anulada."
                )

            # (opcional) si querés mantener tu regla actual: si ya tiene fecha_entrega, no editás nada
            if instance.fecha_entrega is not None:
                raise serializers.ValidationError(
                    "No se puede editar una orden que ya tiene fecha de entrega."
                )

        self._validar_titular(attrs, instance)
        self._validar_entrega(attrs, instance)

        # La agenda es siempre la del taller
        agenda, _ = Agenda.objects.get_or_create(taller=taller)
        attrs["agenda"] = agenda

        if fecha_turno is None:
            return attrs

        # Normalizar timezone
        if timezone.is_naive(fecha_turno):
            fecha_turno = timezone.make_aware(
                fecha_turno,
                timezone.get_current_timezone()
            )

        # Al editar sin mover el turno no se revalida: el taller pudo haber cambiado
        # sus días u horarios después de asignarlo.
        if instance is not None and fecha_turno == instance.fecha_turno:
            return attrs

        # ✅ SOLO validaciones de disponibilidad lógica
        try:
            agenda.verificar_disponibilidad(fecha_turno)
        except ValueError as e:
            raise serializers.ValidationError({"fecha_turno": str(e)})

        return attrs