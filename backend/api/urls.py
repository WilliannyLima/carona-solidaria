from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (AlterarSenhaView, AvaliacaoViewSet, CadastroView, CaronaViewSet, EuView, LoginView, OficialStatusView, PontoViewSet, RenovarView, ReservaViewSet, UsuarioViewSet, VeiculoViewSet)

router = DefaultRouter()
router.register("pontos", PontoViewSet)
router.register("veiculos", VeiculoViewSet, basename="veiculo")
router.register("caronas", CaronaViewSet, basename="carona")
router.register("reservas", ReservaViewSet, basename="reserva")
router.register("avaliacoes", AvaliacaoViewSet, basename="avaliacao")
router.register("usuarios", UsuarioViewSet, basename="usuario")
urlpatterns = [
    path("integracao/oficial/status/", OficialStatusView.as_view(), name="oficial-status"),
    path("auth/cadastro/", CadastroView.as_view(), name="cadastro"),
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/renovar/", RenovarView.as_view(), name="renovar"),
    path("auth/eu/", EuView.as_view(), name="eu"),
    path("auth/alterar-senha/", AlterarSenhaView.as_view(), name="alterar-senha"),
    path("", include(router.urls)),
]
