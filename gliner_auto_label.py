# -*- coding: utf-8 -*-
"""
================================================================================
GLiNER İLE OTOMATİK ETİKETLEME
Tüm yardım tweet'lerini GLiNER ile etiketle, sonra BERTurk fine-tune et
================================================================================
"""

import json
import pandas as pd
import os
from tqdm import tqdm
import warnings
warnings.filterwarnings('ignore')

# GLiNER
from gliner import GLiNER

# ============================================================================
# YAPILANDIRMA
# ============================================================================

# Çıkarılacak varlık etiketleri (Türkçe açıklamalar)
ENTITY_LABELS = [
    "adres",           # Tam adres bilgisi
    "şehir",           # İl
    "ilçe",            # İlçe  
    "telefon",         # Telefon numarası
    "kişi adı",        # Kişi ismi
    "barınma ihtiyacı", # Çadır, battaniye, vb.
    "gıda ihtiyacı",   # Su, erzak, mama, vb.
    "tıbbi ihtiyaç",   # İlaç, ambulans, bez, vb.
    "ekipman ihtiyacı", # Vinç, kepçe, jeneratör, vb.
    "durum"            # Enkaz altında, mahsur, vb.
]

# Etiket eşleştirme (GLiNER -> Bizim format)
LABEL_MAPPING = {
    "adres": "ADRES",
    "şehir": "İL",
    "ilçe": "İLÇE",
    "telefon": "TELEFON",
    "kişi adı": "KİŞİ_ADI",
    "barınma ihtiyacı": "BARINMA",
    "gıda ihtiyacı": "GIDA",
    "tıbbi ihtiyaç": "TIBBİ",
    "ekipman ihtiyacı": "EKİPMAN",
    "durum": "DURUM"
}


# ============================================================================
# GLiNER ETİKETLEME
# ============================================================================

class GLiNERLabeler:
    """
    GLiNER ile otomatik NER etiketleme
    """
    
    def __init__(self, model_name="urchade/gliner_multi-v2.1"):
        """
        GLiNER modelini yükle
        
        Modeller:
        - urchade/gliner_multi-v2.1 (çok dilli, Türkçe destekli)
        - urchade/gliner_large-v2.1 (İngilizce, daha güçlü)
        """
        print("=" * 60)
        print("GLiNER MODEL YÜKLEME")
        print("=" * 60)
        
        self.model = GLiNER.from_pretrained(model_name)
        print(f"✓ Model yüklendi: {model_name}")
        
        self.labels = ENTITY_LABELS
        print(f"✓ Etiket sayısı: {len(self.labels)}")
    
    def extract_entities(self, text, threshold=0.3):
        """
        Metinden varlıkları çıkar
        
        Args:
            text: Girdi metni
            threshold: Güven eşiği (0-1)
        
        Returns:
            entities: Çıkarılan varlıklar listesi
        """
        # GLiNER ile tahmin
        entities = self.model.predict_entities(
            text, 
            self.labels,
            threshold=threshold
        )
        
        # Formatı dönüştür
        result = []
        for ent in entities:
            mapped_label = LABEL_MAPPING.get(ent['label'], ent['label'])
            result.append({
                'text': ent['text'],
                'label': mapped_label,
                'start': ent['start'],
                'end': ent['end'],
                'score': ent['score']
            })
        
        return result
    
    def label_dataset(self, texts, threshold=0.3, show_progress=True):
        """
        Veri setini toplu etiketle
        
        Args:
            texts: Tweet listesi
            threshold: Güven eşiği
            show_progress: İlerleme çubuğu göster
        
        Returns:
            labeled_data: Etiketli veri listesi
        """
        print("\n" + "-" * 60)
        print("VERİ SETİ ETİKETLENİYOR")
        print("-" * 60)
        
        labeled_data = []
        
        iterator = tqdm(texts, desc="Etiketleme") if show_progress else texts
        
        for text in iterator:
            entities = self.extract_entities(text, threshold)
            
            if entities:  # En az bir varlık varsa
                labeled_data.append({
                    'text': text,
                    'entities': entities
                })
        
        print(f"\n✓ {len(labeled_data)}/{len(texts)} tweet etiketlendi")
        
        return labeled_data


# ============================================================================
# VERİ YÜKLEME
# ============================================================================

