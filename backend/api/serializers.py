from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Avg
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import Avaliacao, Carona, Perfil, Ponto, Reserva, Veiculo

User = get_user_model()

class CadastroSerializer(serializers.Serializer):
    nome = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    senha = serializers.CharField(write_only=True)
    telefone = serializers.CharField(max_length=30)
    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists(): raise serializers.ValidationError("Este e-mail já está cadastrado.")
        return value
    def validate(self, attrs):
        user = User(username=attrs["email"], email=attrs["email"], first_name=attrs["nome"])
        try: validate_password(attrs["senha"], user)
        except DjangoValidationError as exc: raise serializers.ValidationError({"senha": exc.messages}) from exc
        return attrs
    def create(self, data):
        user = User.objects.create_user(username=data["email"], email=data["email"], first_name=data["nome"], password=data["senha"], is_staff=False, is_superuser=False)
        Perfil.objects.create(usuario=user, telefone=data["telefone"])
        return user
    def to_representation(self, instance):
        return {"nome": instance.first_name, "email": instance.email, "telefone": instance.perfil.telefone}

class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        email = attrs.get(self.username_field, "").strip().lower()
        usernames = list(User.objects.filter(email__iexact=email).values_list("username", flat=True)[:2])
        if len(usernames) != 1:
            raise AuthenticationFailed(self.error_messages["no_active_account"], "no_active_account")
        attrs[self.username_field] = usernames[0]
        return super().validate(attrs)

class UsuarioSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source="first_name", required=False)
    telefone = serializers.CharField(source="perfil.telefone", required=False)
    nota_media = serializers.FloatField(read_only=True, required=False)
    caronas_oferecidas = serializers.IntegerField(read_only=True, required=False)
    class Meta:
        model = User
        fields = ["id", "nome", "email", "is_staff", "telefone", "is_active", "nota_media", "caronas_oferecidas"]
        read_only_fields = ["id", "email", "is_staff", "is_active"]
    def update(self, instance, validated_data):
        profile = validated_data.pop("perfil", {})
        instance = super().update(instance, validated_data)
        if "telefone" in profile: Perfil.objects.update_or_create(usuario=instance, defaults={"telefone": profile["telefone"]})
        return instance

class AvaliacaoPublicaSerializer(serializers.ModelSerializer):
    autor_nome = serializers.SerializerMethodField()
    class Meta:
        model = Avaliacao
        fields = ["id", "nota", "comentario", "autor_nome"]
    def get_autor_nome(self, obj):
        return obj.autor.first_name.split()[0] if obj.autor.first_name else "Usuário"

class PerfilPublicoUsuarioSerializer(serializers.ModelSerializer):
    nome = serializers.SerializerMethodField()
    nota_media = serializers.SerializerMethodField()
    caronas_oferecidas = serializers.IntegerField(read_only=True)
    caronas_realizadas = serializers.SerializerMethodField()
    avaliacoes = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ["id", "nome", "nota_media", "caronas_oferecidas", "caronas_realizadas", "avaliacoes"]
    def get_nome(self, obj):
        return obj.first_name.split()[0] if obj.first_name else "Usuário"
    def get_nota_media(self, obj):
        return obj.avaliacoes_recebidas.aggregate(media=Avg("nota"))["media"] or 0
    def get_caronas_realizadas(self, obj):
        return obj.caronas.filter(status=Carona.Status.REALIZADA).count()
    def get_avaliacoes(self, obj):
        reviews = obj.avaliacoes_recebidas.select_related("autor").order_by("-id")[:5]
        return AvaliacaoPublicaSerializer(reviews, many=True, context=self.context).data

class AlterarSenhaSerializer(serializers.Serializer):
    senha_atual = serializers.CharField(write_only=True)
    nova_senha = serializers.CharField(write_only=True)
    def validate_senha_atual(self, value):
        if not self.context["request"].user.check_password(value): raise serializers.ValidationError("Senha atual incorreta.")
        return value
    def validate_nova_senha(self, value):
        try: validate_password(value, self.context["request"].user)
        except DjangoValidationError as exc: raise serializers.ValidationError(exc.messages) from exc
        return value
    def save(self):
        user = self.context["request"].user
        user.set_password(self.validated_data["nova_senha"])
        user.save(update_fields=["password"])

