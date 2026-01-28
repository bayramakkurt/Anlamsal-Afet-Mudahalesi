# 🚨 Anlamsal Afet Müdahalesi

[![Python 3.10](https://img.shields.io/badge/python-3.10-blue.svg)](https://www.python.org/downloads/)
[![Transformers](https://img.shields.io/badge/🤗-Transformers-orange)](https://huggingface.co/transformers/)

Deprem gibi afet durumlarında sosyal medya üzerinden gelen yardım çağrılarını **NLP (Doğal Dil İşleme)** teknikleri ile otomatik analiz eden, kritik bilgileri çıkaran ve koordinasyon süreçlerini hızlandıran bir yapay zeka sistemi.


---

## 📋 İçindekiler

- [Özellikler](#-özellikler)
- [Demo](#-demo)
- [Sistem Mimarisi](#-sistem-mimarisi)
- [Proje Yapısı](#-proje-yapısı)
- [Teknolojiler](#-teknolojiler)

---

## ✨ Özellikler

### 🤖 Yapay Zeka Modelleri
- **Tweet Sınıflandırma:** BERTurk ile yardım tweetlerini otomatik filtreleme (%92+ F1-score)
- **NER (Varlık Tanıma):** Konum, telefon, kişi adı ve ihtiyaçları çıkarma (%95+ doğruluk)

### 📱 Telegram Bot Entegrasyonu
- Gerçek zamanlı tweet izleme
- Otomatik analiz ve filtreleme
- Windows ortamı için optimize edilmiş

### 🌐 Web Arayüzü
- Canlı tweet akışı ve analiz sonuçları
- İnteraktif Türkiye haritası (il bazlı yoğunluk)
- Kaynak yönetimi ve eşleştirme sistemi
- Zaman serisi grafikleri ve istatistikler

### 🗄️ Graf Veritabanı (Neo4j)
- Tweet-lokasyon-kaynak ilişkileri
- Hızlı sorgulama ve eşleştirme

---

## 🎥 Demo

### Web Arayüzü
![Web Dashboard](docs/images/ana-ekran.png)
<!-- Web arayüzü ana ekranı -->

### Yardım Eşleştirme Örneği
![Help Matching](docs/images/yardim-ekran.png)
<!-- Entity extraction görseli -->

### Harita Görselleştirmesi
![Turkey Map](docs/images/map-ekran.png)
<!-- İnteraktif harita -->

---

## 🏗️ Sistem Mimarisi

```
┌─────────────────┐
│  Telegram Bot   │
│   (Veri Kaynağı) │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────┐
│     Ön İşleme (Preprocessing)       │
│  • URL, mention, hashtag temizleme  │
│  • Normalleştirme                   │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│   Sınıflandırma (BERTurk)           │
│  • Yardım talebi mi? (Binary)       │
│  • Güven skoru                      │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│     NER (Entity Extraction)         │
│  • İL, İLÇE, ADRES                  │
│  • TELEFON, KİŞİ_ADI                │
│  • İHTİYAÇ (Gıda, Barınma, Tıbbi)   │
└────────┬────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│   Flask API + Neo4j + Frontend     │
│  • Gerçek zamanlı görselleştirme    │
│  • Kaynak eşleştirme                │
└─────────────────────────────────────┘
```

---

## 📁 Proje Yapısı

```
NLP-Tweet-Preprocess/
├── 📄 telegram_bot.py              # Telegram bot entegrasyonu
├── 📄 tweet_analyzer.py            # Ana analiz modülü
├── 📄 tweet_classification.py      # Sınıflandırma modeli eğitimi
├── 📄 train_ner_model.py           # NER modeli eğitimi
├── 📄 regex_extractors.py          # REGEX il/telefon çıkarımı
├── 📄 text_preprocessor.py         # Tweet ön işleme
├── 📄 requirements.txt             # Python bağımlılıkları
├── 📄 .gitignore                   # Git ignore kuralları
├── 📄 README.md                    # Bu dosya
│
├── 📂 web_interface/               # Web arayüzü
│   ├── api.py                      # Flask backend
│   ├── index.html                  # Ana sayfa
│   ├── app.js                      # JavaScript logic
│   ├── styles.css                  # Stiller
│   ├── turkey-map.js               # Harita modülü
│   └── tr-cities.json              # Türkiye şehir verileri
│
├── 📂 database/                    # Veritabanı modülleri
│   ├── __init__.py
│   └── neo4j_handler.py            # Neo4j entegrasyonu
│
├── 📂 Dataset_Preprocessed/        # Veri setleri
│   ├── preprocess_tweets.py       # Ön işleme scripti
│   └── merge_datasets.py           # Veri birleştirme
│
├── 📂 label_studio_data/           # NER etiketleme verileri
│   ├── labeling_config.xml         # Label Studio config
│   └── etiketleme_rehberi.txt      # Etiketleme kılavuzu
│
├── 📂 saved_models/                # Eğitilmiş modeller (local)
│   ├── berturk/                    # Sınıflandırma modeli
│   ├── mdeberta/                   # Alternatif model
│   └── ner_model/                  # NER modeli
│
└── 📂 docs/                        # Dokümantasyon ve görseller
    └── images/                     # README görselleri
```

---

## 🛠️ Teknolojiler

### Machine Learning & NLP
- **Transformers (Hugging Face)**: BERTurk, mDeBERTa modelleri
- **PyTorch**: Deep learning framework
- **scikit-learn**: TF-IDF, SVM, metrikler
- **seqeval**: NER değerlendirme metrikleri

### Backend & Database
- **Flask**: RESTful API
- **Neo4j**: Graf veritabanı (opsiyonel)
- **python-telegram-bot**: Telegram entegrasyonu

### Frontend
- **Vanilla JavaScript**: Modern ES6+
- **Chart.js**: Grafikler
- **Custom SVG**: Türkiye haritası

### Utilities
- **pandas**: Veri manipülasyonu
- **numpy**: Sayısal işlemler
- **regex**: Pattern matching
- **difflib**: Fuzzy string matching

---

## 📊 Veri Kümeleri

### Sınıflandırma Veri Seti
- **Toplam:** 692 tweet
- **Yardım Talebi:** 379 (%54.8)
- **Normal Tweet:** 313 (%45.2)
- **Kaynak:** Twitter/X gerçek deprem verileri

### NER Veri Seti
- **Etiketleme Aracı:** Label Studio
- **Entity Tipleri:** 11 kategori
  - Konum: İL, İLÇE, ADRES
  - İletişim: TELEFON, KİŞİ_ADI
  - İhtiyaç: BARINMA, GIDA, TIBBİ, EKİPMAN
  - Durum: DURUM
- **Format:** BIO (Beginning-Inside-Outside)

**Not:** Veri setleri GitHub'a yüklenmemiştir (boyut kısıtlaması). Kendi veri setinizi oluşturmak için:
1. `prepare_ner_data.py` ile Label Studio formatında veri hazırlayın
2. Label Studio'da etiketleme yapın
3. Export edip `label_studio_data/` klasörüne kaydedin

---

## 📈 Performans Metrikleri

| Model | F1-Score | Precision | Recall | Eğitim Süresi |
|-------|----------|-----------|--------|---------------|
| TF-IDF + SVM | 0.87 | 0.85 | 0.89 | ~2 dakika |
| **BERTurk** | **0.92** | **0.91** | **0.93** | ~20 dakika |
| mDeBERTa | 0.91 | 0.90 | 0.92 | ~35 dakika |

| NER Entity | Precision | Recall | F1-Score |
|------------|-----------|--------|----------|
| İL | 0.96 | 0.95 | 0.95 |
| İLÇE | 0.93 | 0.91 | 0.92 |
| TELEFON | 0.97 | 0.96 | 0.96 |
| ADRES | 0.89 | 0.87 | 0.88 |
| **Overall** | **0.94** | **0.92** | **0.93** |


---

## 🎯 Kullanım Senaryoları

### 🏛️ AFAD ve Kamu Kurumları
- Sosyal medyadan gelen binlerce mesajı otomatik filtreleme
- Öncelikli yardım taleplerini belirleme
- Ekipleri doğru konumlara yönlendirme

### 🤝 STK ve Yardım Kuruluşları
- Gerçek zamanlı ihtiyaç haritası
- Eldeki kaynakları doğru konumlara eşleştirme
- Koordinasyon ve raporlama

### 🏢 Belediye ve Yerel Yönetimler
- İlçe bazında acil durum takibi
- Kaynak dağılımı planlaması
- Vatandaş geri bildirimleri

### 🚁 Arama Kurtarma Ekipleri
- Enkaz konumlarını tespit etme
- Mahsur kalan kişi bilgileri
- Önceliklendirme ve rota planlaması

---

<div align="center">


[⬆ Başa Dön](#-nlp-tweet-preprocess--deprem-yardım-koordinasyon-sistemi)

</div>
