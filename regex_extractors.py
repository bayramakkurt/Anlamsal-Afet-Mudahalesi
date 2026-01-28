# -*- coding: utf-8 -*-
"""
REGEX TABANLI VERİ ÇIKARMA MODÜLÜ
==================================
NER modelinin başarısız olduğu durumlarda REGEX ile İl ve Telefon çıkarımı yapar.

Özellikler:
    - 81 İl tespiti (alternatif isimler dahil)
    - Yazım hatası düzeltme (fuzzy matching)
    - Kök çıkarma (Malatyada → Malatya)
    - Telefon numarası tespiti (tüm formatlar)
"""

import re
from typing import List, Set, Dict
from difflib import get_close_matches


# ==========================================
# 81 İL LİSTESİ + ALTERNATİFLER
# ==========================================

TURKISH_CITIES = {
    "ADANA": ["adana", "adanada", "adanaya"],
    "ADIYAMAN": ["adıyaman", "adiyaman", "adıyamanda", "adıyamana"],
    "AFYONKARAHİSAR": ["afyon", "afyonkarahisar", "afyonda", "afyona"],
    "AĞRI": ["ağrı", "agri", "ağrıda", "ağrıya"],
    "AKSARAY": ["aksaray", "aksarayda", "aksaraya"],
    "AMASYA": ["amasya", "amasyada", "amasyaya"],
    "ANKARA": ["ankara", "ankarada", "ankaraya"],
    "ANTALYA": ["antalya", "antalyada", "antalyaya"],
    "ARDAHAN": ["ardahan", "ardahanda", "ardahana"],
    "ARTVİN": ["artvin", "artvin", "artvinde", "artvine"],
    "AYDIN": ["aydın", "aydin", "aydında", "aydına"],
    "BALIKESİR": ["balıkesir", "balikesir", "balıkesirde", "balıkesire"],
    "BARTIN": ["bartın", "bartin", "bartında", "bartına"],
    "BATMAN": ["batman", "batmanda", "batmana"],
    "BAYBURT": ["bayburt", "bayburtda", "bayburta"],
    "BİLECİK": ["bilecik", "bilecik", "bilecikte", "bilecike"],
    "BİNGÖL": ["bingöl", "bingol", "bingölde", "bingöle"],
    "BİTLİS": ["bitlis", "bitlis", "bitliste", "bitlise"],
    "BOLU": ["bolu", "boluda", "bolua"],
    "BURDUR": ["burdur", "burdurda", "burdura"],
    "BURSA": ["bursa", "bursada", "bursaya"],
    "ÇANAKKALE": ["çanakkale", "canakkale", "çanakkalede", "çanakkaleye"],
    "ÇANKIRI": ["çankırı", "cankiri", "çankırıda", "çankırıya"],
    "ÇORUM": ["çorum", "corum", "çorumda", "çoruma"],
    "DENİZLİ": ["denizli", "denizli", "denizlide", "denizliye"],
    "DİYARBAKIR": ["diyarbakır", "diyarbakir", "diyarbakırda", "diyarbakıra", "diyar"],
    "DÜZCE": ["düzce", "duzce", "düzcede", "düzceye"],
    "EDİRNE": ["edirne", "edirnede", "edirneye"],
    "ELAZIĞ": ["elazığ", "elazig", "elazığda", "elazığa", "elazıg"],
    "ERZİNCAN": ["erzincan", "erzincanda", "erzincana"],
    "ERZURUM": ["erzurum", "erzurumda", "erzuruma"],
    "ESKİŞEHİR": ["eskişehir", "eskisehir", "eskişehirde", "eskişehire"],
    "GAZİANTEP": ["gaziantep", "gaziantepte", "gaziantepe", "antep", "antepte", "antepe"],
    "GİRESUN": ["giresun", "giresunda", "giresuna"],
    "GÜMÜŞHANE": ["gümüşhane", "gumushane", "gümüşhanede", "gümüşhaneye"],
    "HAKKARİ": ["hakkari", "hakkari", "hakkaride", "hakkariye"],
    "HATAY": ["hatay", "hatayda", "hataya"],
    "IĞDIR": ["ığdır", "igdir", "ığdırda", "ığdıra"],
    "ISPARTA": ["isparta", "ispartada", "ispartaya"],
    "İSTANBUL": ["istanbul", "istanbul", "istanbulda", "istanbula"],
    "İZMİR": ["izmir", "izmir", "izmirde", "izmire"],
    "KAHRAMANMARAŞ": ["kahramanmaraş", "kahramanmaras", "maraş", "maras", "k.maraş", "kmaraş", "k maraş", "kahramanmaraşta", "kahramanmaraşa", "maraşta", "maraşa"],
    "KARABÜK": ["karabük", "karabuk", "karabükte", "karabüke"],
    "KARAMAN": ["karaman", "karamanda", "karamana"],
    "KARS": ["kars", "karsta", "karsa"],
    "KASTAMONU": ["kastamonu", "kastamonuda", "kastamonuya"],
    "KAYSERİ": ["kayseri", "kayseride", "kayseriye"],
    "KIRIKKALE": ["kırıkkale", "kirikkale", "kırıkkalede", "kırıkkaleye"],
    "KIRKLARELİ": ["kırklareli", "kirklareli", "kırklarelinde", "kırklarelinede"],
    "KIRŞEHİR": ["kırşehir", "kirsehir", "kırşehirde", "kırşehire"],
    "KİLİS": ["kilis", "kiliste", "kilise"],
    "KOCAELI": ["kocaeli", "kocaelinde", "kocaeline", "izmit"],
    "KONYA": ["konya", "konyada", "konyaya"],
    "KÜTAHYA": ["kütahya", "kutahya", "kütahyada", "kütahyaya"],
    "MALATYA": ["malatya", "malatyada", "malatyaya", "maltaya", "maltayada", "malataia"],
    "MANİSA": ["manisa", "manisada", "manisaya"],
    "MARDİN": ["mardin", "mardinde", "mardine"],
    "MERSİN": ["mersin", "mersinde", "mersine", "içel"],
    "MUĞLA": ["muğla", "mugla", "muğlada", "muğlaya"],
    "MUŞ": ["muş", "mus", "muşta", "muşa"],
    "NEVŞEHİR": ["nevşehir", "nevsehir", "nevşehirde", "nevşehire"],
    "NİĞDE": ["niğde", "nigde", "niğdede", "niğdeye"],
    "ORDU": ["ordu", "orduda", "orduya"],
    "OSMANİYE": ["osmaniye", "osmaniyede", "osmaniyeye"],
    "RİZE": ["rize", "rizede", "rizeye"],
    "SAKARYA": ["sakarya", "sakaryada", "sakaryaya"],
    "SAMSUN": ["samsun", "samsunda", "samsuna"],
    "SİİRT": ["siirt", "siirtte", "siirte"],
    "SİNOP": ["sinop", "sinopda", "sinopa"],
    "SİVAS": ["sivas", "sivasta", "sivasa"],
    "ŞANLIURFA": ["şanlıurfa", "sanliurfa", "urfa", "urfada", "urfaya", "şanlıurfada", "şanlıurfaya"],
    "ŞIRNAK": ["şırnak", "sirnak", "şırnakta", "şırnaka"],
    "TEKİRDAĞ": ["tekirdağ", "tekirdag", "tekirdağda", "tekirdağa"],
    "TOKAT": ["tokat", "tokatta", "tokata"],
    "TRABZON": ["trabzon", "trabzonda", "trabzona"],
    "TUNCELİ": ["tunceli", "tuncelide", "tunceliye", "dersim"],
    "UŞAK": ["uşak", "usak", "uşakta", "uşaka"],
    "VAN": ["van", "vanda", "vana"],
    "YALOVA": ["yalova", "yalovada", "yalovaya"],
    "YOZGAT": ["yozgat", "yozgatta", "yozgata"],
    "ZONGULDAK": ["zonguldak", "zonguldakta", "zonguldaka"]
}

