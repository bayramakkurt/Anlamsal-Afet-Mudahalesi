# -*- coding: utf-8 -*-
"""
NER EĞİTİMİ - AUGMENTED VERİ İLE
"""

import json
import pandas as pd
import numpy as np
import os
import warnings
warnings.filterwarnings('ignore')

from collections import Counter

try:
    import torch
    from transformers import (
        AutoTokenizer, AutoModelForTokenClassification,
        TrainingArguments, Trainer, DataCollatorForTokenClassification
    )
    from datasets import Dataset
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

# Etiket eşleştirme
LABEL_MAP = {
    'IL': 'İL', 'ILCE': 'İLÇE', 'ADRES_DETAY': 'ADRES',
    'ISIM': 'KİŞİ_ADI', 'TELEFON': 'TELEFON',
    'IHTIYAC_BARINMA': 'BARINMA', 'IHTIYAC_GIDA': 'GIDA',
    'IHTIYAC_SAGLIK': 'TIBBİ', 'IHTIYAC_KURTARMA': 'EKİPMAN',
    'DURUM': 'DURUM'
}

ENTITY_LABELS = ['O', 'B-ADRES', 'I-ADRES', 'B-İL', 'I-İL', 'B-İLÇE', 'I-İLÇE',
    'B-TELEFON', 'I-TELEFON', 'B-KİŞİ_ADI', 'I-KİŞİ_ADI', 'B-BARINMA', 'I-BARINMA',
    'B-GIDA', 'I-GIDA', 'B-TIBBİ', 'I-TIBBİ', 'B-EKİPMAN', 'I-EKİPMAN', 'B-DURUM', 'I-DURUM']

LABEL2ID = {l: i for i, l in enumerate(ENTITY_LABELS)}
ID2LABEL = {i: l for i, l in enumerate(ENTITY_LABELS)}

def load_tweets():
    """Tweet'leri yükle"""
    encodings = ['utf-16', 'utf-16-le', 'utf-8', 'utf-8-sig', 'latin-1', 'cp1254']
    df = None
    for enc in encodings:
        try:
            df = pd.read_csv("Dataset_Preprocessed/Deprem_Dataset_Preprocessed.csv", encoding=enc)
            print(f"✓ CSV dosyası '{enc}' encoding ile okundu")
            break
        except:
            continue
    
    if df is None:
        raise Exception("CSV dosyası okunamadı!")
    
    tweets = {}
    for _, row in df.iterrows():
        tweet_id = row['Column1'] if 'Column1' in df.columns else row.get('id', row.name)
        text = row['Original_Tweets'] if 'Original_Tweets' in df.columns else row['Tweets']
        tweets[int(tweet_id)] = text
    return tweets

def load_augmented_labels():
    """Augmented etiketleri yükle"""
    with open("label_studio_data/augmented-ner.json", 'r', encoding='utf-8') as f:
        return json.load(f)

def find_entity_spans(text, entity_values, label):
    """Metinde entity pozisyonlarını bul"""
    spans = []
    text_lower = text.lower()
    for val in entity_values:
        if not val:
            continue
        val_str = str(val).lower()
        start = text_lower.find(val_str)
        if start != -1:
            spans.append({'start': start, 'end': start + len(val_str), 'label': label, 'text': str(val)})
    return spans

def prepare_training_data(tweets, labels):
    """Eğitim verisi hazırla"""
    print("=" * 60)
    print("VERİ HAZIRLAMA")
    print("=" * 60)
    
    training_data = []
    label_counts = Counter()
    
    for item in labels:
        # Sentetik veri mi kontrol et
        if 'text' in item and item['text']:
            text = item['text']
        else:
            tweet_id = item.get('id')
            if isinstance(tweet_id, str) and tweet_id.startswith('synthetic_'):
                continue
            if tweet_id not in tweets:
                continue
            text = str(tweets[tweet_id])
        
        if not text or text == 'nan':
            continue
        
        all_spans = []
        for old_label, values in item.get('entities', {}).items():
            new_label = LABEL_MAP.get(old_label)
            if new_label and values:
                spans = find_entity_spans(text, values, new_label)
                all_spans.extend(spans)
                for s in spans:
                    label_counts[new_label] += 1
        
        if all_spans:
            all_spans.sort(key=lambda x: x['start'])
            training_data.append({'text': text, 'entities': all_spans})
    
    print(f"✓ {len(training_data)} tweet hazırlandı")
    print("\n📊 Varlık Dağılımı:")
    for label, count in label_counts.most_common():
        print(f"   {label}: {count}")
    
    return training_data

