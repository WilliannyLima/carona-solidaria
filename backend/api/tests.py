from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Carona, Ponto, Reserva, Veiculo

User = get_user_model()

class CaronaApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.driver = User.objects.create_user(username="motorista@example.com", email="motorista@example.com", first_name="Ana Silva", password="senha-segura-123")
        self.passenger = User.objects.create_user(username="passageiro@example.com", email="passageiro@example.com", first_name="Caio Lima", password="senha-segura-123")
        self.admin = User.objects.create_superuser(username="admin@example.com", email="admin@example.com", password="senha-segura-123")
        self.a = Ponto.objects.create(nome="Campus", cidade="Natal")
        self.b = Ponto.objects.create(nome="Centro", cidade="Natal")
        self.car = Veiculo.objects.create(motorista=self.driver, modelo="Hatch", placa="ABC1234", lugares=2)
        self.ride = Carona.objects.create(motorista=self.driver, veiculo=self.car, origem=self.a, destino=self.b, saida=timezone.now()+timedelta(days=2), vagas=1, contribuicao=0)
    def auth(self, user): self.client.force_authenticate(user)
    def test_registration_email_and_password(self):
        response = self.client.post("/api/auth/cadastro/", {"nome":"Joana", "email":"joana@example.com", "senha":"senha-forte-123!", "telefone":"999999999"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertFalse(User.objects.get(email="joana@example.com").is_staff)
    def test_only_owner_edits_vehicle_and_carona(self):
        self.auth(self.passenger)
        self.assertEqual(self.client.patch(f"/api/veiculos/{self.car.pk}/", {"modelo":"Outro"}, format="json").status_code, 404)
        self.assertEqual(self.client.patch(f"/api/caronas/{self.ride.pk}/", {"observacoes":"hack"}, format="json").status_code, 403)
    def test_reservation_and_driver_decision(self):
        self.auth(self.passenger)
        created = self.client.post("/api/reservas/", {"carona":self.ride.pk}, format="json")
        self.assertEqual(created.status_code, 201)
        self.auth(self.driver)
        accepted = self.client.post(f"/api/reservas/{created.data['id']}/aceitar/", {}, format="json")
        self.assertEqual(accepted.status_code, 200)
        self.ride.refresh_from_db()
        self.assertEqual(self.ride.vagas_restantes, 0)
    def test_public_ride_hides_private_contact(self):
        response = self.client.get(f"/api/caronas/{self.ride.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["motorista_dados"]["nome"], "Ana")
        self.assertEqual(response.data["motorista_dados"]["telefone"], "")
        self.assertIsNone(response.data["veiculo_dados"]["placa"])
    def test_admin_can_manage_points_and_block_user(self):
        self.auth(self.passenger)
        self.assertEqual(self.client.post("/api/pontos/", {"nome":"Praça", "cidade":"Natal"}, format="json").status_code, 403)
        self.auth(self.admin)
        self.assertEqual(self.client.post(f"/api/usuarios/{self.passenger.pk}/bloquear/", {}, format="json").status_code, 200)
        self.passenger.refresh_from_db()
        self.assertFalse(self.passenger.is_active)
        login = self.client.post("/api/auth/login/", {"username":self.passenger.email, "password":"senha-segura-123"}, format="json")
        self.assertEqual(login.status_code, 401)
    def test_cancel_carona_cancels_active_reservations(self):
        pending = Reserva.objects.create(carona=self.ride, passageiro=self.passenger)
        self.auth(self.driver)
        response = self.client.post(f"/api/caronas/{self.ride.pk}/cancelar/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        pending.refresh_from_db(); self.ride.refresh_from_db()
        self.assertEqual(pending.status, Reserva.Status.CANCELADA)
        self.assertEqual(self.ride.status, Carona.Status.CANCELADA)
    def test_reservation_rejects_time_conflict(self):
        other = Carona.objects.create(motorista=self.driver, veiculo=self.car, origem=self.a, destino=self.b, saida=self.ride.saida+timedelta(minutes=30), vagas=1, contribuicao=0)
        Reserva.objects.create(carona=other, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        self.auth(self.passenger)
        response = self.client.post("/api/reservas/", {"carona":self.ride.pk}, format="json")
        self.assertEqual(response.status_code, 400)
    def test_realize_and_review_only_after_trip(self):
        self.auth(self.driver)
        before = self.client.post(f"/api/caronas/{self.ride.pk}/realizar/", {}, format="json")
        self.assertEqual(before.status_code, 400)
        self.ride.saida = timezone.now()-timedelta(minutes=1); self.ride.save(update_fields=["saida"])
        done = self.client.post(f"/api/caronas/{self.ride.pk}/realizar/", {}, format="json")
        self.assertEqual(done.status_code, 200)
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        self.auth(self.passenger)
        reviewed = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.driver.pk,"nota":5,"comentario":"Boa viagem"}, format="json")
        self.assertEqual(reviewed.status_code, 201)
        duplicate = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.driver.pk,"nota":5}, format="json")
        self.assertEqual(duplicate.status_code, 400)
