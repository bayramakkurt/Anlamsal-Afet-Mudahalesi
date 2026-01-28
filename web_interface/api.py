# -*- coding: utf-8 -*-
"""
AFET KOORDİNASYON API
Flask backend - Eğitilmiş modelleri kullanır
Web arayüzü ve statik dosyaları da sunar
Neo4j veritabanı entegrasyonu
"""

from flask import Flask, request, jsonify, send_from_directory, redirect
from flask_cors import CORS
import sys
import os

# Add parent directory to path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

from tweet_analyzer import TweetAnalyzer

# Neo4j import - opsiyonel
try:
    from database.neo4j_handler import get_db
    db = get_db()
    USE_NEO4J = db.is_connected()
    print(f"🗄️ Veritabanı modu: {'Neo4j' if USE_NEO4J else 'In-Memory'}")
except Exception as e:
    print(f"⚠️ Neo4j import hatası: {e}")
    print("   In-Memory mode'da çalışılıyor...")
    db = None
    USE_NEO4J = False

app = Flask(__name__, static_folder=WEB_DIR)
CORS(app)  # Enable CORS for frontend

# Ana sayfa
@app.route('/')
def index():
    return send_from_directory(WEB_DIR, 'index.html')

# Statik dosyalar (CSS, JS, JSON)
@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory(WEB_DIR, filename)

# Global analyzer instance
analyzer = None

def get_analyzer():
    global analyzer
    if analyzer is None:
        print("Loading models...")
        # Mutlak yollar kullan
        classifier_path = os.path.join(BASE_DIR, "saved_models", "berturk")
        ner_path = os.path.join(BASE_DIR, "saved_models", "ner_model")
        
        print(f"  Classifier: {classifier_path}")
        print(f"  NER: {ner_path}")
        
        analyzer = TweetAnalyzer(
            classifier_path=classifier_path,
            ner_path=ner_path,
            verbose=True
        )
    return analyzer

# In-memory fallback storage
city_stats = {}
processed_tweets = []

# Telegram bot durumu - True ise mesajları işliyor, False ise işlemiyor
bot_active = True

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({"status": "ok", "message": "API is running"})

@app.route('/api/bot/status', methods=['GET', 'POST'])
def bot_status():
    """Get or set bot status"""
    global bot_active
    
    if request.method == 'GET':
        return jsonify({"active": bot_active})
    
    # POST - toggle or set status
    data = request.get_json(silent=True) or {}
    if 'active' in data:
        bot_active = data['active']
    else:
        # Toggle
        bot_active = not bot_active
    
    status_text = "aktif" if bot_active else "pasif"
    return jsonify({"active": bot_active, "message": f"Bot şimdi {status_text}"})