def tokenize_and_align(text, entities, tokenizer, max_length=128):
    """Tokenize ve etiket hizala"""
    encoding = tokenizer(text, truncation=True, max_length=max_length, 
                         padding='max_length', return_offsets_mapping=True)
    
    offset_mapping = encoding['offset_mapping']
    labels = []
    
    for start, end in offset_mapping:
        if start == 0 and end == 0:
            labels.append(-100)
            continue
        
        label = 'O'
        for ent in entities:
            if start >= ent['start'] and end <= ent['end']:
                label = f"B-{ent['label']}" if start == ent['start'] else f"I-{ent['label']}"
                break
            elif start < ent['end'] and end > ent['start']:
                label = f"B-{ent['label']}" if start <= ent['start'] else f"I-{ent['label']}"
                break
        
        labels.append(LABEL2ID.get(label, 0))
    
    return {'input_ids': encoding['input_ids'], 
            'attention_mask': encoding['attention_mask'], 'labels': labels}

def train_model(training_data, epochs=20, batch_size=16, lr=3e-5):
    """Model eğit"""
    print("\n" + "=" * 60)
    print("MODEL EĞİTİMİ")
    print("=" * 60)
    
    model_name = "dbmdz/bert-base-turkish-cased"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    
    # Dataset oluştur
    print("Dataset hazırlanıyor...")
    all_data = [tokenize_and_align(d['text'], d['entities'], tokenizer) for d in training_data]
    dataset = Dataset.from_dict({
        'input_ids': [d['input_ids'] for d in all_data],
        'attention_mask': [d['attention_mask'] for d in all_data],
        'labels': [d['labels'] for d in all_data]
    }).train_test_split(test_size=0.1, seed=42)
    
    print(f"✓ Train: {len(dataset['train'])}, Test: {len(dataset['test'])}")
    
    # Model
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"✓ Device: {device}")
    
    model = AutoModelForTokenClassification.from_pretrained(
        model_name, num_labels=len(ENTITY_LABELS), id2label=ID2LABEL, 
        label2id=LABEL2ID, ignore_mismatched_sizes=True
    ).to(device)
    
    # Training
    args = TrainingArguments(
        output_dir='./ner_results',
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=lr,
        weight_decay=0.01,
        warmup_ratio=0.1,
        eval_strategy='epoch',
        save_strategy='epoch',
        load_best_model_at_end=True,
        metric_for_best_model='eval_loss',
        logging_steps=50,
        report_to='none',
        fp16=torch.cuda.is_available(),
        gradient_accumulation_steps=2
    )
    
    def compute_metrics(p):
        preds = np.argmax(p.predictions, axis=2)
        labels = p.label_ids
        correct = entity_correct = entity_total = total = 0
        for pred, label in zip(preds, labels):
            for p_, l in zip(pred, label):
                if l != -100:
                    total += 1
                    if p_ == l: correct += 1
                    if l > 0:
                        entity_total += 1
                        if p_ == l: entity_correct += 1
        return {'accuracy': correct/total if total else 0, 
                'entity_accuracy': entity_correct/entity_total if entity_total else 0}
    
    trainer = Trainer(
        model=model, 
        args=args, 
        train_dataset=dataset['train'],
        eval_dataset=dataset['test'], 
        tokenizer=tokenizer,
        data_collator=DataCollatorForTokenClassification(tokenizer),
        compute_metrics=compute_metrics
    )
    
    print("\n🚀 Eğitim başlıyor...")
    trainer.train()
    
    results = trainer.evaluate()
    print(f"\n📊 Sonuçlar:")
    print(f"   Loss: {results['eval_loss']:.4f}")
    print(f"   Accuracy: {results['eval_accuracy']:.2%}")
    print(f"   Entity Accuracy: {results['eval_entity_accuracy']:.2%}")
    
    # Kaydet
    os.makedirs("saved_models/ner_model", exist_ok=True)
    model.save_pretrained("saved_models/ner_model")
    tokenizer.save_pretrained("saved_models/ner_model")
    print("\n✓ Model kaydedildi: saved_models/ner_model/")
    
    return model, tokenizer

def main():
    print("\n" + "=" * 60)
    print("   NER MODELİ EĞİTİMİ - AUGMENTED VERİ")
    print("=" * 60)
    
    tweets = load_tweets()
    labels = load_augmented_labels()
    
    print(f"✓ {len(tweets)} tweet, {len(labels)} etiket yüklendi")
    
    training_data = prepare_training_data(tweets, labels)
    
    if len(training_data) < 10:
        print("❌ Yeterli eğitim verisi yok!")
        return
    
    train_model(training_data, epochs=20, batch_size=16)
    
    print("\n" + "=" * 60)
    print("✅ EĞİTİM TAMAMLANDI!")
    print("   Test için: python test_ner.py")
    print("=" * 60)

if __name__ == "__main__":
    main()
