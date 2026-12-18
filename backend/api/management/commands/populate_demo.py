from datetime import timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from api.models import Avaliacao, Carona, Perfil, Ponto, Reserva, User, Veiculo

class Command(BaseCommand):
    help = "Cria dados locais de demonstração para o Carona Solidária."
    def handle(self, *args, **options):
        points = [
            ("IFRN SPP", "São Paulo do Potengi"), ("Centro", "São Paulo do Potengi"),
            ("Midway", "Natal"), ("Campus Central", "Natal"),
            ("Praça da Matriz", "Parnamirim"), ("Terminal", "Parnamirim"),
        ]
        places = [Ponto.objects.get_or_create(nome=name, defaults={"cidade": city})[0] for name, city in points]
        people = []
        for idx, name in enumerate(["Ana Motorista", "Caio Passageiro", "Bia Costa", "Davi Lima", "Eva Rocha"], 1):
            email = f"demo{idx}@carona.local"
            user, _ = User.objects.get_or_create(username=email, defaults={"email": email, "first_name": name})
            user.set_password("CaronaDemo2026!"); user.save()
            Perfil.objects.update_or_create(usuario=user, defaults={"telefone": f"(84) 90000-000{idx}"})
            people.append(user)
        admin, _ = User.objects.get_or_create(username="admin@carona.local", defaults={"email":"admin@carona.local", "first_name":"Administração", "is_staff":True, "is_superuser":True})
        admin.is_staff = admin.is_superuser = True; admin.set_password("CaronaDemo2026!"); admin.save()
        cars = [Veiculo.objects.get_or_create(motorista=u, placa=f"ABC12{idx:02d}", defaults={"modelo":f"Veículo {idx}", "lugares":3})[0] for idx, u in enumerate(people, 1)]
        future = timezone.now() + timedelta(days=2)
        ride, _ = Carona.objects.get_or_create(motorista=people[0], veiculo=cars[0], origem=places[0], destino=places[2], saida=future, defaults={"vagas":2,"contribuicao":Decimal("8.00"),"observacoes":"Saída pontual."})
        full, _ = Carona.objects.get_or_create(motorista=people[2], veiculo=cars[2], origem=places[4], destino=places[3], saida=future+timedelta(hours=4), defaults={"vagas":1,"contribuicao":Decimal("0.00"),"observacoes":"Carona lotada."})
        reservation, _ = Reserva.objects.get_or_create(carona=ride, passageiro=people[1], defaults={"status":Reserva.Status.ACEITA})
        if reservation.status != Reserva.Status.ACEITA:
            reservation.status=Reserva.Status.ACEITA; reservation.save(update_fields=["status"])
        Reserva.objects.get_or_create(carona=ride, passageiro=people[3], defaults={"status":Reserva.Status.PENDENTE,"mensagem":"Ainda há uma vaga?"})
        Reserva.objects.get_or_create(carona=ride, passageiro=people[4], defaults={"status":Reserva.Status.RECUSADA,"mensagem":""})
        Reserva.objects.get_or_create(carona=full, passageiro=people[3], defaults={"status":Reserva.Status.ACEITA})
        past, _ = Carona.objects.get_or_create(motorista=people[0], veiculo=cars[0], origem=places[2], destino=places[0], saida=timezone.now()-timedelta(days=2), defaults={"vagas":2,"contribuicao":Decimal("6.00"),"status":Carona.Status.REALIZADA})
        Reserva.objects.get_or_create(carona=past, passageiro=people[1], defaults={"status":Reserva.Status.ACEITA})
        Avaliacao.objects.get_or_create(carona=past, autor=people[1], avaliado=people[0], defaults={"nota":5,"comentario":"Viagem tranquila."})
        Avaliacao.objects.get_or_create(carona=past, autor=people[0], avaliado=people[1], defaults={"nota":5,"comentario":"Pontual."})
        cancelled, _ = Carona.objects.get_or_create(motorista=people[2], veiculo=cars[2], origem=places[3], destino=places[4], saida=timezone.now()+timedelta(days=4), defaults={"vagas":2,"contribuicao":Decimal("0.00"),"status":Carona.Status.CANCELADA})
        Reserva.objects.get_or_create(carona=cancelled, passageiro=people[4], defaults={"status":Reserva.Status.CANCELADA})
        self.stdout.write(self.style.SUCCESS("Dados de demonstração preparados. Credenciais locais: demo1@carona.local / admin@carona.local com senha CaronaDemo2026!"))
