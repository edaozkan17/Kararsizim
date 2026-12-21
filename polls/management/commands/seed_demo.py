import random

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F

from polls.models import Option, Poll, Vote

QUESTIONS = [
    ("Bugün sinemaya mı gitsem, restorana mı?", ["Sinema", "Restoran"]),
    ("Hafta sonu nereye kaçalım?", ["Deniz", "Dağ", "Şehir turu"]),
    ("Kahve mi çay mı?", ["Kahve", "Çay"]),
    ("Yeni telefon alayım mı bekleyeyim mi?", ["Alayım", "Bekleyeyim"]),
    ("Akşam yemeği için ne yapayım?", ["Makarna", "Pizza", "Salata", "Çorba"]),
    ("Hangi dizi izlenir?", ["Komedi", "Gerilim", "Belgesel", "Bilim kurgu", "Aşk"]),
    ("Sabah sporu mu akşam sporu mu?", ["Sabah", "Akşam"]),
    ("Kedi mi köpek mi?", ["Kedi", "Köpek", "İkisi de"]),
    ("Tatilde plan yapılsın mı?", ["Plan yap", "Akışına bırak"]),
    ("Kitap mı film mi?", ["Kitap", "Film"]),
    ("Yeni bir dil öğrenmeli miyim?", ["İspanyolca", "Almanca", "Japonca"]),
    ("Evden mi ofisten mi çalışmak?", ["Evden", "Ofisten", "Karma"]),
]


class Command(BaseCommand):
    help = "3 kullanıcı, 12 anket ve rastgele oylar üretir."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        users = []
        for name in ("demo_ayse", "demo_mert", "demo_zeynep"):
            user, created = User.objects.get_or_create(username=name, defaults={"email": f"{name}@example.com"})
            if created:
                user.set_password("demo-parola-123")
                user.save()
            users.append(user)

        for question, texts in QUESTIONS:
            if Poll.objects.filter(question=question).exists():
                continue
            poll = Poll.objects.create(question=question, author=random.choice(users))
            options = [Option.objects.create(poll=poll, text=t, position=i) for i, t in enumerate(texts)]
            voters = random.sample(users, k=random.randint(0, len(users)))
            for user in voters:
                self._vote(poll, random.choice(options), user, f"user-{user.pk}")
            for i in range(random.randint(0, 30)):
                self._vote(poll, random.choice(options), None, f"anon-{poll.pk}-{i}")

        self.stdout.write(self.style.SUCCESS(f"{User.objects.count()} kullanıcı, {Poll.objects.count()} anket, {Vote.objects.count()} oy."))

    @staticmethod
    def _vote(poll, option, user, voter_key):
        Vote.objects.create(poll=poll, option=option, user=user, voter_key=voter_key)
        Option.objects.filter(pk=option.pk).update(vote_count=F("vote_count") + 1)
        Poll.objects.filter(pk=poll.pk).update(total_votes=F("total_votes") + 1)