def load_help_tweets():
    """
    Yardım tweet'lerini yükle (Class=1)
    """
    print("=" * 60)
    print("VERİ YÜKLEME")
    print("=" * 60)
    
    data_path = "Dataset_Preprocessed/Deprem_Dataset_Preprocessed.csv"
    
    # Encoding dene
    encodings = ['utf-8-sig', 'utf-8', 'cp1254', 'latin-1']
    df = None
    
    for enc in encodings:
        try:
            df = pd.read_csv(data_path, encoding=enc)
            print(f"✓ Veri yüklendi (encoding: {enc})")
            break
        except:
            continue
    
    if df is None:
        print("❌ Veri yüklenemedi!")
        return []
    
    # Sadece yardım tweet'leri (Class=1)
    help_tweets = df[df['Class'] == 1].copy()
    print(f"✓ Toplam yardım tweet'i: {len(help_tweets)}")
    
    # Orijinal tweet'leri kullan
    text_col = 'Original_Tweets' if 'Original_Tweets' in help_tweets.columns else 'Tweets'
    
    tweets = help_tweets[text_col].dropna().tolist()
    tweets = [str(t) for t in tweets if str(t).strip() and str(t) != 'nan']
    
    print(f"✓ Geçerli tweet sayısı: {len(tweets)}")
    
    return tweets


def save_labeled_data(labeled_data, output_path):
    """
    Etiketli veriyi kaydet
    """
    # Label Studio formatına dönüştür
    label_studio_format = []
    
    for i, item in enumerate(labeled_data):
        annotations = []
        for ent in item['entities']:
            annotations.append({
                'value': {
                    'start': ent['start'],
                    'end': ent['end'],
                    'text': ent['text'],
                    'labels': [ent['label']]
                },
                'type': 'labels',
                'from_name': 'label',
                'to_name': 'text'
            })
        
        label_studio_format.append({
            'id': i,
            'data': {'text': item['text']},
            'annotations': [{'result': annotations}]
        })
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(label_studio_format, f, ensure_ascii=False, indent=2)
    
    print(f"✓ Etiketli veri kaydedildi: {output_path}")
    print(f"  Tweet sayısı: {len(label_studio_format)}")


def show_sample_results(labeled_data, n=5):
    """
    Örnek sonuçları göster
    """
    print("\n" + "=" * 60)
    print("ÖRNEK SONUÇLAR")
    print("=" * 60)
    
    for i, item in enumerate(labeled_data[:n]):
        print(f"\n[{i+1}] {item['text'][:80]}...")
        print("    Varlıklar:")
        for ent in item['entities']:
            print(f"      • {ent['label']}: {ent['text']} ({ent['score']:.2f})")


# ============================================================================
# ANA FONKSİYON
# ============================================================================

def main():
    print("\n" + "=" * 60)
    print("   GLiNER OTOMATİK ETİKETLEME")
    print("=" * 60)
    
    # 1. Tweet'leri yükle
    tweets = load_help_tweets()
    
    if not tweets:
        print("❌ Tweet bulunamadı!")
        return
    
    # 2. GLiNER modelini yükle
    labeler = GLiNERLabeler()
    
    # 3. Tweet'leri etiketle
    labeled_data = labeler.label_dataset(tweets, threshold=0.35)
    
    # 4. Örnek sonuçları göster
    show_sample_results(labeled_data)
    
    # 5. Kaydet
    os.makedirs("gliner_labels", exist_ok=True)
    save_labeled_data(
        labeled_data, 
        "gliner_labels/auto_labeled_tweets.json"
    )
    
    # İstatistikler
    print("\n" + "=" * 60)
    print("İSTATİSTİKLER")
    print("=" * 60)
    
    label_counts = {}
    for item in labeled_data:
        for ent in item['entities']:
            label = ent['label']
            label_counts[label] = label_counts.get(label, 0) + 1
    
    print("\nVarlık Dağılımı:")
    for label, count in sorted(label_counts.items(), key=lambda x: -x[1]):
        print(f"  {label}: {count}")
    
    print("\n" + "=" * 60)
    print("TAMAMLANDI!")
    print("=" * 60)
    print(f"""
Sonraki adım:
  python train_ner_with_gliner_data.py
  
Bu script GLiNER etiketleriyle BERTurk'ü fine-tune edecek.
""")


if __name__ == "__main__":
    main()
