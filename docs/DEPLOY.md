# Vercel'e deployment

Vercel, `manage.py` dosyasını bulup giriş noktasını `WSGI_APPLICATION` ayarından çıkarır ve `collectstatic` komutunu kendisi çalıştırır. Sarmalayıcı dosya ya da rewrite gerekmez. `vercel.json` yalnızca bölgeyi (`fra1`, veritabanıyla aynı: Frankfurt) ve `maxDuration` değerini belirler. Python sürümü `.python-version` dosyasındadır.

## 1. Ortam değişkenleri

Vercel'de **Project → Settings → Environment Variables** altında, *Production* için tanımlanır. Değerler repoya yazılmaz.

| Ad | Değer |
|---|---|
| `DJANGO_SECRET_KEY` | Yeni üretilen uzun rastgele değer |
| `VOTER_KEY_SALT` | Ayrı bir rastgele değer |
| `DATABASE_URL` | Supabase **Transaction pooler** adresi (port 6543) |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `.vercel.app` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<proje>.vercel.app` |

Rastgele değer üretmek için (iki anahtar için ayrı ayrı çalıştır):

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
```

`DJANGO_SECRET_KEY`, `VOTER_KEY_SALT` veya `DATABASE_URL` eksikse uygulama bilerek açılmaz.

## 2. Migration'lar

Vercel build sırasında migration çalıştırılmaz. Model değiştiğinde, deploy'dan önce yerelden **Session pooler** (port 5432) ile çalıştırılır. `.env` içinde `DATABASE_URL_DIRECT` dolu olmalı:

```powershell
$env:DATABASE_URL = ((Get-Content .env | Where-Object { $_ -like 'DATABASE_URL_DIRECT=*' }) -split '=', 2)[1]; .\.venv\Scripts\python.exe manage.py migrate; Remove-Item Env:DATABASE_URL
```

### Satır güvenliği (RLS)

Supabase, `public` şemasını kendi API'siyle dışarı açar. Django bu API'yi kullanmadığı için tüm tablolarda RLS açık ve hiç kural yok; `anon` ve `authenticated` rollerinin yetkisi de kaldırıldı. Django tabloların sahibi olarak bağlandığından etkilenmez.

Yeni bir model eklendiğinde, migration'dan sonra Supabase **SQL Editor**'de yeni tablo için de açılır (çoktan çoğa ara tabloları dahil):

```sql
alter table public.<tablo_adı> enable row level security;
```

## 3. Yayınlama

**GitHub üzerinden (önerilen):** vercel.com'da **Add New → Project** ile `edaozkan17/Kararsizim` reposu içe aktarılır ve 1. adımdaki değişkenler aynı ekranda girilir. Bundan sonra `main` dalına her push canlıya çıkar.

**CLI ile:**

```powershell
npx vercel
```

İlk çalıştırmada giriş yapılır ve proje oluşturulur. Bu komut bir önizleme deploy'u yapar. Canlıya almak için:

```powershell
npx vercel --prod
```

`.vercelignore`, `.env` dosyasının yüklenmesini engeller. Silinmemeli: CLI düz `.env` dosyasını varsayılan olarak yükler.

## 4. Canlıya çıkmadan önce

- `seed_demo` ile oluşan `demo_*` hesaplarının parolası repoda açıktır; silinmeli. Anketleri ve oyları da silinir.
- Veritabanı parolası bir yerde paylaşıldıysa Supabase'den yenilenmeli.
- Admin hesabı güçlü bir parolayla açılmalı (`.env` içindeki veritabanına karşı): `python manage.py createsuperuser`
- Canlıda `seed_demo` çalıştırılmamalı.

## 5. Yayın sonrası kontrol

- Ana sayfa açılıyor, CSS ve JS 404 vermiyor.
- Kayıt, anket açma ve oy verme çalışıyor.
- Olmayan bir adres özel 404 sayfasını gösteriyor.
