from django_filters import rest_framework as filters
from .models import Carona, Reserva

class CaronaFilter(filters.FilterSet):
    data = filters.DateFilter(field_name="saida", lookup_expr="date")
    hora_min = filters.TimeFilter(field_name="saida", lookup_expr="time__gte")
    hora_max = filters.TimeFilter(field_name="saida", lookup_expr="time__lte")
    com_vagas = filters.BooleanFilter(method="filter_com_vagas")
    class Meta:
        model = Carona
        fields = ["origem", "destino", "data", "hora_min", "hora_max", "com_vagas"]
    def filter_com_vagas(self, queryset, name, value):
        if not value: return queryset
        from django.db.models import Count, Q, F
        return queryset.annotate(vagas_aceitas=Count("reservas", filter=Q(reservas__status="aceita"))).filter(vagas_aceitas__lt=F("vagas"))

class ReservaFilter(filters.FilterSet):
    class Meta:
        model = Reserva
        fields = ["status"]
