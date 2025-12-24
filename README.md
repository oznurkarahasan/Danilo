# Danilo Mutfak Asistanı ve Akıllı Tarif Yönetim Sistemi

Bu proje, modern mutfak ihtiyaçlarını karşılamak üzere geliştirilmiş kapsamlı bir backend sistemidir. Kullanıcıların tarif keşfi, malzeme yönetimi ve besin analizi gibi süreçlerini optimize etmek amacıyla tasarlanmıştır. OpenAI entegrasyonu ve RAG (Retrieval-Augmented Generation) teknolojisi sayesinde kullanıcılara eldeki malzemelerle yapılabilecek yemek önerileri sunar ve semantik arama özellikleri ile tariflere hızlı erişim sağlar.

## Kullanılan Teknolojiler

Aşağıdaki teknolojiler projenin temel yapısını oluşturmaktadır:

| Teknoloji                 | Kullanım Amacı                                           |
| :------------------------ | :------------------------------------------------------- |
| **Python 3.10+**          | Ana programlama dili                                     |
| **Django**                | Web çatısı ve uygulama mimarisi                          |
| **Django REST Framework** | REST API uçlarının geliştirilmesi                        |
| **OpenAI API**            | Akıllı tarif üretimi ve sohbet desteği                   |
| **FAISS**                 | Vektör tabanlı hızlı semantik arama (RAG)                |
| **SentenceTransformers**  | Metinleri vektör temsillerine (embedding) dönüştürme     |
| **SQLite**                | Verilerin yerel dosya sisteminde saklanması (Varsayılan) |
| **HuggingFace Datasets**  | Türkçe tarif veri setlerinin yönetimi                    |
| **Whisper API**           | Sesli komutların metne dönüştürülmesi                    |

## Öne Çıkan Özellikler

- **Akıllı Tarif Önerileri**: Kullanıcının elindeki malzemelere göre dinamik tarif üretimi.
- **RAG Entegrasyonu**: Türk mutfağına özel veri setleri üzerinde 200 kat daha hızlı semantik arama.
- **Envanter Takibi**: Malzeme stok yönetimi ve akıllı alışveriş listeleri.
- **Kişiselleştirme**: Kullanıcı alerjileri ve diyet kısıtlamalarına göre filtrelenmiş sonuçlar.
- **Besin Değeri Analizi**: Tariflerin kalorisi ve besin içeriklerinin otomatik hesaplanması.

## Kurulum Talimatları

### 1. Hazırlık ve Sanal Ortam

Projeyi çalıştırmadan önce sisteminizde Python 3.10 veya üzeri bir sürümün yüklü olduğundan emin olun.

```powershell
# Projeyi klonladıktan sonra ana dizine gidin
cd Danilo

# Sanal ortam oluşturun
python -m venv venv

# Sanal ortamı etkinleştirin
venv\Scripts\activate
```

### 2. Bağımlılıkların Yüklenmesi

Gerekli tüm kütüphaneleri `requirements.txt` dosyasından yükleyin.

```powershell
pip install -r requirements.txt
```

### 3. Veritabanı Yapılandırması (SQLite)

Proje varsayılan olarak SQLite kullanacak şekilde yapılandırılmıştır. Herhangi bir harici veritabanı sunucusu kurulumu gerekmez. Veritabanı dosyası (`db.sqlite3`) ilk migrasyon işleminden sonra otomatik olarak proje ana dizininde oluşturulacaktır.

### 4. Ortam Değişkenleri

`.env.example` dosyasını `.env` olarak kopyalayın ve gerekli API anahtarlarını (OpenAI) girin. SQLite kullanıldığı için veritabanı bağlantı bilgilerine gerek yoktur.

### 5. Veritabanı Göçleri ve Kullanıcı Oluşturma

Veritabanı tablolarını oluşturun ve bir yönetici hesabı tanımlayın:

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

### 6. RAG Verilerini Yükleme (AI Özellikleri İçin)

Projenin akıllı tarif arama özelliklerini kullanabilmek için başlangıç veri setini yükleyin:

```powershell
python manage.py load_turkish_recipes_rag --limit 1000
```

### 7. Sunucuyu Başlatma

Kurulum tamamlandı! Artık sunucuyu başlatarak uygulamayı kullanmaya başlayabilirsiniz:

```powershell
python manage.py runserver
```

## Önemli Çalıştırma Komutları

| Komut                                                    | Açıklama                                |
| :------------------------------------------------------- | :-------------------------------------- |
| `venv\Scripts\activate`                                  | Sanal ortamı etkinleştirir              |
| `python manage.py runserver`                             | Geliştirme sunucusunu başlatır          |
| `python manage.py load_turkish_recipes_rag`              | Türkçe tarif setini yükler ve indeksler |
| `python manage.py load_turkish_recipes_rag --limit 1000` | İlk 1000 tarifi vektör indeksine ekler  |
| `pip freeze > requirements.txt`                          | Güncel bağımlılık listesini kaydeder    |

## Proje Dosya Yapısı

- `core/`: Proje ana ayarları ve URL yapılandırması.
- `hiDanilo/`: Ana uygulama mantığı, modeller ve API uçları.
  - `services/`: AI, RAG ve veri işleme servisleri.
  - `management/commands/`: Özel yönetim komutları (veri yükleme vb.).
- `docs/`: Proje arayüz görselleri ve dokümantasyon materyalleri.
- `static/`: Statik dosyalar (CSS, JS, Görseller).
- `templates/`: HTML şablonları (varsa).

## Yapay Zeka Özelliklerini Deneyimleme

Sistem başlatıldıktan sonra API üzerinden veya arayüzden şu tür komutlar verilebilir:

- **Semantik Arama**: "İçinde patlıcan olan zeytinyağlı yemek tarifleri bul"
- **Malzemeye Göre Yemek**: "Elimde sadece yumurta, un ve süt var, ne yapabilirim?"
- **Kısıtlama Filtreleme**: "Glutensiz ve vegan akşam yemeği seçenekleri listele"
- **Adım Adım Pişirme**: "Karnıyarık tarifi için adım adım yönerge ver"

## Hatalar ve Çözümleri

- **Migration Hataları**: Eğer `migrate` komutu hata verirse, `db.sqlite3` dosyasının yazılabilir olduğundan ve `hiDanilo` klasöründeki migrasyon dosyalarının tutarlı olduğundan emin olun.
- **RAG Model Yükleme Hatası**: İnternet bağlantınızı kontrol edin; `sentence-transformers` ilk çalışmada modeli indirmek için bağlantıya ihtiyaç duyar.
- **Vektör İndeks Hatası**: Eğer arama sonuçları boş dönüyorsa `python manage.py load_turkish_recipes_rag` komutunu çalıştırarak verileri yüklediğinizden emin olun.
- **OpenAI Yetki Hatası**: `OPENAI_API_KEY` değerinin `.env` dosyasında doğru şekilde tanımlandığından emin olun.

## Örnek Arayüz Görüntüleri

Projenin sunduğu arayüzden bazı görünümler aşağıda sunulmuştur:

![Arayüz Genel Görünüm](docs/1.png)
![Tarif Detay Sayfası](docs/2.png)
![AI Sohbet Ekranı](docs/3.png)
![Yönetim Paneli](docs/4.png)
![Pizza Modülü](docs/pizza.png)