# Hızlı arama için lowercase mapping
CITY_LOOKUP = {}
for city, variants in TURKISH_CITIES.items():
    for variant in variants:
        CITY_LOOKUP[variant.lower()] = city

# Tüm varyantları flat list olarak
ALL_CITY_VARIANTS = []
for variants in TURKISH_CITIES.values():
    ALL_CITY_VARIANTS.extend(variants)


# ==========================================
# İL TESPİT FONKSİYONLARI
# ==========================================

def extract_cities(text: str, fuzzy: bool = True, similarity_threshold: float = 0.85) -> List[str]:
    """
    Metinden il isimlerini çıkarır.
    
    Args:
        text: Analiz edilecek metin
        fuzzy: Yazım hatası düzeltme açık mı?
        similarity_threshold: Fuzzy matching benzerlik eşiği (0-1)
        
    Returns:
        Bulunan illerin listesi (standart isimleri)
    """
    found_cities = set()
    text_lower = text.lower()
    
    # Noktalama işaretlerini temizle ama metni koru
    # "Malatyada" gibi bitişik yazılmışları yakalamak için
    text_clean = re.sub(r'[.,!?;:()\[\]{}"\']', ' ', text_lower)
    words = text_clean.split()
    
    # Hangi kelimelerin direkt eşleştiğini takip et
    matched_words = set()
    
    # 1. Direkt eşleşme - kelime kelime kontrol (en yüksek öncelik)
    for word in words:
        word = word.strip()
        if word in CITY_LOOKUP:
            found_cities.add(CITY_LOOKUP[word])
            matched_words.add(word)
    
    # 2. Metinde geçen varyantları ara (bitişik yazılmış olabilir)
    # Ama sadece henüz eşleşmemiş kelimeler için
    for variant, city in CITY_LOOKUP.items():
        if variant in text_lower and variant not in matched_words:
            # Varyant kelime içinde geçiyorsa kontrol et
            # Örneğin "antakya" için "antalya" eşleşmesin
            if any(variant == word for word in words):
                found_cities.add(city)
                matched_words.add(variant)
    
    # 3. Fuzzy matching - yazım hataları için
    # SADECE hiç eşleşmemiş kelimeler için
    if fuzzy:
        for word in words:
            word = word.strip()
            
            # Bu kelime zaten eşleşti mi?
            if word in matched_words:
                continue
                
            if len(word) < 4:  # Çok kısa kelimeler için fuzzy yapma
                continue
            
            # Benzer kelime bul
            matches = get_close_matches(word, ALL_CITY_VARIANTS, n=1, cutoff=similarity_threshold)
            if matches:
                matched_variant = matches[0]
                # Fuzzy match çok yakınsa kabul et (0.9+)
                # Örneğin "maltaya" -> "malatya" OK ama "antakya" -> "antalya" NO
                if matched_variant.lower() in CITY_LOOKUP:
                    # Eğer kelime gerçekten çok benziyorsa ekle
                    similarity = len(set(word) & set(matched_variant)) / len(set(word) | set(matched_variant))
                    if similarity >= 0.7:  # Daha sıkı benzerlik kontrolü
                        found_cities.add(CITY_LOOKUP[matched_variant.lower()])
                        matched_words.add(word)
    
    # Eğer birden fazla şehir bulunduysa, en uzun eşleşeni al
    # Örneğin: "hatay antakya" -> sadece "HATAY" (çünkü antakya ilçe)
    if len(found_cities) > 1:
        # İlçe isimlerini filtrele (eğer ana il varsa)
        # Antakya Hatay'ın ilçesi, Hatay varsa Antalya'yı çıkar
        priority_cities = found_cities.copy()
        
        # Basit heuristik: aynı kelimeden türeyen şehirlerden en kısasını al
        # "hatay" ve "antalya" varsa, metinde "antakya" geçiyorsa "antalya"yı çıkar
        if 'ANTALYA' in priority_cities and 'HATAY' in priority_cities:
            if 'antakya' in text_lower or 'hatay' in text_lower:
                priority_cities.discard('ANTALYA')
        
        found_cities = priority_cities
    
    return sorted(list(found_cities))