class PontoSerializer(serializers.ModelSerializer):
    class Meta: model = Ponto; fields = ["id", "nome", "cidade"]

class VeiculoSerializer(serializers.ModelSerializer):
    foto = serializers.ImageField(required=False, allow_null=True)
    class Meta:
        model = Veiculo
        fields = ["id", "motorista", "modelo", "placa", "lugares", "foto"]
        read_only_fields = ["id", "motorista"]

class PontoResumoSerializer(serializers.ModelSerializer):
    class Meta: model = Ponto; fields = ["id", "nome", "cidade"]

class VeiculoResumoSerializer(serializers.ModelSerializer):
    class Meta: model = Veiculo; fields = ["id", "modelo", "placa", "lugares", "foto"]

class CaronaSerializer(serializers.ModelSerializer):
    vagas_restantes = serializers.IntegerField(read_only=True)
    origem_dados = PontoResumoSerializer(source="origem", read_only=True)
    destino_dados = PontoResumoSerializer(source="destino", read_only=True)
    veiculo_dados = serializers.SerializerMethodField()
    motorista_dados = serializers.SerializerMethodField()
    motorista_nome = serializers.SerializerMethodField()
    nota_media = serializers.SerializerMethodField()
    class Meta:
        model = Carona
        fields = ["id", "motorista", "veiculo", "origem", "destino", "saida", "vagas", "vagas_restantes", "contribuicao", "observacoes", "status", "origem_dados", "destino_dados", "veiculo_dados", "motorista_dados", "motorista_nome", "nota_media"]
        read_only_fields = ["id", "motorista", "status", "vagas_restantes"]
    def validate(self, attrs):
        req = self.context["request"]
        if self.instance:
            forbidden = set(attrs) - {"observacoes", "contribuicao", "vagas"}
            if forbidden: raise serializers.ValidationError({key: "Este campo não pode ser alterado após a publicação." for key in forbidden})
        vehicle = attrs.get("veiculo", getattr(self.instance, "veiculo", None))
        origin = attrs.get("origem", getattr(self.instance, "origem", None))
        dest = attrs.get("destino", getattr(self.instance, "destino", None))
        leave = attrs.get("saida", getattr(self.instance, "saida", None))
        seats = attrs.get("vagas", getattr(self.instance, "vagas", None))
        if vehicle and vehicle.motorista_id != req.user.id: raise serializers.ValidationError({"veiculo": "Selecione um veículo seu."})
        if origin and dest and origin == dest: raise serializers.ValidationError({"destino": "Origem e destino devem ser diferentes."})
        if leave and (leave <= timezone.now() or leave > timezone.now() + timedelta(days=30)): raise serializers.ValidationError({"saida": "A saída deve ocorrer no futuro, dentro dos próximos 30 dias."})
        if vehicle and seats is not None and (seats < 1 or seats > vehicle.lugares): raise serializers.ValidationError({"vagas": "As vagas devem respeitar a capacidade do veículo."})
        if self.instance and seats is not None and seats < self.instance.vagas - self.instance.vagas_restantes: raise serializers.ValidationError({"vagas": "Não pode ser menor que as reservas aceitas."})
        if self.instance and self.instance.status != Carona.Status.ABERTA: raise serializers.ValidationError({"detail": "Somente caronas abertas podem ser editadas."})
        return attrs
    def _accepted(self, obj):
        user = self.context["request"].user
        return bool(user.is_authenticated and obj.reservas.filter(passageiro=user, status=Reserva.Status.ACEITA).exists())
    def get_veiculo_dados(self, obj):
        data = VeiculoResumoSerializer(obj.veiculo, context=self.context).data
        if not self._accepted(obj): data = {**data, "placa": None}
        return data
    def get_motorista_dados(self, obj):
        private = self._accepted(obj) or (self.context["request"].user.is_authenticated and self.context["request"].user == obj.motorista)
        return {"id": obj.motorista_id, "nome": obj.motorista.get_full_name() if private else (obj.motorista.first_name.split()[0] if obj.motorista.first_name else "Motorista"), "telefone": getattr(getattr(obj.motorista, "perfil", None), "telefone", "") if private else ""}
    def get_motorista_nome(self, obj): return obj.motorista.first_name.split()[0] if obj.motorista.first_name else "Motorista"
    def get_nota_media(self, obj): return obj.motorista.avaliacoes_recebidas.aggregate(media=Avg("nota"))["media"] or 0

