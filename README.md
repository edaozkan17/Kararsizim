# Kararsızım

**Sen sor, kalabalık karar versin.** 2–5 seçenekli anket açıp kararsızlığını başkalarının oyuna bıraktığın küçük bir web uygulaması.

**Canlı:** https://kararsizim-ruby-seven.vercel.app

## Özellikler

- Kayıt olmadan oy verme; anket açmak için hesap gerekir.
- Oy vermeden önce sonuçlar gizli kalır. Anket sahibi ve kapanmış anketler için hep görünür.
- **Yeni**, **Popüler** (son 7 gün) ve **Kapananlar** sekmeleri.
- Kullanıcı profili, anket kapatma ve silme.
- JavaScript kapalıyken de oy verilebilir.
- Mobil uyumlu, klavyeyle kullanılabilir arayüz.

## Teknolojiler

Python 3.14 · Django 6.1 · PostgreSQL (Supabase; yerelde SQLite) · WhiteNoise · Vercel. Arayüz Django şablonları, düz CSS ve az miktarda JavaScript ile yazıldı; frontend framework'ü yok.

## Yerelde çalıştırma

Aşağıdaki komutlar Windows PowerShell içindir.

```powershell
git clone https://github.com/edaozkan17/Kararsizim.git
```

```powershell
cd Kararsizim
```

```powershell
py -3.14 -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
Copy-Item .env.example .env
```

`.env` içinde `DATABASE_URL` boş bırakılırsa SQLite kullanılır.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

İsteğe bağlı örnek veri (yalnızca geliştirme için; demo parolası repoda açık olduğundan canlı veritabanında çalıştırılmaz):

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Uygulama http://localhost:8000 adresinde açılır. Admin paneli için `manage.py createsuperuser` ile hesap oluşturulur.

## Testler

```powershell
.\.venv\Scripts\python.exe manage.py test
```

Testler `.env` ne olursa olsun yerel SQLite kullanır.

## Proje yapısı

| Klasör | İçerik |
|---|---|
| `config/` | Ayarlar ve ana URL'ler |
| `accounts/` | Kullanıcı modeli, kayıt, giriş, hız sınırları |
| `polls/` | Anket, seçenek ve oy modelleri; oylama ve listeleme |
| `templates/`, `static/` | Arayüz |
| `docs/` | [Şartname](docs/PROJECT.md) ve [deployment rehberi](docs/DEPLOY.md) |

## Güvenlik ve gizlilik

- E-posta adresleri başka kullanıcılara gösterilmez; ham IP adresi saklanmaz.
- Hatalı parola denemesi, anonim oy, kayıt ve günlük anket sayısı sınırlıdır.
- Canlıda HTTPS zorunlu ve çerezler güvenli. Supabase tablolarında RLS açıktır.

### Bilinen sınırlar

- IP adresini değiştiren biri hız sınırlarını aşıp fazladan oy verebilir.
- Aynı ağdaki kullanıcılar anonim oy ve kayıt sınırlarını paylaşır.
- E-posta doğrulaması ve parola sıfırlama yoktur; kayıt formu bir e-postanın kayıtlı olduğunu belli eder.

## Deployment

Vercel ve Supabase kurulumu [docs/DEPLOY.md](docs/DEPLOY.md) dosyasında anlatılır.