def normalize_city_name(city_input: str) -> str:
    """
    İl ismini standart forma getirir.
    
    Args:
        city_input: Kullanıcıdan gelen il ismi
        
    Returns:
        Standart il ismi (örn: "MALATYA")
    """
    city_lower = city_input.lower().strip()
    return CITY_LOOKUP.get(city_lower, city_input.upper())


# ==========================================
# TELEFON NUMARASI TESPİTİ
# ==========================================

# Türk telefon numarası formatları:
# - 05421234567
# - 5421234567
# - 0542 123 45 67
# - 542 123 45 67
# - (542) 123 45 67
# - +90 542 123 45 67
# - 0 (542) 123-45-67

PHONE_PATTERNS = [
    # 05421234567 veya 5421234567 (bitişik)
    r'\b0?5\d{9}\b',
    
    # 0542 123 45 67 veya 542 123 45 67 (boşluklu)
    r'\b0?\s*5\d{2}\s+\d{3}\s+\d{2}\s+\d{2}\b',
    
    # 0542 123 4567 (farklı gruplandırma)
    r'\b0?\s*5\d{2}\s+\d{3}\s+\d{4}\b',
    
    # (542) 123 45 67
    r'\b\(?\s*5\d{2}\s*\)?\s+\d{3}\s+\d{2}\s+\d{2}\b',
    
    # +90 542 123 45 67
    r'\+90\s*5\d{2}\s+\d{3}\s+\d{2}\s+\d{2}\b',
    
    # 0542-123-45-67 (tireli)
    r'\b0?\s*5\d{2}\s*-\s*\d{3}\s*-\s*\d{2}\s*-\s*\d{2}\b',
]