class PassageiroResumoSerializer(serializers.ModelSerializer):
    nome = serializers.CharField(source="first_name", read_only=True)
    nota_media = serializers.SerializerMethodField()
    telefone = serializers.SerializerMethodField()
    class Meta: model = User; fields = ["id", "nome", "nota_media", "telefone"]
    def get_nota_media(self, obj): return obj.avaliacoes_recebidas.aggregate(media=Avg("nota"))["media"] or 0
    def get_telefone(self, obj): return getattr(getattr(obj, "perfil", None), "telefone", "")

class ReservaSerializer(serializers.ModelSerializer):
    passageiro_nome = serializers.CharField(source="passageiro.first_name", read_only=True)
    passageiro_dados = PassageiroResumoSerializer(source="passageiro", read_only=True)
    nota_media = serializers.SerializerMethodField()
    telefone = serializers.SerializerMethodField()
    carona_dados = CaronaSerializer(source="carona", read_only=True)
    carona = serializers.PrimaryKeyRelatedField(queryset=Carona.objects.all(), required=False)
    class Meta:
        model = Reserva
        fields = ["id", "passageiro", "passageiro_nome", "passageiro_dados", "nota_media", "telefone", "carona", "carona_dados", "mensagem", "status", "criada_em"]
        read_only_fields = ["id", "passageiro", "status", "criada_em"]
    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and not request.user.is_staff and instance.carona.motorista_id != request.user.id:
            data.pop("telefone", None)
            if isinstance(data.get("passageiro_dados"), dict):
                data["passageiro_dados"].pop("telefone", None)
        return data
    def validate(self, attrs):
        ride = attrs.get("carona")
        if not ride: return attrs
        user = self.context["request"].user
        if ride.motorista_id == user.id: raise serializers.ValidationError({"carona": "Você não pode reservar sua própria carona."})
        if ride.status != Carona.Status.ABERTA or ride.saida <= timezone.now(): raise serializers.ValidationError({"carona": "Esta carona não está disponível."})
        if ride.vagas_restantes < 1: raise serializers.ValidationError({"carona": "Esta carona está lotada."})
        if Reserva.objects.filter(carona=ride, passageiro=user, status__in=["pendente", "aceita"]).exists(): raise serializers.ValidationError({"carona": "Você já tem um pedido ativo para esta carona."})
        return attrs
    def get_telefone(self, obj): return getattr(getattr(obj.passageiro, "perfil", None), "telefone", "")
    def get_nota_media(self, obj): return obj.passageiro.avaliacoes_recebidas.aggregate(media=Avg("nota"))["media"] or 0

class AvaliacaoSerializer(serializers.ModelSerializer):
    autor = serializers.PrimaryKeyRelatedField(read_only=True)
    class Meta:
        model = Avaliacao
        fields = ["id", "carona", "autor", "avaliado", "nota", "comentario"]
        read_only_fields = ["id", "autor"]
    def validate(self, attrs):
        ride, target, user = attrs["carona"], attrs["avaliado"], self.context["request"].user
        if user == target: raise serializers.ValidationError({"avaliado": "Você não pode avaliar a si mesmo."})
        if ride.status != Carona.Status.REALIZADA: raise serializers.ValidationError({"carona": "A carona ainda não foi realizada."})
        if user == ride.motorista:
            if not ride.reservas.filter(passageiro=target, status=Reserva.Status.ACEITA).exists(): raise serializers.ValidationError({"avaliado": "Avalie apenas passageiros aceitos nesta carona."})
        elif target != ride.motorista or not ride.reservas.filter(passageiro=user, status=Reserva.Status.ACEITA).exists(): raise serializers.ValidationError({"avaliado": "Você não participou desta carona."})
        if Avaliacao.objects.filter(carona=ride, autor=user, avaliado=target).exists(): raise serializers.ValidationError("Esta pessoa já foi avaliada.")
        return attrs
