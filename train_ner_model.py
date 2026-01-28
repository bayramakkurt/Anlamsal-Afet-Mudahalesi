# -*- coding: utf-8 -*-
"""
================================================================================
NER MODELİ EĞİTİMİ - DÜZELTİLMİŞ VERSİYON
Label Studio'dan export edilen veri ile NER modeli eğitimi
================================================================================
"""

import json
import numpy as np
import os
import re
import warnings
warnings.filterwarnings('ignore')

from collections import Counter

# Transformers
try:
    import torch
    from transformers import (
        AutoTokenizer,
        AutoModelForTokenClassification,
        TrainingArguments,
        Trainer,
        DataCollatorForTokenClassification
    )
    from datasets import Dataset
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    print("⚠️ Transformers kütüphanesi yüklü değil.")


# ============================================================================
# YAPILANDIRMA
# ============================================================================

ENTITY_LABELS = [
    'O',
    'B-ADRES', 'I-ADRES',
    'B-İL', 'I-İL',
    'B-İLÇE', 'I-İLÇE',
    'B-TELEFON', 'I-TELEFON',
    'B-KİŞİ_ADI', 'I-KİŞİ_ADI',
    'B-BARINMA', 'I-BARINMA',
    'B-GIDA', 'I-GIDA',
    'B-TIBBİ', 'I-TIBBİ',
    'B-EKİPMAN', 'I-EKİPMAN',
    'B-DURUM', 'I-DURUM'
]

LABEL2ID = {label: i for i, label in enumerate(ENTITY_LABELS)}
ID2LABEL = {i: label for i, label in enumerate(ENTITY_LABELS)}


# ============================================================================
# VERİ İŞLEME - DÜZELTİLMİŞ
# ============================================================================

def load_label_studio_data(json_path):
    """Label Studio JSON formatını oku ve işle"""
    print("=" * 60)
    print("VERİ YÜKLEME")
    print("=" * 60)
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    print(f"✓ {len(data)} annotation yüklendi")
    
    processed_data = []
    
    for item in data:
        text = item['data']['text']
        annotations = item.get('annotations', [])
        
        if not annotations:
            continue
        
        result = annotations[0].get('result', [])
        
        entities = []
        for r in result:
            if r['type'] == 'labels':
                value = r['value']
                entities.append({
                    'start': value['start'],
                    'end': value['end'],
                    'label': value['labels'][0],
                    'text': value['text']
                })
        
        if entities:
            # Entityleri başlangıç pozisyonuna göre sırala
            entities.sort(key=lambda x: x['start'])
            processed_data.append({
                'text': text,
                'entities': entities
            })
    
    print(f"✓ {len(processed_data)} tweet işlendi")
    
    # İstatistikler
    all_labels = []
    for item in processed_data:
        for ent in item['entities']:
            all_labels.append(ent['label'])
    
    print("\n📊 Varlık Dağılımı:")
    for label, count in Counter(all_labels).most_common():
        print(f"   {label}: {count}")
    
    return processed_data


def tokenize_and_align_labels(text, entities, tokenizer, max_length=128):
    """
    Metni tokenize et ve entity etiketlerini hizala
    DÜZELTİLMİŞ: Karakter-token eşleştirmesi doğru yapılıyor
    """
    # Tokenize with offset mapping
    encoding = tokenizer(
        text,
        truncation=True,
        max_length=max_length,
        padding='max_length',
        return_offsets_mapping=True
    )
    
    offset_mapping = encoding['offset_mapping']
    labels = []
    
    for idx, (start, end) in enumerate(offset_mapping):
        # Special tokens ([CLS], [SEP], [PAD])
        if start == 0 and end == 0:
            labels.append(-100)
            continue
        
        # Bu token hangi entity'ye ait?
        token_label = 'O'
        
        for ent in entities:
            ent_start = ent['start']
            ent_end = ent['end']
            ent_label = ent['label']
            
            # Token entity içinde mi?
            if start >= ent_start and end <= ent_end:
                # Token tamamen entity içinde
                if start == ent_start:
                    token_label = f"B-{ent_label}"
                else:
                    token_label = f"I-{ent_label}"
                break
            elif start < ent_end and end > ent_start:
                # Kısmi örtüşme
                if start <= ent_start:
                    token_label = f"B-{ent_label}"
                else:
                    token_label = f"I-{ent_label}"
                break
        
        labels.append(LABEL2ID.get(token_label, 0))
    
    return {
        'input_ids': encoding['input_ids'],
        'attention_mask': encoding['attention_mask'],
        'labels': labels
    }


def prepare_dataset(processed_data, tokenizer, max_length=128):
    """HuggingFace Dataset formatına dönüştür - DÜZELTİLMİŞ"""
    print("\n" + "-" * 60)
    print("DATASET HAZIRLAMA")
    print("-" * 60)
    
    all_input_ids = []
    all_attention_masks = []
    all_labels = []
    
    # Debug: İlk birkaç örneği kontrol et
    debug_count = 0
    
    for item in processed_data:
        result = tokenize_and_align_labels(
            item['text'], 
            item['entities'], 
            tokenizer, 
            max_length
        )
        
        all_input_ids.append(result['input_ids'])
        all_attention_masks.append(result['attention_mask'])
        all_labels.append(result['labels'])
        
        # Debug: İlk 2 örneği göster
        if debug_count < 2:
            print(f"\n  Örnek {debug_count + 1}:")
            print(f"  Text: {item['text'][:80]}...")
            print(f"  Entities: {[e['label'] for e in item['entities']]}")
            
            # Entity olmayan etiket sayısı
            non_o_labels = [l for l in result['labels'] if l > 0]
            print(f"  Non-O Labels: {len(non_o_labels)}")
            debug_count += 1
    
    dataset = Dataset.from_dict({
        'input_ids': all_input_ids,
        'attention_mask': all_attention_masks,
        'labels': all_labels
    })
    
    print(f"\n✓ Dataset hazır: {len(dataset)} örnek")
    
    return dataset


