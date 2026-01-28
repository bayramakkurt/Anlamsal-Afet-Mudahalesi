# -*- coding: utf-8 -*-
"""
Türkçe Tweet Ön İşleme Scripti
Deprem veri seti için metin ön işleme adımları
"""

import pandas as pd
import re
import string

# Türkçe stopwords listesi
TURKISH_STOPWORDS = {
    'acaba', 'ama', 'aslında', 'az', 'bazı', 'belki', 'beri', 'bile', 'bir', 'birçok',
    'birkaç', 'birşey', 'biz', 'bize', 'bizden', 'bizi', 'bizim', 'böyle', 'böylece',
    'bu', 'buna', 'bunda', 'bundan', 'bunu', 'bunun', 'burada', 'çok', 'çünkü', 'da',
    'daha', 'dahi', 'de', 'defa', 'değil', 'diğer', 'diye', 'dolayı', 'dolayısıyla',
    'en', 'eğer', 'fakat', 'falan', 'felan', 'filan', 'gene', 'gibi', 'hem', 'henüz',
    'hep', 'hepsi', 'her', 'herhangi', 'herkes', 'herkese', 'herkesi', 'hiç', 'hiçbir',
    'için', 'içinde', 'ile', 'ilgili', 'ise', 'işte', 'kadar', 'karşın', 'kendi',
    'kendilerine', 'kendine', 'kendini', 'kendisi', 'kez', 'ki', 'kim', 'kime', 'kimi',
    'kimse', 'madem', 'mı', 'mi', 'mu', 'mü', 'nasıl', 'ne', 'neden', 'nedir', 'nerde',
    'nerede', 'nereden', 'nereye', 'niçin', 'niye', 'o', 'olan', 'olarak', 'oldu',
    'olduğu', 'olduğunu', 'olmak', 'olması', 'olmayan', 'olmaz', 'olsa', 'olsun', 'oluyor',
    'olup', 'ona', 'ondan', 'onlar', 'onlara', 'onlardan', 'onları', 'onların', 'onu',
    'onun', 'orada', 'öyle', 'pek', 'rağmen', 'sadece', 'sanki', 'sen', 'sana', 'senden',
    'seni', 'senin', 'şey', 'şeyi', 'şeyler', 'şimdi', 'şöyle', 'şu', 'şuna', 'şunda',
    'şundan', 'şunu', 'şunun', 'tabi', 'tamam', 'tüm', 'tümü', 've', 'veya', 'ya',
    'yani', 'yapacak', 'yapılan', 'yapılması', 'yapıyor', 'yapmak', 'yaptı', 'yaptığı',
    'yaptığını', 'yine', 'yoksa', 'zaten', 'zira'
}

# Türkçe kök bulma için basit sonekler
TURKISH_SUFFIXES = [
    'ları', 'leri', 'lar', 'ler',
    'lık', 'lik', 'luk', 'lük',
    'lığı', 'liği', 'luğu', 'lüğü',
    'cı', 'ci', 'cu', 'cü', 'çı', 'çi', 'çu', 'çü',
    'daş', 'deş', 'taş', 'teş',
    'dan', 'den', 'tan', 'ten',
    'da', 'de', 'ta', 'te',
    'nda', 'nde',
    'ndan', 'nden',
    'ya', 'ye', 'a', 'e',
    'na', 'ne',
    'ın', 'in', 'un', 'ün',
    'nın', 'nin', 'nun', 'nün',
    'ı', 'i', 'u', 'ü',
    'nı', 'ni', 'nu', 'nü',
    'la', 'le',
    'yla', 'yle',
    'ca', 'ce', 'ça', 'çe',
    'mak', 'mek',
    'mış', 'miş', 'muş', 'müş',
    'yor', 'yorum', 'yorsun', 'yoruz', 'yorsunuz', 'yorlar',
    'acak', 'ecek',
    'dık', 'dik', 'duk', 'dük', 'tık', 'tik', 'tuk', 'tük',
    'dığı', 'diği', 'duğu', 'düğü', 'tığı', 'tiği', 'tuğu', 'tüğü',
    'arak', 'erek',
    'ıp', 'ip', 'up', 'üp',
    'sız', 'siz', 'suz', 'süz',
    'sal', 'sel',
    'ım', 'im', 'um', 'üm',
    'sın', 'sin', 'sun', 'sün',
    'ız', 'iz', 'uz', 'üz',
    'sınız', 'siniz', 'sunuz', 'sünüz',
    'lar', 'ler',
    'dır', 'dir', 'dur', 'dür', 'tır', 'tir', 'tur', 'tür'
]