def extract_phone_numbers(text: str) -> List[str]:
    """
    Metinden telefon numaralarını çıkarır.
    
    Args:
        text: Analiz edilecek metin
        
    Returns:
        Bulunan telefon numaralarının listesi (temizlenmiş format)
    """
    found_phones = set()
    
    for pattern in PHONE_PATTERNS:
        matches = re.findall(pattern, text)
        for match in matches:
            # Numarayı temizle: boşluk, tire, parantez kaldır
            cleaned = re.sub(r'[\s\-\(\)\+]', '', match)
            
            # 90 ile başlıyorsa kaldır
            if cleaned.startswith('90'):
                cleaned = cleaned[2:]
            
            # 0 ile başlamıyorsa ekle
            if not cleaned.startswith('0') and len(cleaned) == 10:
                cleaned = '0' + cleaned
            
            # Geçerli Türk cep telefonu mu kontrol et
            if len(cleaned) == 11 and cleaned.startswith('05'):
                # Format: 0542 123 45 67
                formatted = f"{cleaned[:4]} {cleaned[4:7]} {cleaned[7:9]} {cleaned[9:]}"
                found_phones.add(formatted)
    
    return sorted(list(found_phones))


def normalize_phone_number(phone: str) -> str:
    """
    Telefon numarasını standart formata getirir.
    
    Args:
        phone: Ham telefon numarası
        
    Returns:
        Standart format: "0542 123 45 67"
    """
    # Temizle
    cleaned = re.sub(r'[\s\-\(\)\+]', '', phone)
    
    # 90 ile başlıyorsa kaldır
    if cleaned.startswith('90'):
        cleaned = cleaned[2:]
    
    # 0 ile başlamıyorsa ekle
    if not cleaned.startswith('0') and len(cleaned) == 10:
        cleaned = '0' + cleaned
    
    # Format: 0542 123 45 67
    if len(cleaned) == 11 and cleaned.startswith('05'):
        return f"{cleaned[:4]} {cleaned[4:7]} {cleaned[7:9]} {cleaned[9:]}"
    
    return phone  # Geçersizse olduğu gibi döndür


# ==========================================
# TEST FONKSİYONU
# ==========================================

def test_extractors():
    """Test fonksiyonu - modülü doğrula"""
    print("=" * 60)
    print("REGEX EXTRACTORS TEST")
    print("=" * 60)
    
    # İl testi
    test_texts = [
        "Malatyada enkaz altında yardım lazım",
        "Maltayada 3 kişi mahsur",
        "Kahramanmaraş Pazarcık'ta acil yardım",
        "Antepte vinç gerekiyor",
        "Şanlıurfa merkez",
        "Hatay Samandağ acil"
    ]
    
    print("\n🏙️ İL TESPİTİ:")
    print("-" * 60)
    for text in test_texts:
        cities = extract_cities(text)
        print(f"Metin: {text}")
        print(f"Bulunan İller: {cities}\n")
    
    # Telefon testi
    phone_texts = [
        "İletişim: 05429991900",
        "Ara: 5432999900",
        "Tel: 543 299 9999",
        "Telefon: 0543 299 99 00",
        "İletişim: +90 543 299 9900",
        "Ara: (543) 299 9900",
        "Tel: 0542-123-45-67"
    ]
    
    print("\n📞 TELEFON TESPİTİ:")
    print("-" * 60)
    for text in phone_texts:
        phones = extract_phone_numbers(text)
        print(f"Metin: {text}")
        print(f"Bulunan Telefonlar: {phones}\n")
    
    print("=" * 60)
    print("✅ TEST TAMAMLANDI")
    print("=" * 60)


if __name__ == "__main__":
    test_extractors()
