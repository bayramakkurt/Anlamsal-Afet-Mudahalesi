# -*- coding: utf-8 -*-
"""
İki veri setini birleştirme scripti
"""

import pandas as pd

def main():
    print("=" * 60)
    print("Veri Setlerini Birleştirme")
    print("=" * 60)
    
    # Dosyaları oku (farklı encoding'ler)
    print("\n[1] Dosyalar okunuyor...")
    
    # dataset.csv UTF-8 with BOM
    df1 = pd.read_csv("dataset.csv", encoding='utf-8-sig')
    print(f"    dataset.csv: {len(df1)} satır")
    
    # Deprem_Dataset.csv cp1254 (Windows Türkçe)
    df2 = pd.read_csv("Deprem_Dataset.csv", encoding='cp1254')
    print(f"    Deprem_Dataset.csv: {len(df2)} satır")
    
    # Birleştir
    print("\n[2] Veri setleri birleştiriliyor...")
    merged_df = pd.concat([df1, df2], ignore_index=True)
    
    # Index'i yeniden oluştur
    merged_df['Column1'] = range(len(merged_df))
    
    print(f"    Toplam satır: {len(merged_df)}")
    
    # Kaydet
    output_file = "Merged_Dataset.csv"
    merged_df.to_csv(output_file, index=False, encoding='cp1254')
    print(f"\n[3] Dosya kaydedildi: {output_file}")
    
    # İstatistikler
    print("\n" + "=" * 60)
    print("İSTATİSTİKLER")
    print("=" * 60)
    print(f"Class 0 (Alakasız): {len(merged_df[merged_df['Class'] == 0])} tweet")
    print(f"Class 1 (Alakalı):  {len(merged_df[merged_df['Class'] == 1])} tweet")
    print(f"Toplam:             {len(merged_df)} tweet")
    print("=" * 60)

if __name__ == "__main__":
    main()