# ============================================================================
# MODEL EĞİTİMİ
# ============================================================================

def train_ner_model(dataset, model_name="dbmdz/bert-base-turkish-cased", 
                    epochs=10, batch_size=8, lr=3e-5):
    """NER modelini eğit - İYİLEŞTİRİLMİŞ"""
    print("\n" + "=" * 60)
    print("NER MODEL EĞİTİMİ")
    print("=" * 60)
    
    if not TRANSFORMERS_AVAILABLE:
        print("❌ Transformers yüklü değil!")
        return None, None
    
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"✓ Cihaz: {device}")
    
    # Tokenizer and model
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForTokenClassification.from_pretrained(
        model_name,
        num_labels=len(ENTITY_LABELS),
        id2label=ID2LABEL,
        label2id=LABEL2ID,
        ignore_mismatched_sizes=True
    )
    model.to(device)
    
    print(f"✓ Model yüklendi: {model_name}")
    print(f"✓ Etiket sayısı: {len(ENTITY_LABELS)}")
    
    # Train/test split
    dataset = dataset.train_test_split(test_size=0.15, seed=42)
    train_dataset = dataset['train']
    eval_dataset = dataset['test']
    
    print(f"✓ Train: {len(train_dataset)}, Test: {len(eval_dataset)}")
    
    # Data collator
    data_collator = DataCollatorForTokenClassification(tokenizer=tokenizer)
    
    # Training arguments - İYİLEŞTİRİLMİŞ
    training_args = TrainingArguments(
        output_dir='./ner_results',
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        learning_rate=lr,
        weight_decay=0.01,
        warmup_ratio=0.1,  # Warmup eklendi
        eval_strategy='epoch',
        save_strategy='epoch',
        load_best_model_at_end=True,
        metric_for_best_model='eval_loss',
        logging_steps=10,
        report_to='none',
        fp16=torch.cuda.is_available()
    )
    
    # Metrics
    def compute_metrics(eval_pred):
        predictions, labels = eval_pred
        predictions = np.argmax(predictions, axis=2)
        
        true_labels = []
        pred_labels = []
        
        for pred, label in zip(predictions, labels):
            for p, l in zip(pred, label):
                if l != -100:
                    true_labels.append(l)
                    pred_labels.append(p)
        
        # Token accuracy
        correct = sum(1 for p, l in zip(pred_labels, true_labels) if p == l)
        total = len(true_labels)
        
        # Entity accuracy (non-O tokens)
        entity_correct = sum(1 for p, l in zip(pred_labels, true_labels) if p == l and l > 0)
        entity_total = sum(1 for l in true_labels if l > 0)
        
        return {
            'accuracy': correct / total if total > 0 else 0,
            'entity_accuracy': entity_correct / entity_total if entity_total > 0 else 0
        }
    
    # Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        tokenizer=tokenizer,
        data_collator=data_collator,
        compute_metrics=compute_metrics
    )
    
    print("\n🚀 Eğitim başlıyor...")
    print("-" * 60)
    
    trainer.train()
    
    results = trainer.evaluate()
    print("\n📊 Değerlendirme Sonuçları:")
    print(f"   Loss: {results['eval_loss']:.4f}")
    print(f"   Token Accuracy: {results['eval_accuracy']:.4f}")
    print(f"   Entity Accuracy: {results['eval_entity_accuracy']:.4f}")
    
    # Save model
    save_path = "saved_models/ner_model"
    os.makedirs(save_path, exist_ok=True)
    model.save_pretrained(save_path)
    tokenizer.save_pretrained(save_path)
    
    print(f"\n✓ Model kaydedildi: {save_path}/")
    
    return model, tokenizer


# ============================================================================
# ANA FONKSİYON
# ============================================================================

def main():
    print("\n" + "=" * 60)
    print("   DEPREM NER MODELİ EĞİTİMİ - v2")
    print("=" * 60)
    
    data_path = "label_studio_data/ner_annotations.json"
    
    if not os.path.exists(data_path):
        print(f"❌ Veri dosyası bulunamadı: {data_path}")
        return
    
    processed_data = load_label_studio_data(data_path)
    
    if not processed_data:
        print("❌ İşlenecek veri yok!")
        return
    
    if not TRANSFORMERS_AVAILABLE:
        print("❌ Transformers kütüphanesi gerekli!")
        return
    
    model_name = "dbmdz/bert-base-turkish-cased"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    
    dataset = prepare_dataset(processed_data, tokenizer)
    
    # Daha uzun eğitim (10 epoch) ve daha yüksek learning rate
    model, tokenizer = train_ner_model(
        dataset, 
        model_name, 
        epochs=10,      # 5 -> 10
        batch_size=8, 
        lr=3e-5         # 2e-5 -> 3e-5
    )
    
    print("\n" + "=" * 60)
    print("EĞİTİM TAMAMLANDI!")
    print("=" * 60)


if __name__ == "__main__":
    main()