# Yaygın yazım hataları düzeltme sözlüğü
SPELLING_CORRECTIONS = {
    'acil': 'acil',
    'yardim': 'yardım',
    'yardm': 'yardım',
    'yardum': 'yardım',
    'yardiim': 'yardım',
    'enkaz': 'enkaz',
    'enkas': 'enkaz',
    'enkz': 'enkaz',
    'cadir': 'çadır',
    'czadir': 'çadır',
    'çadr': 'çadır',
    'cadır': 'çadır',
    'ihtiyac': 'ihtiyaç',
    'ihtiyaç': 'ihtiyaç',
    'ihtiyacc': 'ihtiyaç',
    'erzak': 'erzak',
    'erzk': 'erzak',
    'battaniye': 'battaniye',
    'bataniye': 'battaniye',
    'battanya': 'battaniye',
    'deprem': 'deprem',
    'deprm': 'deprem',
    'deperm': 'deprem',
    'vinc': 'vinç',
    'vinç': 'vinç',
    'vınç': 'vinç',
    'kepce': 'kepçe',
    'kepçe': 'kepçe',
    'ekip': 'ekip',
    'ekp': 'ekip',
    'ekipp': 'ekip',
    'ses': 'ses',
    'mahalle': 'mahalle',
    'mahale': 'mahalle',
    'mahhalle': 'mahalle',
    'sokak': 'sokak',
    'sokk': 'sokak',
    'sokakk': 'sokak',
    'adres': 'adres',
    'adrs': 'adres',
    'iletisim': 'iletişim',
    'iletişm': 'iletişim',
    'ileitşim': 'iletişim',
    'telefon': 'telefon',
    'telofon': 'telefon',
    'telefn': 'telefon',
    'bebek': 'bebek',
    'bebeğ': 'bebek',
    'bbek': 'bebek',
    'cocuk': 'çocuk',
    'çocuk': 'çocuk',
    'çocuğ': 'çocuk',
    'gida': 'gıda',
    'gıda': 'gıda',
    'su': 'su',
    'suu': 'su',
    'mama': 'mama',
    'mamma': 'mama',
    'bez': 'bez',
    'bezz': 'bez',
    'ilac': 'ilaç',
    'ilaç': 'ilaç',
    'hasta': 'hasta',
    'hsta': 'hasta',
    'hastaa': 'hasta',
    'ambulans': 'ambulans',
    'ambülans': 'ambulans',
    'ambulnas': 'ambulans',
    'kurtarma': 'kurtarma',
    'kurtama': 'kurtarma',
    'kurtrma': 'kurtarma',
    'afet': 'afet',
    'afett': 'afet',
    'aft': 'afet',
    'lutfen': 'lütfen',
    'lütfen': 'lütfen',
    'lutfn': 'lütfen',
    'teşekkür': 'teşekkür',
    'tesekkur': 'teşekkür',
    'tesekur': 'teşekkür',
    'kayip': 'kayıp',
    'kayıp': 'kayıp',
    'kayp': 'kayıp',
    'insanlae': 'insanlar',
    'insanlaer': 'insanlar',
    'lazim': 'lazım',
    'lazm': 'lazım',
    'lazıım': 'lazım',
    'lutfn': 'lütfen',
    'ltfen': 'lütfen'
}


def to_lowercase(text):
    """Metni küçük harfe dönüştür"""
    if pd.isna(text):
        return ""
    # Türkçe karakterleri de düzgün şekilde küçült
    text = str(text)
    # Türkçe özel karakterler için
    text = text.replace('I', 'ı').replace('İ', 'i')
    return text.lower()


def remove_special_characters(text):
    """Özel karakterleri ve sembolleri boşlukla değiştir (rakamlar ve telefon numaraları korunur)"""
    if pd.isna(text):
        return ""
    # URL'leri boşlukla değiştir (http, https, www, t.co vb.)
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'http?://\S+', ' ', text)
    text = re.sub(r'www\.\S+', ' ', text)
    text = re.sub(r't\.co/\S+', ' ', text)
    text = re.sub(r'\S+\.com\S*', ' ', text)
    text = re.sub(r'\S+\.org\S*', ' ', text)
    text = re.sub(r'\S+\.net\S*', ' ', text)
    text = re.sub(r'\S+\.tr\S*', ' ', text)
    text = re.sub(r'x\.com\S*', ' ', text)
    text = re.sub(r'\S+\.co/\S*', ' ', text)
    # Mention'ları boşlukla değiştir (@kullanici)
    text = re.sub(r'@\w+', ' ', text)
    # Hashtag'leri boşlukla değiştir (#hashtag)
    text = re.sub(r'#\w+', ' ', text)
    # Özel karakterleri ve sembolleri boşlukla değiştir (Türkçe harfler ve rakamlar hariç)
    text = re.sub(r'[^\wşŞğĞüÜöÖçÇıİ\s0-9\+\-]', ' ', text)
    return text


def remove_punctuation(text):
    """Noktalama işaretlerini boşlukla değiştir (cümle sonu hariç kelime sınırları korunur)"""
    if pd.isna(text):
        return ""
    # Noktalama işaretlerini boşlukla değiştir
    for char in string.punctuation + '""''…–—•●○►▶◀◄★☆✓✔✕✖✗✘':
        text = text.replace(char, ' ')
    return text


