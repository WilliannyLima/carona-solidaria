import json
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Avaliacao, Carona, Perfil, Ponto, Reserva, Veiculo

User = get_user_model()

class CaronaApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.driver = User.objects.create_user(username="motorista@example.com", email="motorista@example.com", first_name="Ana Silva", password="senha-segura-123")
        self.passenger = User.objects.create_user(username="passageiro@example.com", email="passageiro@example.com", first_name="Caio Lima", password="senha-segura-123")
        self.other_driver = User.objects.create_user(username="outro-motorista@example.com", email="outro-motorista@example.com", first_name="Bia Costa", password="senha-segura-123")
        self.other_passenger = User.objects.create_user(username="outro-passageiro@example.com", email="outro-passageiro@example.com", first_name="Davi Rocha", password="senha-segura-123")
        self.admin = User.objects.create_superuser(username="admin@example.com", email="admin@example.com", password="senha-segura-123")
        for user, phone in [(self.driver, "84911111111"), (self.passenger, "84922222222"), (self.other_driver, "84933333333"), (self.other_passenger, "84944444444"), (self.admin, "84955555555")]:
            Perfil.objects.create(usuario=user, telefone=phone)
        self.a = Ponto.objects.create(nome="Campus", cidade="Natal")
        self.b = Ponto.objects.create(nome="Centro", cidade="Natal")
        self.car = Veiculo.objects.create(motorista=self.driver, modelo="Hatch", placa="ABC1234", lugares=2)
        self.ride = Carona.objects.create(motorista=self.driver, veiculo=self.car, origem=self.a, destino=self.b, saida=timezone.now()+timedelta(days=2), vagas=1, contribuicao=0)
        self.other_car = Veiculo.objects.create(motorista=self.other_driver, modelo="Sedã", placa="XYZ9876", lugares=2)
        self.other_ride = Carona.objects.create(motorista=self.other_driver, veiculo=self.other_car, origem=self.b, destino=self.a, saida=timezone.now()+timedelta(days=3), vagas=1, contribuicao=0)
    def auth(self, user): self.client.force_authenticate(user)
    def test_registration_email_and_password(self):
        response = self.client.post("/api/auth/cadastro/", {"nome":"Joana", "email":"joana@example.com", "senha":"senha-forte-123!", "telefone":"999999999"}, format="json")
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="joana@example.com")
        self.assertEqual(user.first_name, "Joana")
        self.assertFalse(user.is_staff)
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
    def test_passenger_only_lists_own_reservations_and_cannot_retrieve_others(self):
        own = Reserva.objects.create(carona=self.ride, passageiro=self.passenger)
        other = Reserva.objects.create(carona=self.ride, passageiro=self.other_passenger)
        self.auth(self.passenger)
        response = self.client.get("/api/reservas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [own.id])
        self.assertEqual(self.client.get(f"/api/reservas/{other.id}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/caronas/{self.ride.id}/reservas/").status_code, 404)
    def test_driver_only_lists_reservations_for_own_rides(self):
        own = Reserva.objects.create(carona=self.ride, passageiro=self.passenger)
        other = Reserva.objects.create(carona=self.other_ride, passageiro=self.other_passenger)
        self.auth(self.driver)
        response = self.client.get("/api/reservas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [own.id])
        self.assertEqual(self.client.get(f"/api/reservas/{other.id}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/caronas/{self.other_ride.id}/reservas/").status_code, 404)
    def test_reservation_contact_is_hidden_from_passenger_but_available_to_ride_driver(self):
        reservation = Reserva.objects.create(carona=self.ride, passageiro=self.other_passenger)
        self.auth(self.passenger)
        passenger_response = self.client.get(f"/api/reservas/{reservation.id}/")
        self.assertEqual(passenger_response.status_code, 404)
        own_reservation = Reserva.objects.create(carona=self.other_ride, passageiro=self.passenger)
        own_response = self.client.get(f"/api/reservas/{own_reservation.id}/")
        self.assertEqual(own_response.status_code, 200)
        self.assertNotIn("telefone", own_response.data)
        self.assertNotIn("telefone", own_response.data["passageiro_dados"])
        self.auth(self.driver)
        driver_response = self.client.get(f"/api/reservas/{reservation.id}/")
        self.assertEqual(driver_response.status_code, 200)
        self.assertEqual(driver_response.data["telefone"], "84944444444")
        self.assertEqual(driver_response.data["passageiro_dados"]["telefone"], "84944444444")
    def test_admin_can_list_reservations_across_drivers(self):
        first = Reserva.objects.create(carona=self.ride, passageiro=self.passenger)
        second = Reserva.objects.create(carona=self.other_ride, passageiro=self.other_passenger)
        self.auth(self.admin)
        response = self.client.get("/api/reservas/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item["id"] for item in response.data["results"]}, {first.id, second.id})
        users = self.client.get("/api/usuarios/")
        self.assertEqual(users.status_code, 200)
        self.assertIn("email", users.data["results"][0])
        self.assertIn("is_staff", users.data["results"][0])
    def test_public_ride_hides_private_contact(self):
        response = self.client.get(f"/api/caronas/{self.ride.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["motorista_dados"]["nome"], "Ana")
        self.assertEqual(response.data["motorista_dados"]["telefone"], "")
        self.assertIsNone(response.data["veiculo_dados"]["placa"])
    def test_public_user_profile_excludes_private_and_admin_fields(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Avaliacao.objects.create(carona=self.ride, autor=self.passenger, avaliado=self.driver, nota=5, comentario="Boa viagem")
        self.auth(self.passenger)
        response = self.client.get(f"/api/usuarios/{self.driver.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data), {"id", "nome", "nota_media", "caronas_oferecidas", "caronas_realizadas", "avaliacoes"})
        for private_field in ["email", "is_staff", "is_active", "telefone", "password", "user_permissions", "groups"]:
            self.assertNotIn(private_field, response.data)
        self.assertEqual(response.data["nome"], "Ana")
        self.assertEqual(set(response.data["avaliacoes"][0]), {"id", "nota", "comentario", "autor_nome"})
    def test_own_profile_remains_readable_and_editable(self):
        self.auth(self.passenger)
        profile = self.client.get("/api/auth/eu/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["email"], self.passenger.email)
        self.assertEqual(profile.data["telefone"], "84922222222")
        updated = self.client.patch("/api/auth/eu/", {"nome": "Caio Atualizado"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["nome"], "Caio Atualizado")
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
    def test_driver_can_review_accepted_passenger_after_completed_ride(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        self.auth(self.driver)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.passenger.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Avaliacao.objects.get(pk=response.data["id"]).avaliado, self.passenger)
    def test_driver_cannot_review_passenger_without_accepted_reservation(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        self.auth(self.driver)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.passenger.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 400)
    def test_passenger_cannot_review_another_passenger(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        Reserva.objects.create(carona=self.ride, passageiro=self.other_passenger, status=Reserva.Status.ACEITA)
        self.auth(self.passenger)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.other_passenger.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 400)
    def test_passenger_cannot_review_driver_from_another_ride(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        self.auth(self.passenger)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.other_driver.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 400)
    def test_user_cannot_review_themselves(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        self.auth(self.driver)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.driver.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("avaliado", response.data)
    def test_forged_review_author_is_replaced_with_request_user(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        self.auth(self.passenger)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.driver.pk,"autor":self.other_passenger.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 201)
        review = Avaliacao.objects.get(pk=response.data["id"])
        self.assertEqual(review.autor, self.passenger)
    def test_review_creation_requires_authentication(self):
        self.ride.status = Carona.Status.REALIZADA
        self.ride.save(update_fields=["status"])
        Reserva.objects.create(carona=self.ride, passageiro=self.passenger, status=Reserva.Status.ACEITA)
        response = self.client.post("/api/avaliacoes/", {"carona":self.ride.pk,"avaliado":self.driver.pk,"nota":5}, format="json")
        self.assertEqual(response.status_code, 401)
    def test_reviews_cannot_be_updated_or_deleted(self):
        self.auth(self.passenger)
        review_url = "/api/avaliacoes/1/"
        for method in (self.client.put, self.client.patch, self.client.delete):
            with self.subTest(method=method.__name__):
                response = method(review_url, {"nota":1}, format="json") if method != self.client.delete else method(review_url)
                self.assertEqual(response.status_code, 405)

class RootRedirectTests(TestCase):
    def test_root_redirects_to_swagger_docs(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("swagger-ui"))

        docs_response = self.client.get(response["Location"])
        self.assertEqual(docs_response.status_code, 200)
        self.assertContains(docs_response, 'id="swagger-ui"')
        self.assertContains(docs_response, 'url: "/api/schema/"')
        self.assertContains(docs_response, "Carona Solidária - API")

    def test_schema_and_redoc_are_available(self):
        schema = self.client.get("/api/schema/?format=json")
        self.assertEqual(schema.status_code, 200)
        self.assertEqual(json.loads(schema.content)["info"]["title"], "Carona Solidária - API")

        redoc = self.client.get("/api/redoc/")
        self.assertEqual(redoc.status_code, 200)
        self.assertContains(redoc, "Carona Solidária - API")
