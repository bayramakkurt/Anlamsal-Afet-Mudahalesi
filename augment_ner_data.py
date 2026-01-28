# -*- coding: utf-8 -*-
"""
NER DATA AUGMENTATION - Eğitim verisini çoğalt
"""

import json
import random
import re
from copy import deepcopy

# Türkiye illeri ve deprem bölgesi ilçeleri
ILLER = [
    "Hatay", "Kahramanmaraş", "Adıyaman", "Gaziantep", "Malatya", 
    "Diyarbakır", "Şanlıurfa", "Osmaniye", "Kilis", "Adana",
    "Elazığ", "Tunceli", "Bingöl", "Muş", "Batman"
]

ILCELER = {
    "Hatay": ["Antakya", "İskenderun", "Samandağ", "Defne", "Arsuz", "Kırıkhan", "Reyhanlı", "Altınözü"],
    "Kahramanmaraş": ["Dulkadiroğlu", "Onikişubat", "Pazarcık", "Elbistan", "Türkoğlu", "Göksun"],
    "Adıyaman": ["Merkez", "Besni", "Gölbaşı", "Kahta", "Gerger", "Çelikhan"],
    "Gaziantep": ["Şahinbey", "Şehitkamil", "Nurdağı", "İslahiye", "Nizip", "Araban"],
    "Malatya": ["Battalgazi", "Yeşilyurt", "Doğanşehir", "Akçadağ", "Darende"],
    "Diyarbakır": ["Bağlar", "Kayapınar", "Sur", "Yenişehir", "Bismil"],
    "Osmaniye": ["Merkez", "Kadirli", "Düziçi", "Bahçe", "Toprakkale"],
    "Adana": ["Seyhan", "Çukurova", "Yüreğir", "Ceyhan", "Kozan", "İmamoğlu"]
}

# İhtiyaç türleri
BARINMA = ["çadır", "battaniye", "yatak", "uyku tulumu", "mont", "kıyafet", "giysi", "yorgan", "şilte", "barınma"]
GIDA = ["su", "yemek", "ekmek", "gıda", "erzak", "mama", "süt", "yiyecek", "içecek", "konserve"]
TIBBI = ["ilaç", "sargı", "doktor", "ambulans", "tıbbi malzeme", "yaralı", "sağlık ekibi", "hastane", "ağrı kesici"]
EKIPMAN = ["vinç", "kepçe", "iş makinesi", "jeneratör", "arama köpeği", "kurtarma ekibi", "kaldırma aleti", "kazma", "kürek"]
DURUM = ["enkaz altında", "mahsur", "yıkıldı", "göçtü", "acil", "kurtarılmayı bekliyor", "yaralı", "hayat belirtisi"]

# İsimler
ISIMLER = ["Ahmet", "Mehmet", "Ali", "Mustafa", "Hasan", "Hüseyin", "Fatma", "Ayşe", "Zeynep", "Hatice", "Emine", "Elif"]
SOYISIMLER = ["Yılmaz", "Kaya", "Demir", "Çelik", "Şahin", "Yıldız", "Özdemir", "Aydın", "Arslan", "Doğan", "Koç", "Kurt"]

# Mahalle isimleri
MAHALLELER = ["Varlık", "Cumhuriyet", "Fatih", "Yenişehir", "Kültür", "Bahçelievler", "Yeşilyurt", "Kurtuluş", "İstiklal", "Zafer"]

def load_labeled_data():
    """Etiketli veriyi yükle"""
    with open("label_studio_data/labeled-ner.json", "r", encoding="utf-8") as f:
        return json.load(f)

def augment_location(item):
    """İl ve ilçe değiştir"""
    augmented = []
    entities = item.get('entities', {})
    
    # Mevcut il/ilçe varsa değiştir
    current_il = entities.get('IL', [])
    current_ilce = entities.get('ILCE', [])
    
    if current_il or current_ilce:
        for _ in range(3):  # Her biri için 3 varyant
            new_item = deepcopy(item)
            new_il = random.choice(ILLER)
            new_ilce = random.choice(ILCELER.get(new_il, ["Merkez"]))
            
            if current_il:
                new_item['entities']['IL'] = [new_il]
            if current_ilce:
                new_item['entities']['ILCE'] = [new_ilce]
            
            augmented.append(new_item)
    
    return augmented

def augment_needs(item):
    """İhtiyaç türlerini değiştir"""
    augmented = []
    entities = item.get('entities', {})
    
    need_mappings = {
        'IHTIYAC_BARINMA': BARINMA,
        'IHTIYAC_GIDA': GIDA,
        'IHTIYAC_SAGLIK': TIBBI,
        'IHTIYAC_KURTARMA': EKIPMAN
    }
    
    for need_type, alternatives in need_mappings.items():
        if need_type in entities and entities[need_type]:
            for _ in range(2):
                new_item = deepcopy(item)
                new_item['entities'][need_type] = [random.choice(alternatives)]
                augmented.append(new_item)
    
    return augmented

def augment_names(item):
    """İsimleri değiştir"""
    augmented = []
    entities = item.get('entities', {})
    
    if 'ISIM' in entities and entities['ISIM']:
        for _ in range(2):
            new_item = deepcopy(item)
            new_name = f"{random.choice(ISIMLER)} {random.choice(SOYISIMLER)}"
            new_item['entities']['ISIM'] = [new_name]
            augmented.append(new_item)
    
    return augmented