def strip_whitespace(text):
    """Baştaki ve sondaki boşlukları kaldır ve fazla boşlukları temizle"""
    if pd.isna(text):
        return ""
    # Birden fazla boşluğu tek boşluk yap
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def remove_stopwords(text):
    """Stopword'leri kaldır"""
    if pd.isna(text):
        return ""
    words = text.split()
    filtered_words = [word for word in words if word not in TURKISH_STOPWORDS]
    return ' '.join(filtered_words)


def correct_spelling(text):
    """Yanlış yazılan kelimeleri düzelt"""
    if pd.isna(text):
        return ""
    words = text.split()
    corrected_words = []
    for word in words:
        # Sözlükte varsa düzelt
        corrected_word = SPELLING_CORRECTIONS.get(word, word)
        corrected_words.append(corrected_word)
    return ' '.join(corrected_words)


def stem_word(word):
    """Basit Türkçe kök bulma - daha az agresif"""
    if len(word) < 5:
        return word
    
    original_word = word
    
    # Sadece uzun sonekleri kullan (tek karakterli sonekler çok agresif)
    safe_suffixes = [
        'ları', 'leri', 'lar', 'ler',
        'lık', 'lik', 'luk', 'lük',
        'lığı', 'liği', 'luğu', 'lüğü',
        'dan', 'den', 'tan', 'ten',
        'nda', 'nde',
        'ndan', 'nden',
        'nın', 'nin', 'nun', 'nün',
        'yla', 'yle',
        'mış', 'miş', 'muş', 'müş',
        'yor', 
        'dık', 'dik', 'duk', 'dük',
        'arak', 'erek',
        'sız', 'siz', 'suz', 'süz',
        'sal', 'sel',
        'dır', 'dir', 'dur', 'dür'
    ]
    
    # Sonekleri uzundan kısaya sırala
    sorted_suffixes = sorted(safe_suffixes, key=len, reverse=True)
    
    for suffix in sorted_suffixes:
        # Kök en az 4 karakter kalmalı
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[:-len(suffix)]
            break
    
    return word if word else original_word


def apply_stemming(text):
    """Metindeki kelimeleri köklerine ayır"""
    if pd.isna(text):
        return ""
    words = text.split()
    stemmed_words = [stem_word(word) for word in words]
    return ' '.join(stemmed_words)


def preprocess_text(text):
    """Tüm ön işleme adımlarını uygula"""
    # 1. Küçük harfe dönüştür
    text = to_lowercase(text)
    # 2. Özel karakterleri, sembolleri, rakamları kaldır
    text = remove_special_characters(text)
    # 3. Noktalama işaretlerini kaldır
    text = remove_punctuation(text)
    # 4. Boşlukları temizle
    text = strip_whitespace(text)
    # 5. Stopword'leri kaldır
    text = remove_stopwords(text)
    # 6. Yazım hatalarını düzelt
    text = correct_spelling(text)
    # 7. Kök bulma
    text = apply_stemming(text)
    
    return text


def main():
    """Ana işlem fonksiyonu"""
    print("=" * 60)
    print("Türkçe Tweet Ön İşleme Scripti")
    print("=" * 60)
    
    # Veri setini oku
    input_file = "Merged_Dataset.csv"
    output_file = "Deprem_Dataset_Preprocessed.csv"
    
    print(f"\n[1] Veri seti okunuyor: {input_file}")
    
    # Dosya cp1254 (Windows Türkçe) kodlamasında
    df = pd.read_csv(input_file, encoding='cp1254')
    
    print(f"    Toplam satır sayısı: {len(df)}")
    
    # Orijinal tweet'leri sakla
    df['Original_Tweets'] = df['Tweets']
    
    print("\n[2] Ön işleme adımları uygulanıyor...")
    print("    - Metin küçük harfe dönüştürülüyor")
    print("    - Özel karakterler, semboller, rakamlar kaldırılıyor")
    print("    - Noktalama işaretleri kaldırılıyor")
    print("    - Boşluklar temizleniyor")
    print("    - Stopword'ler kaldırılıyor")
    print("    - Yazım hataları düzeltiliyor")
    print("    - Kelimeler köklerine ayrılıyor")
    
    # Ön işleme uygula
    df['Preprocessed_Tweets'] = df['Tweets'].apply(preprocess_text)
    
    print("\n[3] Sonuçlar kaydediliyor...")
    
    # Yeni dosyaya kaydet
    output_df = df[['Column1', 'Original_Tweets', 'Preprocessed_Tweets', 'Class']]
    output_df.to_csv(output_file, index=False, encoding='cp1254')
    print(f"    Dosya kaydedildi: {output_file}")
    
    # Örnek çıktılar göster
    print("\n" + "=" * 60)
    print("ÖRNEK SONUÇLAR (İlk 3 Tweet)")
    print("=" * 60)
    
    for i in range(min(3, len(df))):
        print(f"\n--- Tweet {i+1} ---")
        print(f"Orijinal: {df['Original_Tweets'].iloc[i][:100]}...")
        print(f"İşlenmiş: {df['Preprocessed_Tweets'].iloc[i][:100]}...")
    
    print("\n" + "=" * 60)
    print("İşlem tamamlandı!")
    print("=" * 60)


if __name__ == "__main__":
    main()
