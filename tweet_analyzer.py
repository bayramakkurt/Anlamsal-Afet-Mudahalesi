# -*- coding: utf-8 -*-
"""
DEPREM TWEET ANALİZ PİPELİNE
============================
Tweet'leri analiz eden entegre edilebilir modül.

Kullanım:
    from tweet_analyzer import TweetAnalyzer
    
    analyzer = TweetAnalyzer()
    result = analyzer.analyze("Hatay'da enkaz altında 3 kişi var acil yardım")
    
    if result['is_help_request']:
        print(result['entities'])
"""

import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification, AutoModelForTokenClassification
import re
import warnings
warnings.filterwarnings('ignore')

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import json

# REGEX tabanlı çıkarım modülü
from regex_extractors import extract_cities, extract_phone_numbers


@dataclass
class AnalysisResult:
    """Tweet analiz sonucu"""
    text: str
    preprocessed_text: str
    is_help_request: bool
    confidence: float
    entities: Optional[Dict[str, List[str]]] = None
    raw_entities: Optional[List[Dict]] = None
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class TweetPreprocessor:
    """Tweet ön işleme"""
    
    @staticmethod
    def preprocess(text: str) -> str:
        """
        Tweet metnini ön işlemden geçir.
        
        - URL'leri kaldır
        - Mention'ları kaldır
        - Fazla boşlukları temizle
        - Küçük harfe çevirme YAPMA (NER için önemli)
        """
        if not text:
            return ""
        
        # URL kaldır
        text = re.sub(r'https?://\S+|www\.\S+', '', text)
        
        # Mention kaldır (@kullanici)
        text = re.sub(r'@\w+', '', text)
        
        # Hashtag'lerden # işaretini kaldır ama kelimeyi tut
        text = re.sub(r'#(\w+)', r'\1', text)
        
        # RT kaldır
        text = re.sub(r'^RT\s+', '', text)
        
        # Fazla boşlukları temizle
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text


