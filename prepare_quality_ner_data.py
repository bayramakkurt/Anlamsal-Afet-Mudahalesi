# -*- coding: utf-8 -*-
"""
Daha iyi NER etiketleme verisi - telefon ve adres içeren tweet'ler öncelikli
"""

import pandas as pd
import json
import os
import re

print("=" * 60)
print("KALİTELİ NER VERİSİ HAZIRLAMA")
print("=" * 60)

# Veri setini oku
data_path = "Dataset_Preprocessed/Deprem_Dataset_Preprocessed.csv"
df = pd.read_csv(data_path, encoding='cp1254')

# Sadece yardım tweet'leri
help_df = df[df['Class'] == 1].copy()
print(f"\nToplam yardım tweet'i: {len(help_df)}")

# Original_Tweets sütununu kullan
text_col = 'Original_Tweets' if 'Original_Tweets' in help_df.columns else 'Tweets'

# Telefon numarası içeren tweet'ler
phone_pattern = r'05\d{2}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}'
has_phone = help_df[help_df[text_col].str.contains(phone_pattern, na=False, regex=True)]
print(f"Telefon içeren: {len(has_phone)}")

# Adres kelimeleri içeren
address_keywords = ['mahalle', 'mah.', 'sokak', 'sok.', 'cadde', 'cad.', 'bulvar', 'no:', 'kat', 'daire']
address_pattern = '|'.join(address_keywords)
has_address = help_df[help_df[text_col].str.lower().str.contains(address_pattern, na=False)]
print(f"Adres içeren: {len(has_address)}")

# İhtiyaç kelimeleri
need_keywords = ['çadır', 'cadir', 'battaniye', 'erzak', 'su', 'mama', 'ilaç', 'ilac', 'ambulans', 'vinç', 'vinc', 'kepçe', 'kepce']
need_pattern = '|'.join(need_keywords)
has_need = help_df[help_df[text_col].str.lower().str.contains(need_pattern, na=False)]
print(f"İhtiyaç içeren: {len(has_need)}")

# Durum kelimeleri
status_keywords = ['enkaz', 'mahsur', 'yaralı', 'yarali', 'ses var', 'kurtarın', 'kurtarin']
status_pattern = '|'.join(status_keywords)
has_status = help_df[help_df[text_col].str.lower().str.contains(status_pattern, na=False)]
print(f"Durum içeren: {len(has_status)}")

# Öncelik sırası: Telefon + Adres > Telefon > Adres > İhtiyaç > Diğer
priority_tweets = []
added_ids = set()

# 1. Telefon + Adres olanlar (en değerli)
phone_and_address = has_phone[has_phone[text_col].str.lower().str.contains(address_pattern, na=False)]
for _, row in phone_and_address.iterrows():
    if row['Column1'] not in added_ids and len(priority_tweets) < 50:
        priority_tweets.append(row)
        added_ids.add(row['Column1'])
print(f"\nTelefon + Adres: {len(priority_tweets)}")

# 2. Sadece telefon
for _, row in has_phone.iterrows():
    if row['Column1'] not in added_ids and len(priority_tweets) < 80:
        priority_tweets.append(row)
        added_ids.add(row['Column1'])
print(f"+ Telefon: {len(priority_tweets)}")

# 3. Adres + İhtiyaç
address_and_need = has_address[has_address[text_col].str.lower().str.contains(need_pattern, na=False)]
for _, row in address_and_need.iterrows():
    if row['Column1'] not in added_ids and len(priority_tweets) < 100:
        priority_tweets.append(row)
        added_ids.add(row['Column1'])
print(f"+ Adres + İhtiyaç: {len(priority_tweets)}")

# 4. Durum içerenler
for _, row in has_status.iterrows():
    if row['Column1'] not in added_ids and len(priority_tweets) < 120:
        priority_tweets.append(row)
        added_ids.add(row['Column1'])
print(f"+ Durum: {len(priority_tweets)}")

# 5. Kalan ihtiyaç içerenler
for _, row in has_need.iterrows():
    if row['Column1'] not in added_ids and len(priority_tweets) < 150:
        priority_tweets.append(row)
        added_ids.add(row['Column1'])
print(f"+ İhtiyaç: {len(priority_tweets)}")

# Label Studio formatı
label_studio_data = []
for row in priority_tweets:
    text = str(row[text_col])
    if text and text != 'nan':
        label_studio_data.append({
            "id": int(row['Column1']),
            "data": {
                "text": text
            }
        })

# Kaydet
output_dir = "label_studio_data"
os.makedirs(output_dir, exist_ok=True)

output_file = f"{output_dir}/tweets_quality_sample.json"
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(label_studio_data, f, ensure_ascii=False, indent=2)

print(f"\n✓ Kaliteli örnek kaydedildi: {output_file}")
print(f"  Tweet sayısı: {len(label_studio_data)}")

# İlk 5 örneği göster
print("\n" + "=" * 60)
print("ÖRNEK TWEET'LER (Telefon + Adres İçeren)")
print("=" * 60)
for i, item in enumerate(label_studio_data[:5], 1):
    print(f"\n[{i}] {item['data']['text'][:200]}...")

print("\n" + "=" * 60)
print("BU DOSYAYI LABEL STUDIO'YA YÜKLE!")
print(f"Dosya: {output_file}")
print("=" * 60)
