from datetime import timedelta
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import CreateAPIView, GenericAPIView, RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .filters import CaronaFilter, ReservaFilter
from .models import Avaliacao, Carona, Ponto, Reserva, Veiculo
from .permissions import DonoDaInstancia, SomenteAdmin, SomenteAdminEscreve
from .serializers import (AlterarSenhaSerializer, AvaliacaoSerializer, CadastroSerializer, CaronaSerializer, LoginSerializer, PontoSerializer, ReservaSerializer, UsuarioSerializer, VeiculoSerializer)

User = get_user_model()

def conflito(usuario, saida, excluir=None):
    rides = Carona.objects.filter(saida__gt=saida-timedelta(hours=1), saida__lt=saida+timedelta(hours=1), status=Carona.Status.ABERTA)
    if excluir: rides = rides.exclude(pk=excluir)
    if rides.filter(motorista=usuario).exists(): return True
    return Reserva.objects.filter(passageiro=usuario, status=Reserva.Status.ACEITA, carona__in=rides).exists()

class CadastroView(CreateAPIView):
    serializer_class = CadastroSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

class RenovarView(TokenRefreshView):
    permission_classes = [AllowAny]
    authentication_classes = []

class EuView(RetrieveUpdateAPIView):
    serializer_class = UsuarioSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]
    def get_object(self): return self.request.user

class AlterarSenhaView(GenericAPIView):
    serializer_class = AlterarSenhaSerializer
    permission_classes = [IsAuthenticated]
    def post(self, request):
        serializer = self.get_serializer(data=request.data); serializer.is_valid(raise_exception=True); serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

class PontoViewSet(viewsets.ModelViewSet):
    queryset = Ponto.objects.all(); serializer_class = PontoSerializer; permission_classes = [SomenteAdminEscreve]; search_fields = ["nome", "cidade"]; ordering_fields = ["nome", "cidade"]; ordering = ["cidade", "nome"]
    def destroy(self, request, *args, **kwargs):
        point = self.get_object()
        if Carona.objects.filter(Q(origem=point) | Q(destino=point)).exists(): raise ValidationError({"detail": "Não é possível excluir um ponto usado por uma carona."})
        return super().destroy(request, *args, **kwargs)

class VeiculoViewSet(viewsets.ModelViewSet):
    serializer_class = VeiculoSerializer; permission_classes = [IsAuthenticated, DonoDaInstancia]
    def get_queryset(self): return Veiculo.objects.filter(motorista=self.request.user).select_related("motorista")
    def perform_create(self, serializer): serializer.save(motorista=self.request.user)
    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.caronas.filter(status=Carona.Status.ABERTA).exists(): raise ValidationError({"detail": "Não é possível excluir um veículo com caronas abertas."})
        if obj.caronas.exists(): raise ValidationError({"detail": "Não é possível excluir um veículo usado por viagens registradas."})
        return super().destroy(request, *args, **kwargs)

class CaronaViewSet(viewsets.ModelViewSet):
    serializer_class = CaronaSerializer; filterset_class = CaronaFilter; search_fields = ["observacoes"]; ordering_fields = ["saida", "contribuicao"]; ordering = ["saida"]
    def get_queryset(self):
        qs = Carona.objects.select_related("motorista", "veiculo", "origem", "destino").annotate(_avaliacao=Avg("motorista__avaliacoes_recebidas__nota"))
        if self.action == "minhas": return qs.filter(motorista=self.request.user)
        if self.action in ["reservas", "cancelar", "realizar", "partial_update", "update"]: return qs.filter(motorista=self.request.user)
        if self.action == "retrieve": return qs
        return qs.filter(status=Carona.Status.ABERTA, saida__gt=timezone.now())
    def get_permissions(self):
        if self.action in ["list", "retrieve"]: return [AllowAny()]
        return [IsAuthenticated(), DonoDaInstancia()]
    def perform_create(self, serializer):
        leave = serializer.validated_data["saida"]
        if conflito(self.request.user, leave): raise ValidationError({"saida": "Você já participa de outra carona com menos de uma hora de diferença."})
        serializer.save(motorista=self.request.user)
    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def minhas(self, request):
        qs = self.filter_queryset(Carona.objects.filter(motorista=request.user).select_related("motorista", "veiculo", "origem", "destino"))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data) if page is not None else Response(self.get_serializer(qs, many=True).data)
    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated])
    def reservas(self, request, pk=None):
        ride = self.get_object()
        qs = ride.reservas.select_related("passageiro", "passageiro__perfil")
        from .serializers import ReservaSerializer
        page = self.paginate_queryset(qs); data = ReservaSerializer(page or qs, many=True, context=self.get_serializer_context()).data
        return self.get_paginated_response(data) if page is not None else Response(data)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, DonoDaInstancia])
    @transaction.atomic
    def cancelar(self, request, pk=None):
        ride = self.get_object()
        if ride.status != Carona.Status.ABERTA or ride.saida <= timezone.now(): raise ValidationError({"detail": "Esta carona não pode mais ser cancelada."})
        ride.status = Carona.Status.CANCELADA; ride.save(update_fields=["status"])
        ride.reservas.filter(status__in=[Reserva.Status.PENDENTE, Reserva.Status.ACEITA]).update(status=Reserva.Status.CANCELADA)
        return Response(self.get_serializer(ride).data)
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, DonoDaInstancia])
    def realizar(self, request, pk=None):
        ride = self.get_object()
        if ride.status != Carona.Status.ABERTA or ride.saida > timezone.now(): raise ValidationError({"detail": "A carona só pode ser realizada depois da saída."})
        ride.status = Carona.Status.REALIZADA; ride.save(update_fields=["status"])
        return Response(self.get_serializer(ride).data)