class TweetAnalyzer:
    """
    Deprem tweet'lerini analiz eden pipeline.
    
    1. Preprocessing uygular
    2. Tweet'in yardım çağrısı olup olmadığını sınıflandırır
    3. Yardım çağrısı ise NER ile varlıkları çıkarır
    """
    
    def __init__(
        self,
        classifier_path: str = "saved_models/berturk",
        ner_path: str = "saved_models/ner_model",
        device: str = None,
        confidence_threshold: float = 0.5,
        verbose: bool = False
    ):
        """
        Args:
            classifier_path: Sınıflandırma modeli yolu
            ner_path: NER modeli yolu
            device: 'cuda' veya 'cpu' (None ise otomatik)
            confidence_threshold: Yardım tweeti olarak kabul eşiği
            verbose: Yükleme bilgilerini göster
        """
        self.device = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        self.confidence_threshold = confidence_threshold
        self.verbose = verbose  # Eklendi
        self.preprocessor = TweetPreprocessor()
        
        if verbose:
            print(f"TweetAnalyzer başlatılıyor... (Device: {self.device})")
        
        # Sınıflandırma modeli
        self.classifier_tokenizer = AutoTokenizer.from_pretrained(classifier_path)
        self.classifier_model = AutoModelForSequenceClassification.from_pretrained(classifier_path).to(self.device)
        self.classifier_model.eval()
        
        # NER modeli
        self.ner_tokenizer = AutoTokenizer.from_pretrained(ner_path)
        self.ner_model = AutoModelForTokenClassification.from_pretrained(ner_path).to(self.device)
        self.ner_model.eval()
        self.id2label = self.ner_model.config.id2label
    
    def classify(self, text: str) -> tuple:
        """
        Tweet'in yardım çağrısı olup olmadığını sınıflandır.
        
        Returns:
            (is_help_request, confidence)
        """
        encoding = self.classifier_tokenizer(
            text,
            truncation=True,
            max_length=128,
            padding='max_length',
            return_tensors='pt'
        ).to(self.device)
        
        with torch.no_grad():
            outputs = self.classifier_model(**encoding)
            probs = torch.softmax(outputs.logits, dim=1)
            prediction = torch.argmax(probs, dim=1).item()
            confidence = probs[0][prediction].item()
        
        # Class 1 = yardım tweeti
        is_help = prediction == 1
        
        return is_help, confidence
    
    def extract_entities(self, text: str) -> tuple:
        """
        Metindeki varlıkları çıkar.
        
        Returns:
            (grouped_entities, raw_entities)
        """
        encoding = self.ner_tokenizer(
            text,
            truncation=True,
            max_length=128,
            return_tensors='pt',
            return_offsets_mapping=True
        )
        
        offset_mapping = encoding.pop('offset_mapping')[0].tolist()
        input_ids = encoding['input_ids'].to(self.device)
        attention_mask = encoding['attention_mask'].to(self.device)
        tokens = self.ner_tokenizer.convert_ids_to_tokens(input_ids[0])
        
        with torch.no_grad():
            outputs = self.ner_model(input_ids=input_ids, attention_mask=attention_mask)
            predictions = torch.argmax(outputs.logits, dim=2)[0].cpu().tolist()
        
        # Varlıkları çıkar - subword token'ları düzgün birleştir
        raw_entities = []
        current_entity = None
        
        for idx, (pred, (start, end), token) in enumerate(zip(predictions, offset_mapping, tokens)):
            # Özel token'ları atla
            if start == 0 and end == 0:
                if current_entity:
                    raw_entities.append(current_entity)
                    current_entity = None
                continue
            
            label = self.id2label.get(pred, 'O')
            
            # Subword token mu kontrol et (## ile başlayan)
            is_subword = token.startswith('##')
            
            if label.startswith('B-'):
                # Yeni entity başlat
                if current_entity:
                    raw_entities.append(current_entity)
                entity_type = label[2:]
                current_entity = {
                    'text': text[start:end],
                    'label': entity_type,
                    'start': start,
                    'end': end
                }
            elif label.startswith('I-') and current_entity:
                # Mevcut entity'yi genişlet
                entity_type = label[2:]
                if entity_type == current_entity['label']:
                    # Metni orijinal text'ten al (subword'leri doğru birleştirmek için)
                    current_entity['text'] = text[current_entity['start']:end]
                    current_entity['end'] = end
                else:
                    # Farklı label, entity'yi bitir ve yenisini başlat
                    raw_entities.append(current_entity)
                    current_entity = {
                        'text': text[start:end],
                        'label': entity_type,
                        'start': start,
                        'end': end
                    }
            elif label == 'O':
                # Subword değilse entity'yi bitir
                if current_entity and not is_subword:
                    raw_entities.append(current_entity)
                    current_entity = None
                # Subword ise ve entity varsa, entity'yi genişletmeye devam et
                elif current_entity and is_subword:
                    current_entity['text'] = text[current_entity['start']:end]
                    current_entity['end'] = end
        
        if current_entity:
            raw_entities.append(current_entity)
        
        # Entity text'lerini temizle (baştaki/sondaki boşluklar, tireler)
        for ent in raw_entities:
            ent['text'] = ent['text'].strip().strip("'").strip("'").strip('"')
        
        # Gruplama
        grouped = {}
        for ent in raw_entities:
            label = ent['label']
            text_val = ent['text']
            if not text_val or len(text_val) < 2:
                continue
            if label not in grouped:
                grouped[label] = []
            if text_val not in grouped[label]:
                grouped[label].append(text_val)
        
        # ==========================================
        # REGEX TABANLI OVERRIDE - İL VE TELEFON
        # ==========================================
        # NER modeli il ve telefon bulmakta başarısız olabiliyor.
        # Bu yüzden REGEX ile tespit edip override ediyoruz.
        
        # İl tespiti - REGEX ile (yazım hatası düzeltme dahil)
        regex_cities = extract_cities(text, fuzzy=True, similarity_threshold=0.85)
        if regex_cities:
            grouped['İL'] = regex_cities
            if self.verbose:
                print(f"   REGEX İl Override: {regex_cities}")
        
        # Telefon tespiti - REGEX ile (tüm formatlar)
        regex_phones = extract_phone_numbers(text)
        if regex_phones:
            grouped['TELEFON'] = regex_phones
            if self.verbose:
                print(f"   REGEX Telefon Override: {regex_phones}")
        
        return grouped, raw_entities
        
        # KEYWORD-BASED FALLBACK
        # Sağlık
        saglik_kw = ['ilaç', 'doktor', 'hastane', 'yaralı', 'kan', 'serum', 'ambulans', 'sağlık']
        for kw in saglik_kw:
            if kw in text.lower():
                if 'SAĞLIK' not in grouped: grouped['SAĞLIK'] = []
                if kw not in grouped['SAĞLIK']: grouped['SAĞLIK'].append(kw)
        
        # Gıda
        gida_kw = ['gıda', 'su', 'yemek', 'erzak', 'bebek maması', 'mama']
        for kw in gida_kw:
            if kw in text.lower():
                if 'GIDA' not in grouped: grouped['GIDA'] = []
                if kw not in grouped['GIDA']: grouped['GIDA'].append(kw)
                
        # Barınma
        barinma_kw = ['çadır', 'konteynır', 'konteyner', 'ısınma', 'battaniye', 'kalacak yer', 'barınma', 'mont', 'kıyafet']
        for kw in barinma_kw:
            if kw in text.lower():
                if 'BARINMA' not in grouped: grouped['BARINMA'] = []
                if kw not in grouped['BARINMA']: grouped['BARINMA'].append(kw)
                
        # Enkaz/Kurtarma
        enkaz_kw = ['enkaz', 'göçük', 'vinç', 'kurtarma', 'ses geliyor', 'yardım edin', 'kurtarın']
        for kw in enkaz_kw:
            if kw in text.lower():
                if 'ENKAZ' not in grouped: grouped['ENKAZ'] = []
                if kw not in grouped['ENKAZ']: grouped['ENKAZ'].append(kw)

        # Şehirler (Basit tarama)
        sehirler = ['istanbul', 'ankara', 'izmir', 'hatay', 'malatya', 'kahramanmaraş', 'maraş', 'adıyaman', 'gaziantep', 'antep', 'diyarbakır', 'adana', 'osmaniye', 'kilis', 'şanlıurfa', 'urfa', 'elazığ', 'van', 'bingöl', 'muş', 'ağrı']
        for sehir in sehirler:
            if sehir in text.lower():
                if 'İL' not in grouped: grouped['İL'] = []
                sehir_cap = sehir.capitalize()
                if sehir == 'maraş': sehir_cap = 'Kahramanmaraş'
                if sehir == 'antep': sehir_cap = 'Gaziantep'
                if sehir == 'urfa': sehir_cap = 'Şanlıurfa'
                
                found = False
                for existing in grouped['İL']:
                    if existing.lower() == sehir_cap.lower():
                        found = True
                        break
                if not found:
                    grouped['İL'].append(sehir_cap)

        return grouped, raw_entities
    
    def analyze(self, text: str, apply_preprocessing: bool = True) -> AnalysisResult:
        """
        Tweet'i tam analiz et.
        
        1. Preprocessing uygula (opsiyonel)
        2. Yardım çağrısı mı kontrol et
        3. Eğer yardım çağrısıysa NER uygula
        
        Args:
            text: Analiz edilecek tweet metni
            apply_preprocessing: Preprocessing uygulansın mı
            
        Returns:
            AnalysisResult nesnesi
        """
        # Preprocessing
        preprocessed = self.preprocessor.preprocess(text) if apply_preprocessing else text
        
        # Sınıflandırma
        try:
            is_help_request, confidence = self.predict_class(preprocessed)
        except AttributeError:
            # predict_class yoksa classify dene (eski sürüm uyumluluğu)
            is_help_request, confidence = self.classify(preprocessed)
        
        # KEYWORD-BASED OVERRIDE (Model kaçırırsa)
        critical_keywords = ['enkaz', 'göçük', 'altında', 'yardım', 'kurtarın', 'acil', 'vinç', 'öldü', 'yaralı', 'ihtiyaç', 'lazım', 'deprem']
        if not is_help_request:
            for kw in critical_keywords:
                if kw in text.lower():
                    is_help_request = True
                    confidence = max(confidence, 0.85)
                    if self.verbose:
                        print(f"Keyword '{kw}' detected, overriding classification to HELP REQUEST")
                    break
        
        # Varlık Çıkarma (Her durumda çalıştır, belki adres vardır)
        try:
            grouped_entities, raw_entities = self.extract_entities(text) # Orijinal text üzerinde çalış
        except Exception as e:
            if self.verbose: print(f"Entity extraction error: {e}")
            grouped_entities, raw_entities = {}, []
        
        return AnalysisResult(
            text=text,
            preprocessed_text=preprocessed,
            is_help_request=is_help_request,
            confidence=confidence,
            entities=grouped_entities,
            raw_entities=raw_entities
        )

    
    def analyze_batch(self, texts: List[str], apply_preprocessing: bool = True) -> List[AnalysisResult]:
        """Birden fazla tweet'i analiz et"""
        return [self.analyze(text, apply_preprocessing) for text in texts]
    
    def __call__(self, text: str, apply_preprocessing: bool = True) -> AnalysisResult:
        """Kısa kullanım için: analyzer(tweet)"""
        return self.analyze(text, apply_preprocessing)
