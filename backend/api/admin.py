from django.contrib import admin
from .models import Avaliacao, Carona, Perfil, Ponto, Reserva, User, Veiculo

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["email", "first_name", "is_active", "is_staff"]
    search_fields = ["email", "first_name"]

@admin.register(Ponto)
class PontoAdmin(admin.ModelAdmin):
    list_display = ["nome", "cidade"]
    search_fields = ["nome", "cidade"]

@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ["usuario", "telefone"]
    search_fields = ["usuario__email", "usuario__first_name"]

@admin.register(Veiculo)
class VeiculoAdmin(admin.ModelAdmin):
    list_display = ["modelo", "placa", "motorista", "lugares"]
    search_fields = ["modelo", "placa", "motorista__email"]

@admin.register(Carona)
class CaronaAdmin(admin.ModelAdmin):
    list_display = ["origem", "destino", "saida", "motorista", "status", "vagas"]
    list_filter = ["status", "saida"]

@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = ["carona", "passageiro", "status", "criada_em"]
    list_filter = ["status"]

@admin.register(Avaliacao)
class AvaliacaoAdmin(admin.ModelAdmin):
    list_display = ["carona", "autor", "avaliado", "nota"]
    list_filter = ["nota"]
