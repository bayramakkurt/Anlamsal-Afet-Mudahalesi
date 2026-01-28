# -*- coding: utf-8 -*-
"""
================================================================================
TÜRKÇE TWEET ÖN İŞLEME MODÜLÜ
Tek tweet veya toplu tweet ön işleme için kullanılabilir
================================================================================

Kullanım:
    from text_preprocessor import preprocess_tweet
    
    # Tek tweet işleme
    clean_tweet = preprocess_tweet("Ham tweet metni")
    
    # Birden fazla tweet işleme
    clean_tweets = preprocess_tweets(["tweet1", "tweet2", "tweet3"])

================================================================================
"""

import re
import string

# ============================================================================
# TÜRKÇE STOPWORDS LİSTESİ
# ============================================================================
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

# ============================================================================
# YAZIM HATALARI DÜZELTME SÖZLÜĞÜ
# ============================================================================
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
    'ltfen': 'lütfen'
}

# ============================================================================
# STEMMING İÇİN GÜVENLİ SONEKLER
# ============================================================================
SAFE_SUFFIXES = [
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
SORTED_SUFFIXES = sorted(SAFE_SUFFIXES, key=len, reverse=True)


# ============================================================================
# ÖN İŞLEME FONKSİYONLARI
# ============================================================================

def to_lowercase(text):
    """
    Metni küçük harfe dönüştür (Türkçe karakterler desteklenir)
    
    Args:
        text: Girdi metni
        
    Returns:
        Küçük harfli metin
    """
    if not text or not isinstance(text, str):
        return ""
    # Türkçe özel karakterler için
    text = text.replace('I', 'ı').replace('İ', 'i')
    return text.lower()


def remove_urls(text):
    """
    URL'leri metinden kaldır
    
    Args:
        text: Girdi metni
        
    Returns:
        URL'siz metin
    """
    if not text:
        return ""
    # Çeşitli URL formatları
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'http?://\S+', ' ', text)
    text = re.sub(r'www\.\S+', ' ', text)
    text = re.sub(r't\.co/\S+', ' ', text)
    text = re.sub(r'x\.com\S*', ' ', text)
    text = re.sub(r'\S+\.com\S*', ' ', text)
    text = re.sub(r'\S+\.org\S*', ' ', text)
    text = re.sub(r'\S+\.net\S*', ' ', text)
    text = re.sub(r'\S+\.tr\S*', ' ', text)
    text = re.sub(r'\S+\.co/\S*', ' ', text)
    return text


def remove_mentions_hashtags(text):
    """
    Mention (@) ve hashtag (#) kaldır
    
    Args:
        text: Girdi metni
        
    Returns:
        Mention ve hashtag'siz metin
    """
    if not text:
        return ""
    text = re.sub(r'@\w+', ' ', text)
    text = re.sub(r'#\w+', ' ', text)
    return text


def remove_special_characters(text):
    """
    Özel karakterleri ve sembolleri kaldır (Türkçe harfler ve rakamlar korunur)
    
    Args:
        text: Girdi metni
        
    Returns:
        Temizlenmiş metin
    """
    if not text:
        return ""
    # Türkçe harfler, rakamlar, + ve - işaretleri hariç her şeyi kaldır
    text = re.sub(r'[^\wşŞğĞüÜöÖçÇıİ\s0-9\+\-]', ' ', text)
    return text


def remove_punctuation(text):
    """
    Noktalama işaretlerini boşlukla değiştir
    
    Args:
        text: Girdi metni
        
    Returns:
        Noktalama işaretsiz metin
    """
    if not text:
        return ""
    for char in string.punctuation + '""''…–—•●○►▶◀◄★☆✓✔✕✖✗✘':
        text = text.replace(char, ' ')
    return text


def strip_whitespace(text):
    """
    Fazla boşlukları temizle ve baş/son boşlukları kaldır
    
    Args:
        text: Girdi metni
        
    Returns:
        Boşlukları düzenlenmiş metin
    """
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def remove_stopwords(text):
    """
    Türkçe stopword'leri kaldır
    
    Args:
        text: Girdi metni
        
    Returns:
        Stopword'süz metin
    """
    if not text:
        return ""
    words = text.split()
    filtered_words = [word for word in words if word not in TURKISH_STOPWORDS]
    return ' '.join(filtered_words)


