# -*- coding: utf-8 -*-
"""
================================================================================
LABEL STUDIO VERİ HAZIRLAMA
NER etiketleme için yardım tweet'lerini hazırla
================================================================================
"""

import pandas as pd
import json
import os

def prepare_data_for_labeling():
    """
    Sadece yardım tweet'lerini (Class=1) Label Studio formatına çevir
    """
    print("=" * 60)
    print("LABEL STUDIO VERİ HAZIRLAMA")
    print("=" * 60)
    
    # Veri setini oku
    data_path = "Dataset_Preprocessed/Deprem_Dataset_Preprocessed.csv"
    
    encodings = ['utf-8-sig', 'utf-8', 'cp1254', 'latin-1']
    df = None
    for enc in encodings:
        try:
            df = pd.read_csv(data_path, encoding=enc)
            print(f"\n✓ Veri yüklendi (encoding: {enc})")
            break
        except:
            continue
    
    if df is None:
        print("❌ Veri yüklenemedi!")
        return
    
    # Sadece yardım tweet'lerini al (Class=1)
    help_tweets = df[df['Class'] == 1].copy()
    print(f"✓ Toplam yardım tweet'i: {len(help_tweets)}")
    
    # Orijinal tweet'leri kullan (ön işlenmemiş - NER için daha iyi)
    if 'Original_Tweets' in help_tweets.columns:
        text_column = 'Original_Tweets'
    else:
        text_column = 'Tweets'
    
    print(f"✓ Kullanılan sütun: {text_column}")
    
    # Label Studio JSON formatı
    label_studio_data = []
    
    for idx, row in help_tweets.iterrows():
        text = str(row[text_column])
        if text and text != 'nan':
            label_studio_data.append({
                "id": int(row['Column1']) if 'Column1' in row else idx,
                "data": {
                    "text": text
                }
            })
    
    # JSON kaydet
    output_dir = "label_studio_data"
    os.makedirs(output_dir, exist_ok=True)
    
    output_file = f"{output_dir}/tweets_for_labeling.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(label_studio_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n✓ Label Studio verisi kaydedildi: {output_file}")
    print(f"  Toplam tweet: {len(label_studio_data)}")
    
    # Etiketleme için önerilen alt küme (100-150 tweet)
    sample_size = min(150, len(label_studio_data))
    sample_data = label_studio_data[:sample_size]
    
    sample_file = f"{output_dir}/tweets_sample_for_labeling.json"
    with open(sample_file, 'w', encoding='utf-8') as f:
        json.dump(sample_data, f, ensure_ascii=False, indent=2)
    
    print(f"✓ Etiketleme için örnek veri: {sample_file}")
    print(f"  Örnek tweet sayısı: {sample_size}")
    
    # Label Studio config dosyası
    create_label_config(output_dir)
    
    print("\n" + "=" * 60)
    print("LABEL STUDIO KURULUM TALİMATLARI")
    print("=" * 60)
    print("""
1. Label Studio'yu başlat:
   label-studio start

2. Tarayıcıda http://localhost:8080 açılacak

3. Yeni proje oluştur:
   - "Create Project" tıkla
   - Proje adı: "Deprem NER"

4. Labeling Setup:
   - "Custom template" seç
   - Aşağıdaki XML'i yapıştır (label_studio_data/labeling_config.xml)

5. Veri yükle:
   - "Import" tıkla
   - tweets_sample_for_labeling.json dosyasını yükle

6. Etiketlemeye başla!
""")
    print("=" * 60)


def create_label_config(output_dir):
    """
    Label Studio için NER etiketleme konfigürasyonu
    """
    config_xml = """<View>
  <Header value="Deprem Yardım Tweet'i NER Etiketleme"/>
  <Text name="text" value="$text"/>
  
  <Header value="Varlıkları seçin ve metinde işaretleyin:"/>
  
  <Labels name="label" toName="text">
    <!-- KONUM -->
    <Label value="ADRES" background="#FF6B6B" hotkey="a"/>
    <Label value="İL" background="#FF8E8E" hotkey="i"/>
    <Label value="İLÇE" background="#FFB4B4" hotkey="l"/>
    
    <!-- İLETİŞİM -->
    <Label value="TELEFON" background="#4ECDC4" hotkey="t"/>
    <Label value="KİŞİ_ADI" background="#7FDBDA" hotkey="k"/>
    
    <!-- İHTİYAÇ -->
    <Label value="BARINMA" background="#45B7D1" hotkey="b"/>
    <Label value="GIDA" background="#96CEB4" hotkey="g"/>
    <Label value="TIBBİ" background="#DDA0DD" hotkey="m"/>
    <Label value="EKİPMAN" background="#F7DC6F" hotkey="e"/>
    
    <!-- DURUM -->
    <Label value="DURUM" background="#BB8FCE" hotkey="d"/>
  </Labels>
</View>"""
    
    config_file = f"{output_dir}/labeling_config.xml"
    with open(config_file, 'w', encoding='utf-8') as f:
        f.write(config_xml)
    
    print(f"✓ Label Studio config kaydedildi: {config_file}")
    
    # Etiket açıklamaları
    label_guide = """
================================================================================
ETİKETLEME REHBERİ
================================================================================

KONUM VARLIKLARI:
-----------------
• ADRES: Tam adres bilgisi
  Örnek: "Odabaşı Mah. Atatürk Cad. No:33 Kat:5"
  
• İL: İl adı
  Örnek: "Hatay", "Kahramanmaraş", "Adıyaman", "Gaziantep"
  
• İLÇE: İlçe adı
  Örnek: "Samandağ", "Antakya", "Türkoğlu", "Besni"

İLETİŞİM VARLIKLARI:
--------------------
• TELEFON: Telefon numarası
  Örnek: "05435379496", "+90 539 248 9403", "0539 693 27 99"
  
• KİŞİ_ADI: Kişi adı soyadı
  Örnek: "Batuhan Batur", "Elif Koyuncuoğlu", "Mehmet Altay"

İHTİYAÇ VARLIKLARI:
-------------------
• BARINMA: Barınma ihtiyaçları
  Örnek: "çadır", "battaniye", "ısıtıcı", "yatak", "mont"
  
• GIDA: Gıda ihtiyaçları
  Örnek: "su", "erzak", "mama", "bebek maması", "gıda"
  
• TIBBİ: Tıbbi ihtiyaçlar
  Örnek: "ilaç", "ambulans", "doktor", "öksürük şurubu", "bez"
  
• EKİPMAN: Kurtarma ekipmanları
  Örnek: "vinç", "kepçe", "ekskavatör", "kurtarma ekibi", "AFAD"

DURUM VARLIKLARI:
-----------------
• DURUM: Mevcut durum bilgisi
  Örnek: "enkaz altında", "ses var", "yaralı", "mahsur kaldı"

================================================================================
KISA YOLLAR:
================================================================================
a = ADRES    i = İL       l = İLÇE
t = TELEFON  k = KİŞİ_ADI
b = BARINMA  g = GIDA     m = TIBBİ    e = EKİPMAN
d = DURUM
================================================================================
"""
    
    guide_file = f"{output_dir}/etiketleme_rehberi.txt"
    with open(guide_file, 'w', encoding='utf-8') as f:
        f.write(label_guide)
    
    print(f"✓ Etiketleme rehberi kaydedildi: {guide_file}")


if __name__ == "__main__":
    prepare_data_for_labeling()