class ReservaViewSet(viewsets.ModelViewSet):
    serializer_class = ReservaSerializer; filterset_class = ReservaFilter; ordering_fields = ["carona__saida"]; ordering = ["carona__saida"]; http_method_names = ["get", "post", "head", "options"]
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        qs = Reserva.objects.select_related("carona", "carona__motorista", "carona__veiculo", "carona__origem", "carona__destino", "passageiro")
        if self.request.user.is_staff: return qs
        return qs.filter(Q(passageiro=self.request.user) | Q(carona__motorista=self.request.user))
    def perform_create(self, serializer):
        ride = serializer.validated_data["carona"]
        if conflito(self.request.user, ride.saida): raise ValidationError({"carona": "Você já participa de outra carona com menos de uma hora de diferença."})
        serializer.save(passageiro=self.request.user)
    def _act(self, request, obj, action_name):
        if action_name == "cancelar":
            if obj.passageiro_id != request.user.id: raise ValidationError({"detail": "Você só pode cancelar sua própria reserva."})
            if obj.status not in [Reserva.Status.PENDENTE, Reserva.Status.ACEITA] or obj.carona.saida <= timezone.now(): raise ValidationError({"detail": "Esta reserva não pode mais ser cancelada."})
            obj.status = Reserva.Status.CANCELADA
        else:
            if obj.carona.motorista_id != request.user.id: raise ValidationError({"detail": "Somente o motorista pode gerenciar esta reserva."})
            if obj.status != Reserva.Status.PENDENTE: raise ValidationError({"detail": "Somente pedidos pendentes podem ser alterados."})
            if action_name == "aceitar":
                if obj.carona.vagas_restantes < 1: raise ValidationError({"detail": "Não há vagas restantes."})
                if conflito(obj.passageiro, obj.carona.saida): raise ValidationError({"detail": "O passageiro tem conflito de horário."})
                obj.status = Reserva.Status.ACEITA
            else: obj.status = Reserva.Status.RECUSADA
        obj.save(update_fields=["status"])
        ride = obj.carona
        if action_name == "aceitar" and ride.vagas_restantes == 0: ride.reservas.filter(status=Reserva.Status.PENDENTE).update(status=Reserva.Status.RECUSADA)
        return obj
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def aceitar(self, request, pk=None): return Response(self.get_serializer(self._act(request, self.get_object(), "aceitar")).data)
    @action(detail=True, methods=["post"])
    def recusar(self, request, pk=None): return Response(self.get_serializer(self._act(request, self.get_object(), "recusar")).data)
    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None): return Response(self.get_serializer(self._act(request, self.get_object(), "cancelar")).data)

class AvaliacaoViewSet(viewsets.ModelViewSet):
    serializer_class = AvaliacaoSerializer; permission_classes = [IsAuthenticated]; http_method_names = ["post", "head", "options"]
    def get_queryset(self): return Avaliacao.objects.none()
    def perform_create(self, serializer): serializer.save(autor=self.request.user)

class UsuarioViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UsuarioSerializer; permission_classes = [IsAuthenticated]
    search_fields = ["first_name", "email"]; ordering_fields = ["nota_media"]; filterset_fields = ["is_active"]
    def get_queryset(self):
        qs = User.objects.all().annotate(nota_media=Avg("avaliacoes_recebidas__nota"), caronas_oferecidas=Count("caronas", distinct=True))
        if self.action == "list": return qs if self.request.user.is_staff else qs.none()
        return qs
    def retrieve(self, request, *args, **kwargs):
        user = self.get_object(); reviews = user.avaliacoes_recebidas.select_related("autor", "carona").order_by("-id")[:5]
        return Response({"id": user.id, "nome": user.first_name.split()[0] if user.first_name else "Usuário", "nota_media": user.avaliacoes_recebidas.aggregate(media=Avg("nota"))["media"] or 0, "caronas_oferecidas": user.caronas.count(), "caronas_realizadas": user.caronas.filter(status=Carona.Status.REALIZADA).count(), "avaliacoes": [{"id": r.id, "nota": r.nota, "comentario": r.comentario, "autor_nome": r.autor.first_name.split()[0] if r.autor.first_name else "Usuário"} for r in reviews]})
    def get_permissions(self): return [SomenteAdmin()] if self.action in ["list", "bloquear", "desbloquear"] else [IsAuthenticated()]
    @action(detail=True, methods=["post"], permission_classes=[SomenteAdmin])
    def bloquear(self, request, pk=None):
        user = self.get_object()
        if user.is_superuser: raise ValidationError({"detail": "Não é possível bloquear outro administrador principal."})
        user.is_active = False; user.save(update_fields=["is_active"]); return Response({"id": user.id, "is_active": user.is_active})
    @action(detail=True, methods=["post"], permission_classes=[SomenteAdmin])
    def desbloquear(self, request, pk=None):
        user = self.get_object(); user.is_active = True; user.save(update_fields=["is_active"]); return Response({"id": user.id, "is_active": user.is_active})