def correct_spelling(text):
    """
    Yaygın yazım hatalarını düzelt
    
    Args:
        text: Girdi metni
        
    Returns:
        Düzeltilmiş metin
    """
    if not text:
        return ""
    words = text.split()
    corrected_words = [SPELLING_CORRECTIONS.get(word, word) for word in words]
    return ' '.join(corrected_words)


def stem_word(word):
    """
    Basit Türkçe kök bulma (az agresif)
    
    Args:
        word: Kelime
        
    Returns:
        Kök kelime
    """
    if len(word) < 5:
        return word
    
    for suffix in SORTED_SUFFIXES:
        # Kök en az 4 karakter kalmalı
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[:-len(suffix)]
    
    return word


def apply_stemming(text):
    """
    Metindeki kelimeleri köklerine ayır
    
    Args:
        text: Girdi metni
        
    Returns:
        Köklerine ayrılmış metin
    """
    if not text:
        return ""
    words = text.split()
    stemmed_words = [stem_word(word) for word in words]
    return ' '.join(stemmed_words)


# ============================================================================
# ANA ÖN İŞLEME FONKSİYONU
# ============================================================================

def preprocess_tweet(text):
    """
    Tek bir tweet'e tüm ön işleme adımlarını uygula
    
    Adımlar:
    1. Küçük harfe dönüştür
    2. URL'leri kaldır
    3. Mention ve hashtag'leri kaldır
    4. Özel karakterleri kaldır
    5. Noktalama işaretlerini kaldır
    6. Boşlukları düzenle
    7. Stopword'leri kaldır
    8. Yazım hatalarını düzelt
    9. Stemming uygula
    
    Args:
        text: Ham tweet metni
        
    Returns:
        Ön işlenmiş tweet metni
    """
    if not text or not isinstance(text, str):
        return ""
    
    # 1. Küçük harfe dönüştür
    text = to_lowercase(text)
    
    # 2. URL'leri kaldır
    text = remove_urls(text)
    
    # 3. Mention ve hashtag'leri kaldır
    text = remove_mentions_hashtags(text)
    
    # 4. Özel karakterleri kaldır
    text = remove_special_characters(text)
    
    # 5. Noktalama işaretlerini kaldır
    text = remove_punctuation(text)
    
    # 6. Boşlukları düzenle
    text = strip_whitespace(text)
    
    # 7. Stopword'leri kaldır
    text = remove_stopwords(text)
    
    # 8. Yazım hatalarını düzelt
    text = correct_spelling(text)
    
    # 9. Stemming uygula
    text = apply_stemming(text)
    
    return text


def preprocess_tweets(tweets):
    """
    Birden fazla tweet'e ön işleme uygula
    
    Args:
        tweets: Tweet listesi
        
    Returns:
        Ön işlenmiş tweet listesi
    """
    return [preprocess_tweet(tweet) for tweet in tweets]


# ============================================================================
# TEST
# ============================================================================

if __name__ == "__main__":
    # Test tweet'leri
    test_tweets = [
        "Hatay Samandağ'da enkaz altında insanlar var acil yardım gerekiyor! @AFAD #deprem https://t.co/abc123",
        "Kahramanmaraş merkez çadır ve battaniye ihtiyacı var lütfen yardım edin",
        "Bugün hava çok güzel dışarı çıkmalıyız 😊",
        "ADIYAMANDA ARKADAŞIMA ACİL ÇADIR LAZIM!"
    ]
    
    print("=" * 60)
    print("TWEET ÖN İŞLEME TEST")
    print("=" * 60)
    
    for i, tweet in enumerate(test_tweets, 1):
        print(f"\n[{i}] Orijinal:")
        print(f"    {tweet}")
        print(f"    İşlenmiş:")
        print(f"    {preprocess_tweet(tweet)}")
    
    print("\n" + "=" * 60)