def augment_phone(item):
    """Telefon numarası değiştir"""
    augmented = []
    entities = item.get('entities', {})
    
    if 'TELEFON' in entities and entities['TELEFON']:
        for _ in range(2):
            new_item = deepcopy(item)
            # Rastgele telefon
            prefix = random.choice(["0532", "0533", "0535", "0542", "0543", "0505", "0506"])
            number = ''.join([str(random.randint(0, 9)) for _ in range(7)])
            new_item['entities']['TELEFON'] = [f"{prefix}{number}"]
            augmented.append(new_item)
    
    return augmented

def generate_synthetic_tweets():
    """Sentetik tweet'ler oluştur"""
    synthetic = []
    
    templates = [
        # Konum + İhtiyaç
        ("{il} {ilce}'de {ihtiyac} ihtiyacı var acil", 
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 'IHTIYAC_BARINMA': ['{ihtiyac}']}),
        
        # Konum + Durum + Kişi sayısı
        ("{il} {ilce} {mahalle} Mahallesi'nde {sayi} kişi enkaz altında",
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 'ADRES_DETAY': ['{mahalle} Mahallesi'], 'DURUM': ['enkaz altında']}),
        
        # İsim + Konum + Durum
        ("{isim} {soyisim} {il}'de mahsur kaldı yardım lazım",
         {'ISIM': ['{isim} {soyisim}'], 'IL': ['{il}'], 'DURUM': ['mahsur kaldı']}),
        
        # Konum + Telefon + İhtiyaç
        ("{il} {ilce}'de {ihtiyac} lazım tel: {tel}",
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 'IHTIYAC_GIDA': ['{ihtiyac}'], 'TELEFON': ['{tel}']}),
        
        # Konum + Ekipman
        ("{il} {ilce}'de {ekipman} gerekiyor acil",
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 'IHTIYAC_KURTARMA': ['{ekipman}']}),
        
        # Konum + Tıbbi
        ("{il}'de yaralılar için {tibbi} lazım",
         {'IL': ['{il}'], 'IHTIYAC_SAGLIK': ['{tibbi}']}),
        
        # Detaylı adres
        ("{il} {ilce} {mahalle} Mahallesi {sokak}. sokak no:{no} enkaz altında aile var",
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 
          'ADRES_DETAY': ['{mahalle} Mahallesi {sokak}. sokak no:{no}'], 'DURUM': ['enkaz altında']}),
        
        # Çoklu ihtiyaç
        ("{il} {ilce}'de {barinma} ve {gida} ihtiyacı var",
         {'IL': ['{il}'], 'ILCE': ['{ilce}'], 'IHTIYAC_BARINMA': ['{barinma}'], 'IHTIYAC_GIDA': ['{gida}']}),
    ]
    
    for _ in range(200):  # 200 sentetik tweet
        template, entity_template = random.choice(templates)
        
        il = random.choice(ILLER)
        ilce = random.choice(ILCELERS.get(il, ["Merkez"]))
        
        values = {
            'il': il,
            'ilce': ilce,
            'mahalle': random.choice(MAHALLELER),
            'isim': random.choice(ISIMLER),
            'soyisim': random.choice(SOYISIMLER),
            'ihtiyac': random.choice(BARINMA),
            'barinma': random.choice(BARINMA),
            'gida': random.choice(GIDA),
            'tibbi': random.choice(TIBBI),
            'ekipman': random.choice(EKIPMAN),
            'tel': f"0{random.randint(530,549)}{random.randint(1000000,9999999)}",
            'sayi': random.randint(1, 10),
            'sokak': random.randint(1, 50),
            'no': random.randint(1, 100)
        }
        
        # Template'i doldur
        text = template.format(**values)
        
        # Entity'leri güncelle
        entities = {}
        for key, vals in entity_template.items():
            entities[key] = [v.format(**values) for v in vals]
        
        synthetic.append({
            'id': f"synthetic_{len(synthetic)}",
            'entities': entities,
            'text': text  # Sentetik için text'i de ekle
        })
    
    return synthetic

def main():
    print("=" * 60)
    print("   NER DATA AUGMENTATION")
    print("=" * 60)
    
    # Orijinal veriyi yükle
    original_data = load_labeled_data()
    print(f"✓ Orijinal veri: {len(original_data)} örnek")
    
    augmented_data = list(original_data)  # Orijinal veriyle başla
    
    # Her örnek için augmentation uygula
    for item in original_data:
        augmented_data.extend(augment_location(item))
        augmented_data.extend(augment_needs(item))
        augmented_data.extend(augment_names(item))
        augmented_data.extend(augment_phone(item))
    
    print(f"✓ Augmentation sonrası: {len(augmented_data)} örnek")
    
    # Sentetik veri ekle
    synthetic = generate_synthetic_tweets()
    augmented_data.extend(synthetic)
    
    print(f"✓ Sentetik veri eklendi: +{len(synthetic)} örnek")
    print(f"✓ Toplam: {len(augmented_data)} örnek")
    
    # Kaydet
    output_path = "label_studio_data/augmented-ner.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(augmented_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ Augmented veri kaydedildi: {output_path}")
    print("\nŞimdi 'python train_ner_augmented.py' ile yeniden eğitebilirsiniz.")

# ILCELERS dict'i düzelt
ILCELERS = ILCELER

if __name__ == "__main__":
    main()
