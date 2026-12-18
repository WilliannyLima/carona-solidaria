from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

class User(AbstractUser):
    email = models.EmailField(unique=True)
    def __str__(self): return self.email

class Ponto(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    cidade = models.CharField(max_length=100)
    class Meta: ordering = ["cidade", "nome"]
    def __str__(self): return f"{self.nome} ({self.cidade})"

class Perfil(models.Model):
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    telefone = models.CharField(max_length=30)
    def __str__(self): return f"Perfil de {self.usuario}"

class Veiculo(models.Model):
    motorista = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="veiculos")
    modelo = models.CharField(max_length=50)
    placa = models.CharField(max_length=8)
    lugares = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(6)])
    foto = models.ImageField(upload_to="veiculos/", blank=True, null=True)
    def __str__(self): return f"{self.modelo} - {self.placa}"

class Carona(models.Model):
    class Status(models.TextChoices):
        ABERTA = "aberta", "Aberta"
        REALIZADA = "realizada", "Realizada"
        CANCELADA = "cancelada", "Cancelada"
    motorista = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="caronas")
    veiculo = models.ForeignKey(Veiculo, on_delete=models.PROTECT, related_name="caronas")
    origem = models.ForeignKey(Ponto, on_delete=models.PROTECT, related_name="partidas")
    destino = models.ForeignKey(Ponto, on_delete=models.PROTECT, related_name="chegadas")
    saida = models.DateTimeField()
    vagas = models.PositiveSmallIntegerField()
    contribuicao = models.DecimalField(max_digits=6, decimal_places=2, validators=[MinValueValidator(0)])
    observacoes = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ABERTA)
    @property
    def vagas_restantes(self): return max(0, self.vagas - self.reservas.filter(status=Reserva.Status.ACEITA).count())
    def __str__(self): return f"{self.origem} → {self.destino} ({self.saida:%d/%m/%Y %H:%M})"

class Reserva(models.Model):
    class Status(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        ACEITA = "aceita", "Aceita"
        RECUSADA = "recusada", "Recusada"
        CANCELADA = "cancelada", "Cancelada"
    passageiro = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reservas")
    carona = models.ForeignKey(Carona, on_delete=models.CASCADE, related_name="reservas")
    mensagem = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDENTE)
    criada_em = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-criada_em"]
        constraints = [models.UniqueConstraint(fields=["passageiro", "carona"], condition=models.Q(status__in=["pendente", "aceita"]), name="reserva_ativa_unica_por_carona")]
    def __str__(self): return f"{self.passageiro} — {self.carona} ({self.status})"

class Avaliacao(models.Model):
    carona = models.ForeignKey(Carona, on_delete=models.CASCADE, related_name="avaliacoes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avaliacoes_feitas")
    avaliado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="avaliacoes_recebidas")
    nota = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comentario = models.CharField(max_length=300, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["carona", "autor", "avaliado"], name="avaliacao_unica_por_participantes")]
    def __str__(self): return f"{self.nota} estrelas: {self.autor} → {self.avaliado}"
