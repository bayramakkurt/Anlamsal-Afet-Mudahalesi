# -*- coding: utf-8 -*-
"""
================================================================================
TWEET SINIFLANDIRMA MODELİ
Yardım Tweet'i mi Değil mi? (Binary Classification)
================================================================================

MODELLER:
    1. TF-IDF + SVM (Baseline) - Klasik makine öğrenmesi
    2. BERTurk (dbmdz/bert-base-turkish-cased) - Türkçe BERT
    3. mDeBERTa (microsoft/mdeberta-v3-base) - Çok dilli DeBERTa

DEĞERLENDİRME YÖNTEMLERİ:
    - Stratified 5-Fold Cross Validation
    - F1 Score (Positive Class)
    - Early Stopping (Overfitting önleme)

================================================================================
TRAIN / TEST SPLIT AÇIKLAMASI
================================================================================

1. NEDEN TRAIN/TEST SPLIT YAPIYORUZ?
   - Model hiç görmediği veri üzerinde ne kadar iyi performans gösteriyor?
   - Eğitim verisinde ezberleyip (overfitting) gerçek dünyada başarısız olmasın

2. STRATİFİED SPLIT NEDİR?
   - Sınıf oranlarını korur
   - Örnek: Veride %70 yardım, %30 alakasız varsa
     Her fold'da da %70 yardım, %30 alakasız olur

3. 5-FOLD CROSS VALIDATION NASIL ÇALIŞIR?

   Tüm Veri (700 tweet):
   ┌────────────────────────────────────────────────────────┐
   │ 1 │ 2 │ 3 │ 4 │ 5 │  (Her bölüm ~140 tweet)           │
   └────────────────────────────────────────────────────────┘
   
   Fold 1: [TEST][ TRAIN ][ TRAIN ][ TRAIN ][ TRAIN ]
   Fold 2: [TRAIN][ TEST ][ TRAIN ][ TRAIN ][ TRAIN ]
   Fold 3: [TRAIN][TRAIN ][ TEST  ][ TRAIN ][ TRAIN ]
   Fold 4: [TRAIN][TRAIN ][ TRAIN ][ TEST  ][ TRAIN ]
   Fold 5: [TRAIN][TRAIN ][ TRAIN ][ TRAIN ][ TEST  ]
   
   Sonuç: 5 F1 skorunun ortalaması ve standart sapması
   
4. NEDEN 5-FOLD?
   - Her veri noktası 1 kez test edilir
   - Sonuçlar daha güvenilir (tek split'e göre)
   - Az veri için ideal (700 tweet)

================================================================================
EARLY STOPPING AÇIKLAMASI
================================================================================

1. NEDİR?
   - Eğitim sırasında validation loss izlenir
   - Loss düşmüyorsa (patience epoch boyunca) eğitim durur
   - Overfitting'i önler

2. NEDEN GEREKLİ?
   - 700 veri az, model kolayca ezberleyebilir
   - Epochs=10 çok fazla olabilir, Early Stopping otomatik durur

   Epoch 1: train_loss=0.5, val_loss=0.4 ✓ (iyileşiyor)
   Epoch 2: train_loss=0.3, val_loss=0.3 ✓ (iyileşiyor)
   Epoch 3: train_loss=0.1, val_loss=0.35 ✗ (val kötüleşiyor!)
   Epoch 4: train_loss=0.05, val_loss=0.4 ✗ (overfitting!)
   → Early Stopping: Epoch 2'deki model döndürülür

================================================================================
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import SVC
from sklearn.metrics import f1_score, classification_report, confusion_matrix, accuracy_score, precision_score, recall_score
import time
import joblib
import os
import matplotlib.pyplot as plt
import seaborn as sns

# Görselleştirme ayarları
plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams['figure.figsize'] = (10, 6)
plt.rcParams['font.size'] = 12
plt.rcParams['axes.titlesize'] = 14
plt.rcParams['axes.labelsize'] = 12

# Transformer modelleri için
try:
    import torch
    from transformers import (
        AutoTokenizer, 
        AutoModelForSequenceClassification,
        Trainer, 
        TrainingArguments,
        EarlyStoppingCallback
    )
    from datasets import Dataset
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False
    print("⚠️ Transformers kütüphanesi yüklü değil. Sadece TF-IDF+SVM çalışacak.")
    print("   Yüklemek için: pip install torch transformers datasets accelerate")


class TweetClassifier:
    """
    Tweet Sınıflandırma Ana Sınıfı
    
    Bu sınıf, deprem yardım tweet'lerini sınıflandırmak için
    farklı ML ve DL modellerini eğitir ve değerlendirir.
    """
    
    def __init__(self, data_path):
        """
        Sınıflandırıcıyı başlat
        
        Args:
            data_path: CSV dosyasının yolu
        """
        self.data_path = data_path
        self.df = None
        self.X = None  # Tweet metinleri
        self.y = None  # Etiketler (0: alakasız, 1: yardım)
        self.results = {}  # Model sonuçları
        
        # Model kayıt dizini
        self.model_dir = "saved_models"
        os.makedirs(self.model_dir, exist_ok=True)
        
        # Görselleştirme kayıt dizini
        self.figures_dir = "figures"
        os.makedirs(self.figures_dir, exist_ok=True)
        
        # Confusion matrix'leri sakla
        self.confusion_matrices = {}
        
    def load_data(self):
        """
        Veri setini oku ve hazırla
        
        Veri seti formatı:
        - Column1: Index
        - Original_Tweets: Orijinal tweet
        - Preprocessed_Tweets: Ön işlenmiş tweet
        - Class: 0 (alakasız) veya 1 (yardım)
        """
        print("=" * 70)
        print("TWEET SINIFLANDIRMA MODELİ")
        print("Yardım Tweet'i Tespiti (Binary Classification)")
        print("=" * 70)
        
        print("\n" + "-" * 70)
        print("[1] VERİ SETİ YÜKLEME")
        print("-" * 70)
        
        # Farklı encoding'leri dene
        encodings = ['utf-8-sig', 'utf-8', 'cp1254', 'latin-1']
        for enc in encodings:
            try:
                self.df = pd.read_csv(self.data_path, encoding=enc)
                print(f"    ✓ Dosya okundu (encoding: {enc})")
                break
            except:
                continue
        
        # Tweet sütununu seç
        if 'Preprocessed_Tweets' in self.df.columns:
            self.X = self.df['Preprocessed_Tweets'].fillna('').astype(str).values
            print("    ✓ Preprocessed_Tweets sütunu kullanılıyor")
        elif 'Tweets' in self.df.columns:
            self.X = self.df['Tweets'].fillna('').astype(str).values
            print("    ✓ Tweets sütunu kullanılıyor")
        else:
            raise ValueError("Tweet sütunu bulunamadı!")
        
        self.y = self.df['Class'].values
        
        # Veri seti istatistikleri
        print(f"\n    📊 VERİ SETİ İSTATİSTİKLERİ:")
        print(f"    ├─ Toplam tweet: {len(self.df)}")
        print(f"    ├─ Yardım tweet'i (Class=1): {sum(self.y == 1)} ({sum(self.y == 1)/len(self.y)*100:.1f}%)")
        print(f"    ├─ Alakasız tweet (Class=0): {sum(self.y == 0)} ({sum(self.y == 0)/len(self.y)*100:.1f}%)")
        print(f"    └─ Ortalama tweet uzunluğu: {np.mean([len(t.split()) for t in self.X]):.1f} kelime")
        
        # Overfitting uyarısı
        if len(self.df) < 1000:
            print(f"\n    ⚠️ UYARI: Veri seti küçük ({len(self.df)} örnek)")
            print("    → Overfitting riski yüksek!")
            print("    → Early Stopping ve Cross Validation kullanılacak")
    
    def train_tfidf_svm(self, n_splits=5):
        """
        TF-IDF + SVM Modeli
        
        TF-IDF (Term Frequency - Inverse Document Frequency):
        - Kelimelerin önemini hesaplar
        - Sık geçen ama her yerde olan kelimeler (ve, bir) düşük skor
        - Nadir ama anlamlı kelimeler (enkaz, yardım) yüksek skor
        
        SVM (Support Vector Machine):
        - İki sınıfı ayıran en iyi hiperdüzlemi bulur
        - Kernel trick ile doğrusal olmayan ayrımları yapar
        
        Args:
            n_splits: Cross validation fold sayısı
        
        Returns:
            Ortalama F1 skoru
        """
        print("\n" + "-" * 70)
        print("[2] TF-IDF + SVM MODELİ (Baseline)")
        print("-" * 70)
        print("    TF-IDF: Kelime önem vektörü çıkarımı")
        print("    SVM: Support Vector Machine sınıflandırıcı")
        print(f"    Cross Validation: Stratified {n_splits}-Fold")
        
        # Stratified K-Fold: Sınıf oranlarını koruyarak böler
        skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        
        f1_scores = []
        accuracy_scores = []
        precision_scores = []
        recall_scores = []
        
        start_time = time.time()
        
        print(f"\n    🔄 {n_splits}-Fold Cross Validation başlıyor...")
        print("    " + "-" * 50)
        
        for fold, (train_idx, test_idx) in enumerate(skf.split(self.X, self.y), 1):
            # Train/Test ayrımı
            X_train, X_test = self.X[train_idx], self.X[test_idx]
            y_train, y_test = self.y[train_idx], self.y[test_idx]
            
            # TF-IDF: Metni sayısal vektöre dönüştür
            vectorizer = TfidfVectorizer(
                max_features=10000,  # En fazla 10000 kelime
                ngram_range=(1, 2),   # Unigram ve bigram
                min_df=2,             # En az 2 dokümanda geçmeli
                max_df=0.95           # En fazla %95 dokümanda geçmeli
            )
            X_train_tfidf = vectorizer.fit_transform(X_train)
            X_test_tfidf = vectorizer.transform(X_test)
            
            # SVM: Sınıflandırıcı
            svm = SVC(
                kernel='rbf',      # Radial Basis Function kernel
                C=1.0,             # Regularization parametresi
                gamma='scale',     # Kernel katsayısı
                class_weight='balanced',  # Dengesiz sınıflar için
                random_state=42
            )
            svm.fit(X_train_tfidf, y_train)
            
            # Tahmin ve metrikler
            y_pred = svm.predict(X_test_tfidf)
            
            f1 = f1_score(y_test, y_pred, pos_label=1)
            acc = accuracy_score(y_test, y_pred)
            prec = precision_score(y_test, y_pred, pos_label=1)
            rec = recall_score(y_test, y_pred, pos_label=1)
            
            f1_scores.append(f1)
            accuracy_scores.append(acc)
            precision_scores.append(prec)
            recall_scores.append(rec)
            
            print(f"    Fold {fold}: F1={f1:.4f}, Acc={acc:.4f}, Prec={prec:.4f}, Rec={rec:.4f}")
            print(f"           Train: {len(train_idx)}, Test: {len(test_idx)}")
            
            # Son fold'un confusion matrix'ini kaydet
            if fold == n_splits:
                cm = confusion_matrix(y_test, y_pred)
                self.confusion_matrices['TF-IDF + SVM'] = cm
        
        elapsed_time = time.time() - start_time
        
        # Ortalama hesapla
        avg_f1 = np.mean(f1_scores)
        std_f1 = np.std(f1_scores)
        avg_acc = np.mean(accuracy_scores)
        avg_prec = np.mean(precision_scores)
        avg_rec = np.mean(recall_scores)
        
        print("    " + "-" * 50)
        print(f"\n    📊 SONUÇLAR (TF-IDF + SVM):")
        print(f"    ├─ F1 Score:  {avg_f1:.4f} (±{std_f1:.4f})")
        print(f"    ├─ Accuracy:  {avg_acc:.4f}")
        print(f"    ├─ Precision: {avg_prec:.4f}")
        print(f"    ├─ Recall:    {avg_rec:.4f}")
        print(f"    └─ Süre:      {elapsed_time:.2f} saniye")
        
        # Std değerlendirmesi
        if std_f1 > 0.05:
            print(f"\n    ⚠️ Std yüksek ({std_f1:.4f}): Model kararsız, overfitting olabilir")
        else:
            print(f"\n    ✓ Std düşük ({std_f1:.4f}): Model kararlı")
        
        self.results['TF-IDF + SVM'] = {
            'avg_f1': avg_f1,
            'std_f1': std_f1,
            'avg_acc': avg_acc,
            'avg_prec': avg_prec,
            'avg_rec': avg_rec,
            'time': elapsed_time
        }
        
        # Final modeli tüm veri ile eğit ve kaydet
        print("\n    💾 Model kaydediliyor...")
        final_vectorizer = TfidfVectorizer(
            max_features=10000,
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95
        )
        X_final = final_vectorizer.fit_transform(self.X)
        
        final_svm = SVC(
            kernel='rbf',
            C=1.0,
            gamma='scale',
            class_weight='balanced',
            probability=True,  # Olasılık tahminleri için
            random_state=42
        )
        final_svm.fit(X_final, self.y)
        
        # Modelleri kaydet
        joblib.dump(final_vectorizer, f"{self.model_dir}/tfidf_vectorizer.pkl")
        joblib.dump(final_svm, f"{self.model_dir}/svm_model.pkl")
        print(f"    ✓ TF-IDF Vectorizer kaydedildi: {self.model_dir}/tfidf_vectorizer.pkl")
        print(f"    ✓ SVM Model kaydedildi: {self.model_dir}/svm_model.pkl")
        
        return avg_f1
    
    def train_berturk(self, n_splits=5, epochs_list=[3, 5], lr_list=[2e-5, 3e-5], batch_sizes=[8, 16]):
        """
        BERTurk Modeli (Türkçe BERT)
        
        BERT (Bidirectional Encoder Representations from Transformers):
        - Önceden eğitilmiş dil modeli
        - Bağlamsal kelime temsilleri
        - Transfer learning ile fine-tuning
        
        BERTurk:
        - Türkçe metinler üzerinde eğitilmiş BERT
        - Türkçe dile özgü tokenizer
        
        Early Stopping:
        - Validation loss 2 epoch boyunca düşmezse dur
        - En iyi modeli kaydet
        
        Args:
            n_splits: Cross validation fold sayısı
            epochs_list: Denenecek epoch değerleri
            lr_list: Denenecek learning rate değerleri
            batch_sizes: Denenecek batch size değerleri
        
        Returns:
            Ortalama F1 skoru
        """
        if not TRANSFORMERS_AVAILABLE:
            print("\n⚠️ Transformers yüklü değil, BERTurk atlanıyor.")
            return None
            
        print("\n" + "-" * 70)
        print("[3] BERTurk MODELİ (dbmdz/bert-base-turkish-cased)")
        print("-" * 70)
        print("    Model: Türkçe BERT (110M parametre)")
        print("    Yöntem: Transfer Learning + Fine-tuning")
        print("    Overfitting Önlemi: Early Stopping (patience=2)")
        
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"    Device: {device}")
        if device.type == 'cuda':
            print(f"    GPU: {torch.cuda.get_device_name(0)}")
        
        model_name = "dbmdz/bert-base-turkish-cased"
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        
        skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        
        best_f1 = 0
        best_params = {}
        all_f1_scores = []
        
        start_time = time.time()
        
        # Hyperparameter tuning (İlk fold üzerinde)
        print(f"\n    🔍 Hyperparameter Tuning (İlk fold üzerinde)...")
        print("    " + "-" * 50)
        train_idx, val_idx = next(skf.split(self.X, self.y))
        
        for epochs in epochs_list:
            for lr in lr_list:
                for bs in batch_sizes:
                    try:
                        f1 = self._train_transformer_fold(
                            model_name, tokenizer, 
                            self.X[train_idx], self.y[train_idx],
                            self.X[val_idx], self.y[val_idx],
                            epochs, lr, bs, device,
                            use_early_stopping=True
                        )
                        print(f"    epochs={epochs}, lr={lr}, bs={bs} → F1={f1:.4f}")
                        
                        if f1 > best_f1:
                            best_f1 = f1
                            best_params = {'epochs': epochs, 'lr': lr, 'batch_size': bs}
                    except Exception as e:
                        print(f"    epochs={epochs}, lr={lr}, bs={bs} → Hata: {str(e)[:50]}")
                        continue
        
        if not best_params:
            print("    ⚠️ Hiçbir parametre çalışmadı!")
            return None
            
        print("    " + "-" * 50)
        print(f"\n    ✓ En iyi parametreler: {best_params}")
        print(f"    ✓ En iyi F1 (tuning): {best_f1:.4f}")
        
        # Tüm fold'lar üzerinde değerlendirme
        print(f"\n    🔄 {n_splits}-Fold Cross Validation (En iyi parametrelerle)...")
        print("    " + "-" * 50)
        
        for fold, (train_idx, test_idx) in enumerate(skf.split(self.X, self.y), 1):
            f1 = self._train_transformer_fold(
                model_name, tokenizer,
                self.X[train_idx], self.y[train_idx],
                self.X[test_idx], self.y[test_idx],
                best_params['epochs'],
                best_params['lr'],
                best_params['batch_size'],
                device,
                use_early_stopping=True
            )
            all_f1_scores.append(f1)
            print(f"    Fold {fold}: F1={f1:.4f}")
        
        elapsed_time = time.time() - start_time
        
        avg_f1 = np.mean(all_f1_scores)
        std_f1 = np.std(all_f1_scores)
        
        print("    " + "-" * 50)
        print(f"\n    📊 SONUÇLAR (BERTurk):")
        print(f"    ├─ F1 Score: {avg_f1:.4f} (±{std_f1:.4f})")
        print(f"    ├─ En iyi parametreler: {best_params}")
        print(f"    └─ Süre: {elapsed_time:.2f} saniye")
        
        self.results['BERTurk'] = {
            'avg_f1': avg_f1,
            'std_f1': std_f1,
            'best_params': best_params,
            'time': elapsed_time
        }
        
        # Final modeli tüm veri ile eğit ve kaydet
        print("\n    💾 BERTurk modeli kaydediliyor...")
        self._save_transformer_model(
            model_name, tokenizer, 
            self.X, self.y,
            best_params['epochs'],
            best_params['lr'],
            best_params['batch_size'],
            device,
            save_path=f"{self.model_dir}/berturk"
        )
        print(f"    ✓ BERTurk kaydedildi: {self.model_dir}/berturk/")
        
        return avg_f1
    
    def train_mdeberta(self, n_splits=5, epochs_list=[3, 5], lr_list=[2e-5, 3e-5], batch_sizes=[8, 16]):
        """
        mDeBERTa Modeli (Multilingual DeBERTa)
        
        DeBERTa (Decoding-enhanced BERT with disentangled attention):
        - BERT'in geliştirilmiş versiyonu
        - Daha iyi attention mekanizması
        - Çok dilli verilerle eğitilmiş
        
        Args:
            n_splits: Cross validation fold sayısı
            epochs_list: Denenecek epoch değerleri
            lr_list: Denenecek learning rate değerleri
            batch_sizes: Denenecek batch size değerleri
        
        Returns:
            Ortalama F1 skoru
        """
        if not TRANSFORMERS_AVAILABLE:
            print("\n⚠️ Transformers yüklü değil, mDeBERTa atlanıyor.")
            return None
            
        print("\n" + "-" * 70)
        print("[4] mDeBERTa MODELİ (microsoft/mdeberta-v3-base)")
        print("-" * 70)
        print("    Model: Multilingual DeBERTa (280M parametre)")
        print("    Yöntem: Transfer Learning + Fine-tuning")
        print("    Overfitting Önlemi: Early Stopping (patience=2)")
        
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        print(f"    Device: {device}")
        
        model_name = "microsoft/mdeberta-v3-base"
        
        try:
            tokenizer = AutoTokenizer.from_pretrained(model_name)
        except Exception as e:
            print(f"    ⚠️ Tokenizer yüklenemedi: {str(e)[:50]}")
            print("    → pip install protobuf sentencepiece gerekebilir")
            return None
        
        skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        
        best_f1 = 0
        best_params = {}
        all_f1_scores = []
        
        start_time = time.time()
        
        # Hyperparameter tuning
        print(f"\n    🔍 Hyperparameter Tuning (İlk fold üzerinde)...")
        print("    " + "-" * 50)
        train_idx, val_idx = next(skf.split(self.X, self.y))
        
        for epochs in epochs_list:
            for lr in lr_list:
                for bs in batch_sizes:
                    try:
                        f1 = self._train_transformer_fold(
                            model_name, tokenizer,
                            self.X[train_idx], self.y[train_idx],
                            self.X[val_idx], self.y[val_idx],
                            epochs, lr, bs, device,
                            use_early_stopping=True
                        )
                        print(f"    epochs={epochs}, lr={lr}, bs={bs} → F1={f1:.4f}")
                        
                        if f1 > best_f1:
                            best_f1 = f1
                            best_params = {'epochs': epochs, 'lr': lr, 'batch_size': bs}
                    except Exception as e:
                        print(f"    epochs={epochs}, lr={lr}, bs={bs} → Hata: {str(e)[:50]}")
                        continue
        
        if not best_params:
            print("    ⚠️ Hiçbir parametre çalışmadı!")
            return None
            
        print("    " + "-" * 50)
        print(f"\n    ✓ En iyi parametreler: {best_params}")
        print(f"    ✓ En iyi F1 (tuning): {best_f1:.4f}")
        
        # Tüm fold'lar üzerinde değerlendirme
        print(f"\n    🔄 {n_splits}-Fold Cross Validation...")
        print("    " + "-" * 50)
        
        for fold, (train_idx, test_idx) in enumerate(skf.split(self.X, self.y), 1):
            f1 = self._train_transformer_fold(
                model_name, tokenizer,
                self.X[train_idx], self.y[train_idx],
                self.X[test_idx], self.y[test_idx],
                best_params['epochs'],
                best_params['lr'],
                best_params['batch_size'],
                device,
                use_early_stopping=True
            )
            all_f1_scores.append(f1)
            print(f"    Fold {fold}: F1={f1:.4f}")
        
        elapsed_time = time.time() - start_time
        
        avg_f1 = np.mean(all_f1_scores)
        std_f1 = np.std(all_f1_scores)
        
        print("    " + "-" * 50)
        print(f"\n    📊 SONUÇLAR (mDeBERTa):")
        print(f"    ├─ F1 Score: {avg_f1:.4f} (±{std_f1:.4f})")
        print(f"    ├─ En iyi parametreler: {best_params}")
        print(f"    └─ Süre: {elapsed_time:.2f} saniye")
        
        self.results['mDeBERTa'] = {
            'avg_f1': avg_f1,
            'std_f1': std_f1,
            'best_params': best_params,
            'time': elapsed_time
        }
        
        # Final modeli tüm veri ile eğit ve kaydet
        print("\n    💾 mDeBERTa modeli kaydediliyor...")
        self._save_transformer_model(
            model_name, tokenizer, 
            self.X, self.y,
            best_params['epochs'],
            best_params['lr'],
            best_params['batch_size'],
            device,
            save_path=f"{self.model_dir}/mdeberta"
        )
        print(f"    ✓ mDeBERTa kaydedildi: {self.model_dir}/mdeberta/")
        
        return avg_f1
    
    def _train_transformer_fold(self, model_name, tokenizer, X_train, y_train, X_test, y_test, 
                                 epochs, lr, batch_size, device, use_early_stopping=True):
        """
        Tek bir fold için Transformer eğitimi
        
        Bu fonksiyon:
        1. Veriyi tokenize eder
        2. PyTorch Dataset oluşturur
        3. Model oluşturur
        4. Trainer ile eğitir
        5. Değerlendirir
        
        Args:
            model_name: HuggingFace model adı
            tokenizer: Tokenizer nesnesi
            X_train, y_train: Eğitim verisi
            X_test, y_test: Test verisi
            epochs: Epoch sayısı
            lr: Learning rate
            batch_size: Batch boyutu
            device: CPU veya CUDA
            use_early_stopping: Early stopping kullan
        
        Returns:
            F1 skoru
        """
        
        # Tokenize: Metni model girdisine çevir
        train_encodings = tokenizer(
            list(X_train), 
            truncation=True,    # Uzun metinleri kes
            padding=True,       # Kısa metinleri doldur
            max_length=128      # Maksimum token sayısı
        )
        test_encodings = tokenizer(
            list(X_test), 
            truncation=True, 
            padding=True, 
            max_length=128
        )
        
        # HuggingFace Dataset oluştur
        train_dataset = Dataset.from_dict({
            'input_ids': train_encodings['input_ids'],
            'attention_mask': train_encodings['attention_mask'],
            'labels': list(y_train)
        })
        
        test_dataset = Dataset.from_dict({
            'input_ids': test_encodings['input_ids'],
            'attention_mask': test_encodings['attention_mask'],
            'labels': list(y_test)
        })
        
        # Model: Önceden eğitilmiş ağırlıkları yükle
        model = AutoModelForSequenceClassification.from_pretrained(
            model_name, 
            num_labels=2,  # Binary classification
            ignore_mismatched_sizes=True
        )
        model.to(device)
        
        # Training ayarları
        training_args = TrainingArguments(
            output_dir='./results',
            num_train_epochs=epochs,
            per_device_train_batch_size=batch_size,
            per_device_eval_batch_size=batch_size,
            learning_rate=lr,
            weight_decay=0.01,              # L2 regularization
            eval_strategy='epoch',          # Her epoch sonunda değerlendir
            save_strategy='epoch' if use_early_stopping else 'no',
            load_best_model_at_end=use_early_stopping,  # En iyi modeli yükle
            metric_for_best_model='f1',     # F1'e göre en iyi
            greater_is_better=True,
            logging_dir='./logs',
            logging_steps=50,
            report_to='none',
            disable_tqdm=True,
            fp16=torch.cuda.is_available(),  # Mixed precision (GPU'da hızlı)
            dataloader_num_workers=0         # Windows uyumluluğu
        )
        
        # F1 hesaplama fonksiyonu
        def compute_metrics(eval_pred):
            predictions, labels = eval_pred
            predictions = np.argmax(predictions, axis=1)
            return {'f1': f1_score(labels, predictions, pos_label=1)}
        
        # Callbacks
        callbacks = []
        if use_early_stopping:
            # Patience: 2 epoch boyunca iyileşme olmazsa dur
            callbacks.append(EarlyStoppingCallback(early_stopping_patience=2))
        
        # Trainer
        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=train_dataset,
            eval_dataset=test_dataset,
            compute_metrics=compute_metrics,
            callbacks=callbacks
        )
        
        # Eğitim
        trainer.train()
        
        # Değerlendirme
        results = trainer.evaluate()
        
        # Bellek temizliği
        del model
        del trainer
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        return results['eval_f1']
    
    def _save_transformer_model(self, model_name, tokenizer, X, y, epochs, lr, batch_size, device, save_path):
        """
        Transformer modelini tüm veri ile eğitip kaydet
        
        Args:
            model_name: HuggingFace model adı
            tokenizer: Tokenizer nesnesi
            X: Tüm tweet verileri
            y: Tüm etiketler
            epochs: Epoch sayısı
            lr: Learning rate
            batch_size: Batch boyutu
            device: CPU veya CUDA
            save_path: Kayıt dizini
        """
        # Tokenize
        encodings = tokenizer(
            list(X), 
            truncation=True, 
            padding=True, 
            max_length=128
        )
        
        # Dataset oluştur
        dataset = Dataset.from_dict({
            'input_ids': encodings['input_ids'],
            'attention_mask': encodings['attention_mask'],
            'labels': list(y)
        })
        
        # Model
        model = AutoModelForSequenceClassification.from_pretrained(
            model_name, 
            num_labels=2,
            ignore_mismatched_sizes=True
        )
        model.to(device)
        
        # Training ayarları
        training_args = TrainingArguments(
            output_dir='./results_save',
            num_train_epochs=epochs,
            per_device_train_batch_size=batch_size,
            learning_rate=lr,
            weight_decay=0.01,
            save_strategy='no',
            logging_steps=50,
            report_to='none',
            disable_tqdm=False,
            fp16=torch.cuda.is_available(),
            dataloader_num_workers=0
        )
        
        # Trainer
        trainer = Trainer(
            model=model,
            args=training_args,
            train_dataset=dataset
        )
        
        # Eğitim
        trainer.train()
        
        # Modeli kaydet
        model.save_pretrained(save_path)
        tokenizer.save_pretrained(save_path)
        
        # Bellek temizliği
        del model
        del trainer
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    
    def print_summary(self):
        """
        Tüm modellerin sonuç özetini yazdır
        """
        print("\n" + "=" * 70)
        print("SONUÇ ÖZETİ")
        print("=" * 70)
        
        if not self.results:
            print("    Henüz sonuç yok!")
            return
        
        print("\n┌─────────────────┬──────────────┬──────────────┬──────────────┐")
        print("│ Model           │ F1 Score     │ Std          │ Süre (sn)    │")
        print("├─────────────────┼──────────────┼──────────────┼──────────────┤")
        
        for model_name, res in self.results.items():
            f1 = res.get('avg_f1', 0)
            std = res.get('std_f1', 0)
            t = res.get('time', 0)
            print(f"│ {model_name:<15} │ {f1:.4f}       │ ±{std:.4f}     │ {t:>10.2f}   │")
        
        print("└─────────────────┴──────────────┴──────────────┴──────────────┘")
        
        # En iyi model
        best_model = max(self.results.items(), key=lambda x: x[1].get('avg_f1', 0))
        print(f"\n🏆 EN İYİ MODEL: {best_model[0]}")
        print(f"   F1 Score: {best_model[1]['avg_f1']:.4f} (±{best_model[1]['std_f1']:.4f})")
        
        # Overfitting değerlendirmesi
        print("\n📋 DEĞERLENDİRME:")
        for model_name, res in self.results.items():
            std = res.get('std_f1', 0)
            if std > 0.05:
                print(f"   ⚠️ {model_name}: Std yüksek ({std:.4f}), overfitting riski var")
            else:
                print(f"   ✓ {model_name}: Std düşük ({std:.4f}), model kararlı")
        
        print("\n" + "=" * 70)
        
        # Görselleştirmeleri oluştur ve kaydet
        self.create_visualizations()
    
    def create_visualizations(self):
        """
        Tüm görselleştirmeleri oluştur ve kaydet
        """
        print("\n" + "-" * 70)
        print("📊 GÖRSELLEŞTİRMELER OLUŞTURULUYOR...")
        print("-" * 70)
        
        # 1. Model Karşılaştırma Grafiği
        self.plot_model_comparison()
        
        # 2. Confusion Matrix'ler
        self.plot_confusion_matrices()
        
        # 3. Metrik Karşılaştırma Radar Grafiği
        self.plot_metrics_radar()
        
        # 4. F1 Score Box Plot
        self.plot_f1_boxplot()
        
        print(f"\n    ✓ Tüm görseller '{self.figures_dir}/' klasörüne kaydedildi")
    
    def plot_model_comparison(self):
        """Model karşılaştırma bar grafiği"""
        if not self.results:
            return
        
        models = list(self.results.keys())
        f1_scores = [self.results[m]['avg_f1'] for m in models]
        stds = [self.results[m]['std_f1'] for m in models]
        
        # Renk paleti
        colors = ['#3498db', '#2ecc71', '#9b59b6', '#e74c3c', '#f39c12']
        
        fig, ax = plt.subplots(figsize=(10, 6))
        bars = ax.bar(models, f1_scores, yerr=stds, capsize=5, color=colors[:len(models)], 
                      edgecolor='black', linewidth=1.2, alpha=0.8)
        
        # Değerleri bar üzerine yaz
        for bar, f1, std in zip(bars, f1_scores, stds):
            height = bar.get_height()
            ax.annotate(f'{f1:.4f}\n(±{std:.4f})',
                       xy=(bar.get_x() + bar.get_width() / 2, height),
                       xytext=(0, 5),
                       textcoords="offset points",
                       ha='center', va='bottom',
                       fontsize=11, fontweight='bold')
        
        ax.set_ylabel('F1 Score', fontsize=12, fontweight='bold')
        ax.set_xlabel('Model', fontsize=12, fontweight='bold')
        ax.set_title('Model Karşılaştırması - F1 Score', fontsize=14, fontweight='bold', pad=20)
        ax.set_ylim(0, 1.15)
        ax.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5)
        
        plt.tight_layout()
        plt.savefig(f'{self.figures_dir}/model_comparison.png', dpi=300, bbox_inches='tight')
        plt.close()
        print(f"    ✓ Model karşılaştırma grafiği kaydedildi")
    
    def plot_confusion_matrices(self):
        """Confusion matrix görselleştirmeleri"""
        if not self.confusion_matrices:
            print("    ⚠️ Confusion matrix verisi yok")
            return
        
        n_models = len(self.confusion_matrices)
        fig, axes = plt.subplots(1, n_models, figsize=(5*n_models, 5))
        
        if n_models == 1:
            axes = [axes]
        
        labels = ['Alakasız (0)', 'Yardım (1)']
        
        for ax, (model_name, cm) in zip(axes, self.confusion_matrices.items()):
            sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax,
                       xticklabels=labels, yticklabels=labels,
                       annot_kws={'size': 14, 'weight': 'bold'})
            ax.set_title(f'{model_name}\nConfusion Matrix', fontsize=12, fontweight='bold')
            ax.set_ylabel('Gerçek', fontsize=11)
            ax.set_xlabel('Tahmin', fontsize=11)
        
        plt.tight_layout()
        plt.savefig(f'{self.figures_dir}/confusion_matrices.png', dpi=300, bbox_inches='tight')
        plt.close()
        print(f"    ✓ Confusion matrix'ler kaydedildi")
    
    def plot_metrics_radar(self):
        """Metrik karşılaştırma radar grafiği (TF-IDF+SVM için)"""
        if 'TF-IDF + SVM' not in self.results:
            return
        
        res = self.results['TF-IDF + SVM']
        
        # Metrikleri al
        metrics = ['F1 Score', 'Accuracy', 'Precision', 'Recall']
        values = [
            res.get('avg_f1', 0),
            res.get('avg_acc', 0),
            res.get('avg_prec', 0),
            res.get('avg_rec', 0)
        ]
        
        # Radar grafiği
        angles = np.linspace(0, 2*np.pi, len(metrics), endpoint=False).tolist()
        values += values[:1]  # Kapatmak için
        angles += angles[:1]
        
        fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
        ax.fill(angles, values, color='#3498db', alpha=0.25)
        ax.plot(angles, values, color='#3498db', linewidth=2, marker='o', markersize=8)
        
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(metrics, fontsize=12, fontweight='bold')
        ax.set_ylim(0, 1)
        ax.set_title('TF-IDF + SVM Metrik Performansı', fontsize=14, fontweight='bold', pad=20)
        
        # Değerleri yaz
        for angle, value, metric in zip(angles[:-1], values[:-1], metrics):
            ax.annotate(f'{value:.3f}', xy=(angle, value), xytext=(5, 5),
                       textcoords='offset points', fontsize=10, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(f'{self.figures_dir}/metrics_radar.png', dpi=300, bbox_inches='tight')
        plt.close()
        print(f"    ✓ Metrik radar grafiği kaydedildi")
    
    def plot_f1_boxplot(self):
        """Tüm modeller için performans özet grafiği"""
        if not self.results:
            return
        
        models = list(self.results.keys())
        metrics_data = []
        
        for model in models:
            res = self.results[model]
            metrics_data.append({
                'Model': model,
                'F1 Score': res.get('avg_f1', 0),
                'Std': res.get('std_f1', 0),
                'Süre (sn)': res.get('time', 0)
            })
        
        # Çoklu grafik
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # F1 Score karşılaştırma
        colors = ['#3498db', '#2ecc71', '#9b59b6']
        ax1 = axes[0]
        bars = ax1.barh(models, [m['F1 Score'] for m in metrics_data], 
                       color=colors[:len(models)], edgecolor='black', height=0.5)
        ax1.set_xlabel('F1 Score', fontsize=12, fontweight='bold')
        ax1.set_title('Model F1 Score Karşılaştırması', fontsize=14, fontweight='bold')
        ax1.set_xlim(0, 1.1)
        
        for bar, data in zip(bars, metrics_data):
            width = bar.get_width()
            ax1.annotate(f'{width:.4f}',
                        xy=(width, bar.get_y() + bar.get_height()/2),
                        xytext=(5, 0),
                        textcoords="offset points",
                        ha='left', va='center',
                        fontsize=11, fontweight='bold')
        
        # Eğitim süresi karşılaştırma
        ax2 = axes[1]
        times = [m['Süre (sn)'] for m in metrics_data]
        bars2 = ax2.barh(models, times, color=['#e74c3c', '#f39c12', '#1abc9c'][:len(models)],
                        edgecolor='black', height=0.5)
        ax2.set_xlabel('Süre (saniye)', fontsize=12, fontweight='bold')
        ax2.set_title('Model Eğitim Süresi Karşılaştırması', fontsize=14, fontweight='bold')
        
        for bar, t in zip(bars2, times):
            width = bar.get_width()
            ax2.annotate(f'{width:.1f}s',
                        xy=(width, bar.get_y() + bar.get_height()/2),
                        xytext=(5, 0),
                        textcoords="offset points",
                        ha='left', va='center',
                        fontsize=11, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(f'{self.figures_dir}/performance_summary.png', dpi=300, bbox_inches='tight')
        plt.close()
        print(f"    ✓ Performans özet grafiği kaydedildi")


def main():
    """
    Ana Fonksiyon
    
    Tüm modelleri sırayla eğitir ve karşılaştırır:
    1. TF-IDF + SVM (Baseline, hızlı)
    2. BERTurk (Türkçe BERT, en iyi performans beklenir)
    3. mDeBERTa (Çok dilli, karşılaştırma için)
    """
    print("\n" + "=" * 70)
    print("   DEPREM YARDIM TWEETİ SINIFLANDIRMA SİSTEMİ")
    print("   Binary Classification: Yardım (1) vs Alakasız (0)")
    print("=" * 70)
    
    # Veri seti yolu
    data_path = "Dataset_Preprocessed/Deprem_Dataset_Preprocessed.csv"
    
    # Sınıflandırıcı oluştur
    classifier = TweetClassifier(data_path)
    
    # Veri yükle
    classifier.load_data()
    
    # 1. TF-IDF + SVM (Baseline)
    classifier.train_tfidf_svm(n_splits=5)
    
    # 2. BERTurk
    if TRANSFORMERS_AVAILABLE:
        classifier.train_berturk(
            n_splits=5,
            epochs_list=[3, 5],      # Az veri için düşük epoch
            lr_list=[2e-5, 3e-5],    # Standart fine-tuning LR
            batch_sizes=[8, 16]      # GPU belleğine göre
        )
        
        # 3. mDeBERTa
        classifier.train_mdeberta(
            n_splits=5,
            epochs_list=[3, 5],
            lr_list=[2e-5, 3e-5],
            batch_sizes=[8, 16]
        )
    
    # Sonuç özeti
    classifier.print_summary()


if __name__ == "__main__":
    main()