@app.route('/api/analyze', methods=['POST'])
def analyze_tweet():
    """Analyze a tweet using trained models - sadece analiz, saklama yok"""
    data = request.json
    text = data.get('text', '')
    
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    try:
        analyzer = get_analyzer()
        result = analyzer.analyze(text)
        
        # Create response - sadece analiz sonucu, saklama yapmıyoruz
        response = {
            "text": result.text,
            "preprocessed_text": result.preprocessed_text,
            "is_help_request": result.is_help_request,
            "confidence": round(result.confidence, 4),
            "entities": result.entities if result.entities else {},
            "status": "acil" if result.is_help_request else "normal"
        }
        
        return jsonify(response)
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/tweets', methods=['GET', 'POST'])
def handle_tweets():
    """Get all processed tweets or add a new one"""
    global processed_tweets, city_stats
    
    if request.method == 'GET':
        # Neo4j'den çek (varsa)
        if USE_NEO4J and db:
            try:
                neo4j_tweets = db.get_tweets(limit=50)
                if neo4j_tweets:
                    return jsonify({"tweets": neo4j_tweets})
            except Exception as e:
                print(f"⚠️ Neo4j sorgu hatası: {e}")
        # Fallback: in-memory
        return jsonify({"tweets": processed_tweets[:50]})
    
    # POST - Add new tweet (from Telegram or other sources)
    data = request.get_json(silent=True) or {}
    text = data.get('text', '')
    source = data.get('source', 'unknown')
    
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    try:
        analyzer = get_analyzer()
        result = analyzer.analyze(text)
        
        # Create tweet data
        from datetime import datetime
        
        # ID belirleme - Neo4j varsa oradan, yoksa in-memory'den
        if USE_NEO4J and db:
            tweet_id = db.get_next_tweet_id()
        else:
            tweet_id = len(processed_tweets) + 1
        
        tweet_data = {
            "id": tweet_id,
            "text": result.text,
            "entities": result.entities if result.entities else {},
            "confidence": round(result.confidence, 4),
            "is_help_request": result.is_help_request,
            "status": "acil" if result.is_help_request else "normal",
            "source": source,
            "time": datetime.now().strftime("%H:%M"),
            "timestamp": datetime.now().isoformat()
        }
        
        # Neo4j'ye kaydet (varsa)
        if USE_NEO4J and db:
            db.save_tweet(tweet_data)
        
        # In-memory'ye de kaydet (fallback ve hız için)
        processed_tweets.insert(0, tweet_data)
        
        # Keep only last 100 tweets in memory
        if len(processed_tweets) > 100:
            processed_tweets = processed_tweets[:100]
        
        # Update city stats if help request with location
        if result.is_help_request and result.entities and 'İL' in result.entities:
            for il in result.entities['İL']:
                city_key = il.lower().replace('ı', 'i').replace('ş', 's').replace('ğ', 'g').replace('ü', 'u').replace('ö', 'o').replace('ç', 'c')
                if city_key not in city_stats:
                    city_stats[city_key] = {"name": il, "urgent": 0, "resolved": 0}
                city_stats[city_key]['urgent'] += 1
        
        return jsonify({
            "success": True,
            "tweet": tweet_data,
            "is_help_request": result.is_help_request
        }), 201
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/tweets/<int:tweet_id>/resolve', methods=['POST'])
def resolve_tweet(tweet_id):
    """Mark a tweet as resolved"""
    global city_stats
    
    # Neo4j'de güncelle (varsa)
    if USE_NEO4J and db:
        db.resolve_tweet(tweet_id)
    
    # In-memory'de de güncelle
    for tweet in processed_tweets:
        if tweet['id'] == tweet_id:
            # Zaten çözülmüşse tekrar işleme
            if tweet['status'] == 'cozuldu':
                return jsonify({"success": True, "tweet": tweet, "message": "Zaten çözüldü"})
            
            tweet['status'] = 'cozuldu'
            
            # City stats güncelle - resolved artır, urgent azalt
            entities = tweet.get('entities', {})
            if entities and 'İL' in entities:
                for il in entities['İL']:
                    city_key = il.lower().replace('ı', 'i').replace('ş', 's').replace('ğ', 'g').replace('ü', 'u').replace('ö', 'o').replace('ç', 'c')
                    if city_key in city_stats:
                        city_stats[city_key]['resolved'] += 1
                        if city_stats[city_key]['urgent'] > 0:
                            city_stats[city_key]['urgent'] -= 1
            
            return jsonify({"success": True, "tweet": tweet})
    return jsonify({"error": "Tweet not found"}), 404

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get overall statistics"""
    total_urgent = sum(c['urgent'] for c in city_stats.values())
    total_resolved = sum(c['resolved'] for c in city_stats.values())
    total_locations = len(processed_tweets)
    
    return jsonify({
        "urgent": total_urgent,
        "resolved": total_resolved,
        "locations": total_locations,
        "today": len([t for t in processed_tweets if t.get('status') == 'acil'])
    })

@app.route('/api/cities', methods=['GET'])
def get_cities():
    """Get all city statistics"""
    # Neo4j'den çek (varsa)
    if USE_NEO4J and db:
        neo4j_stats = db.get_city_stats()
        if neo4j_stats:
            return jsonify(neo4j_stats)
    return jsonify(city_stats)

@app.route('/api/cities/<city_id>', methods=['GET'])
def get_city(city_id):
    """Get statistics for a specific city"""
    if city_id in city_stats:
        return jsonify(city_stats[city_id])
    return jsonify({"error": "City not found"}), 404

@app.route('/api/batch-analyze', methods=['POST'])
def batch_analyze():
    """Analyze multiple tweets"""
    data = request.json
    texts = data.get('texts', [])
    
    if not texts:
        return jsonify({"error": "No texts provided"}), 400
    
    analyzer = get_analyzer()
    results = []
    
    for text in texts:
        result = analyzer.analyze(text)
        results.append({
            "text": result.text,
            "is_help_request": result.is_help_request,
            "confidence": round(result.confidence, 4),
            "entities": result.entities if result.entities else {}
        })
    
    return jsonify({"results": results})


# ==========================================
# ANALİTİK ENDPOINTS
# ==========================================

@app.route('/api/analytics/timeline', methods=['GET'])
def get_timeline():
    """Saatlik mesaj akışı - zaman serisi grafiği için"""
    from collections import defaultdict
    from datetime import datetime, timedelta
    
    # Son 24 saati saatlik olarak grupla
    hourly_data = defaultdict(lambda: {"urgent": 0, "normal": 0})
    
    for tweet in processed_tweets:
        timestamp = tweet.get('timestamp')
        if timestamp:
            try:
                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                hour_key = dt.strftime("%H:00")
                if tweet.get('status') == 'acil':
                    hourly_data[hour_key]['urgent'] += 1
                else:
                    hourly_data[hour_key]['normal'] += 1
            except:
                pass
    
    # Son 12 saati sırala
    hours = []
    now = datetime.now()
    for i in range(11, -1, -1):
        hour = (now - timedelta(hours=i)).strftime("%H:00")
        hours.append({
            "hour": hour,
            "urgent": hourly_data[hour]['urgent'],
            "normal": hourly_data[hour]['normal']
        })
    
    return jsonify({"timeline": hours})


@app.route('/api/analytics/needs', methods=['GET'])
def get_needs_breakdown():
    """İhtiyaç tipi breakdown - pasta grafiği için"""
    needs = {
        "enkaz": 0,
        "saglik": 0,
        "gida": 0,
        "barinma": 0,
        "diger": 0
    }
    
    need_keywords = {
        "enkaz": ["enkaz", "göçük", "yıkık", "çökmüş", "kurtarma"],
        "saglik": ["ilaç", "doktor", "hastane", "yaralı", "ambulans", "sağlık", "kan"],
        "gida": ["su", "yemek", "gıda", "ekmek", "yiyecek", "içecek", "mama"],
        "barinma": ["çadır", "battaniye", "yatak", "barınma", "mont", "kıyafet", "ısınma"]
    }
    
    for tweet in processed_tweets:
        text = tweet.get('text', '').lower()
        entities = tweet.get('entities', {})
        matched = False
        
        # Entity'lerden kontrol et
        for category in ['ENKAZ', 'DURUM']:
            if category in entities and entities[category]:
                needs['enkaz'] += 1
                matched = True
                break
        
        if not matched:
            for category in ['SAĞLIK', 'TIBBİ']:
                if category in entities and entities[category]:
                    needs['saglik'] += 1
                    matched = True
                    break
        
        if not matched:
            if 'GIDA' in entities and entities['GIDA']:
                needs['gida'] += 1
                matched = True
        
        if not matched:
            if 'BARINMA' in entities and entities['BARINMA']:
                needs['barinma'] += 1
                matched = True
        
        # Keyword'lerden kontrol et
        if not matched:
            for need_type, keywords in need_keywords.items():
                if any(kw in text for kw in keywords):
                    needs[need_type] += 1
                    matched = True
                    break
        
        if not matched and tweet.get('status') == 'acil':
            needs['diger'] += 1
    
    return jsonify({"needs": needs})


@app.route('/api/export/<format_type>', methods=['GET'])
def export_data(format_type):
    """Veri dışa aktarma - JSON, CSV formatlarında"""
    from datetime import datetime
    
    export_data = {
        "export_date": datetime.now().isoformat(),
        "total_tweets": len(processed_tweets),
        "tweets": processed_tweets,
        "city_stats": city_stats,
        "summary": {
            "urgent": len([t for t in processed_tweets if t.get('status') == 'acil']),
            "resolved": len([t for t in processed_tweets if t.get('status') == 'cozuldu']),
            "normal": len([t for t in processed_tweets if t.get('status') == 'normal'])
        }
    }
    
    if format_type == 'json':
        return jsonify(export_data)
    
    elif format_type == 'csv':
        # CSV formatında döndür
        import io
        output = io.StringIO()
        output.write("id,text,status,confidence,source,time,entities\n")
        for tweet in processed_tweets:
            entities_str = str(tweet.get('entities', {})).replace(',', ';')
            output.write(f"{tweet.get('id','')},{tweet.get('text','').replace(',', ' ')},{tweet.get('status','')},{tweet.get('confidence','')},{tweet.get('source','')},{tweet.get('time','')},\"{entities_str}\"\n")
        
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={"Content-Disposition": "attachment;filename=afet_rapor.csv"}
        )
    
    else:
        return jsonify({"error": "Geçersiz format. Desteklenen: json, csv"}), 400


# ==========================================
# KAYNAK (RESOURCE) ENDPOINTS
# ==========================================

@app.route('/api/resources', methods=['GET', 'POST'])
def handle_resources():
    """Kaynak listele veya ekle"""
    if request.method == 'GET':
        location = request.args.get('location')
        resource_type = request.args.get('type')
        
        if USE_NEO4J and db:
            try:
                resources = db.get_resources(location=location, resource_type=resource_type)
                return jsonify({"resources": resources})
            except Exception as e:
                print(f"Neo4j resource error: {e}")
        return jsonify({"resources": []})
    
    # POST - Yeni kaynak ekle
    data = request.get_json(silent=True) or {}
    
    required_fields = ['type', 'quantity', 'location', 'provider_name', 'provider_phone']
    for field in required_fields:
        if not data.get(field):
            return jsonify({"error": f"'{field}' alanı zorunludur"}), 400
    
    try:
        quantity = int(data.get('quantity', 0))
        if quantity <= 0:
            return jsonify({"error": "Miktar 0'dan büyük olmalıdır"}), 400
    except ValueError:
        return jsonify({"error": "Miktar sayısal bir değer olmalıdır"}), 400
    
    if USE_NEO4J and db:
        resource_id = db.get_next_resource_id()
        resource_data = {
            "id": resource_id,
            "type": data.get('type'),
            "quantity": quantity,
            "location": data.get('location'),
            "provider_name": data.get('provider_name'),
            "provider_phone": data.get('provider_phone'),
            "notes": data.get('notes', '')
        }
        
        db.save_resource(resource_data)
        return jsonify({"success": True, "resource": resource_data}), 201
    
    return jsonify({"error": "Veritabanı bağlantısı yok"}), 500


@app.route('/api/resources/<int:resource_id>', methods=['GET', 'DELETE'])
def handle_resource(resource_id):
    """Tek kaynak işlemleri"""
    if request.method == 'GET':
        if USE_NEO4J and db:
            resource = db.get_resource_by_id(resource_id)
            if resource:
                return jsonify(resource)
        return jsonify({"error": "Kaynak bulunamadı"}), 404
    
    # DELETE
    if USE_NEO4J and db:
        db.delete_resource(resource_id)
        return jsonify({"success": True})
    return jsonify({"error": "Veritabanı bağlantısı yok"}), 500


# ==========================================
# ESLESTIRME (MATCHING) ENDPOINTS
# ==========================================

@app.route('/api/matches', methods=['GET', 'POST'])
def handle_matches():
    """Eşleştirme listele veya oluştur"""
    if request.method == 'GET':
        include_cancelled = request.args.get('include_cancelled', 'false').lower() == 'true'
        
        if USE_NEO4J and db:
            try:
                matches = db.get_matches(include_cancelled=include_cancelled)
                return jsonify({"matches": matches})
            except Exception as e:
                print(f"Neo4j matches error: {e}")
        return jsonify({"matches": []})
    
    # POST - Eşleştirme oluştur
    data = request.get_json(silent=True) or {}
    
    resource_id = data.get('resource_id')
    tweet_id = data.get('tweet_id')
    quantity = data.get('quantity')
    
    if not all([resource_id, tweet_id, quantity]):
        return jsonify({"error": "resource_id, tweet_id ve quantity zorunludur"}), 400
    
    try:
        quantity = int(quantity)
        if quantity <= 0:
            return jsonify({"error": "Miktar 0'dan büyük olmalıdır"}), 400
    except ValueError:
        return jsonify({"error": "Miktar sayısal bir değer olmalıdır"}), 400
    
    if USE_NEO4J and db:
        # Stok kontrolü
        resource = db.get_resource_by_id(resource_id)
        if not resource:
            return jsonify({"error": "Kaynak bulunamadı"}), 404
        
        if resource.get('quantity', 0) < quantity:
            return jsonify({
                "error": f"Yetersiz stok! Mevcut: {resource.get('quantity')}, İstenen: {quantity}"
            }), 400
        
        match_id = db.create_match(resource_id, tweet_id, quantity)
        if match_id:
            return jsonify({
                "success": True, 
                "match_id": match_id,
                "message": f"{quantity} adet '{resource.get('type')}' eşleştirildi"
            }), 201
        return jsonify({"error": "Eşleştirme oluşturulamadı"}), 500
    
    return jsonify({"error": "Veritabanı bağlantısı yok"}), 500


@app.route('/api/matches/<int:match_id>/cancel', methods=['POST'])
def cancel_match(match_id):
    """Eşleştirmeyi iptal et"""
    if USE_NEO4J and db:
        success = db.cancel_match(match_id)
        if success:
            return jsonify({"success": True, "message": "Eşleştirme iptal edildi, stok geri yüklendi"})
        return jsonify({"error": "Eşleştirme bulunamadı veya zaten iptal edilmiş"}), 404
    return jsonify({"error": "Veritabanı bağlantısı yok"}), 500


@app.route('/api/tweets/<int:tweet_id>/matching-resources', methods=['GET'])
def get_matching_resources(tweet_id):
    """Bir tweet için uygun kaynakları getir"""
    if USE_NEO4J and db:
        try:
            resources = db.get_matching_resources(tweet_id)
            return jsonify({"resources": resources})
        except Exception as e:
            print(f"Neo4j matching error: {e}")
    return jsonify({"resources": []})


if __name__ == '__main__':
    print("\n" + "=" * 50)
    print("   AFET KOORDİNASYON API")
    print("=" * 50)
    print("\nStarting server...")
    
    # Pre-load models
    get_analyzer()
    
    print("\n✅ API ready at http://localhost:5000")
    print("   - POST /api/analyze - Analyze a tweet")
    print("   - GET  /api/tweets  - Get processed tweets")
    print("   - GET  /api/cities  - Get city statistics")
    print("   - GET  /api/stats   - Get overall stats")
    print("\n" + "=" * 50 + "\n")
    
    app.run(host='0.0.0.0', port=5000, debug=False)
