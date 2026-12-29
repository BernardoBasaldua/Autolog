from rest_framework import serializers

from .models import Agenda


class AgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Agenda
        # Incluimos todos los campos del modelo en la representación JSON
        fields = "__all__"
        # Campo taller solo lectura, ya que no se modifica con la API
        read_only_fields = ("taller",)

    def validate(self, attrs):
        def valor(campo):
            return attrs.get(campo, getattr(self.instance, campo, None))

        errores = {}
        for campo in ("horario_desde", "horario_hasta"):
            hora = attrs.get(campo)
            if hora is None:
                continue
            if hora.minute or hora.second or hora.microsecond:
                errores[campo] = "El horario debe ser en punto (07:00, 08:00, ...)."
            elif not (Agenda.HORARIO_MINIMO <= hora <= Agenda.HORARIO_MAXIMO):
                errores[campo] = "El horario debe estar entre las 06:00 y las 23:00."

        desde, hasta = valor("horario_desde"), valor("horario_hasta")
        if not errores and desde and hasta and desde >= hasta:
            errores["horario_hasta"] = "El horario de cierre debe ser posterior al de apertura."

        if self.instance and not any(valor(dia) for dia in Agenda.DIAS):
            errores["dias"] = "Elegí al menos un día de atención."

        if errores:
            raise serializers.ValidationError(errores)
        return attrs
