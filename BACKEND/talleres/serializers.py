from rest_framework import serializers

from agendas.models import Agenda

from .models.taller import Taller


class TallerSerializer(serializers.ModelSerializer):

    horarioAtencion = serializers.SerializerMethodField()

    class Meta:
        model = Taller
        fields = (
            "__all__"  # o explícitamente: ['id', 'nombre', 'descripcion', 'telefono', 'direccion']
        )

    def get_horarioAtencion(self, obj):
        """[días, desde, hasta] según la agenda del taller, ej. ["Lun a Sáb", "07:00", "18:00"]."""
        agenda = getattr(obj, "agenda", None) or Agenda(taller=obj)
        nombres = ("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom")
        abiertos = [i for i, dia in enumerate(Agenda.DIAS) if getattr(agenda, dia)]
        corridos = len(abiertos) > 2 and abiertos[-1] - abiertos[0] == len(abiertos) - 1
        if corridos:
            dias = f"{nombres[abiertos[0]]} a {nombres[abiertos[-1]]}"
        else:
            dias = ", ".join(nombres[i] for i in abiertos)
        return [dias, str(agenda.horario_desde)[:5], str(agenda.horario_hasta)[:5]]
