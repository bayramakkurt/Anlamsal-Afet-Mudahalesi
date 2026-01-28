# -*- coding: utf-8 -*-
"""
NEO4J DATABASE HANDLER - v2
===========================
Dinamik graf yapısı - NER çıktıları aynen saklanır.

Graf Modeli:
- (Tweet) - Ham tweet + analiz sonucu
- (Entity {type, value}) - NER'den çıkan tüm varlıklar
- (Tweet)-[:MENTIONS]->(Entity) - Tweet-entity ilişkisi
- (Source) - Veri kaynağı (Telegram, Twitter, vs.)
"""

import os
from datetime import datetime
from typing import Dict, List, Optional, Any
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()


class Neo4jHandler:
    """Neo4j veritabanı işlemleri - Dinamik yapı"""
    
    def __init__(self, uri: str = None, user: str = None, password: str = None):
        self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = user or os.getenv("NEO4J_USER", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "password")
        
        self.driver = None
        self._connect()
    
    def _connect(self):
        """Veritabanına bağlan"""
        try:
            print(f"[*] Neo4j baglantisi deneniyor...")
            print(f"   URI: {self.uri}")
            print(f"   User: {self.user}")
            
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            self.driver.verify_connectivity()
            print(f"[+] Neo4j baglantisi basarili!")
        except Exception as e:
            print(f"[!] Neo4j baglanti hatasi: {e}")
            print(f"   Hata tipi: {type(e).__name__}")
            print("   In-memory mode'da calisiliyor...")
            self.driver = None
    
    def is_connected(self) -> bool:
        return self.driver is not None
    
    def close(self):
        if self.driver:
            self.driver.close()
    
    # ==========================================
    # DATABASE MANAGEMENT
    # ==========================================
    
    def reset_database(self):
        """Veritabanını tamamen sıfırla"""
        if not self.is_connected():
            return False
        
        with self.driver.session() as session:
            print("[*] Tum veriler siliniyor...")
            session.run("MATCH (n) DETACH DELETE n")
            
            print("[*] Indexler olusturuluyor...")
            indexes = [
                "CREATE INDEX tweet_id IF NOT EXISTS FOR (t:Tweet) ON (t.id)",
                "CREATE INDEX tweet_status IF NOT EXISTS FOR (t:Tweet) ON (t.status)",
                "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
                "CREATE INDEX entity_value IF NOT EXISTS FOR (e:Entity) ON (e.value)",
                "CREATE INDEX source_name IF NOT EXISTS FOR (s:Source) ON (s.name)",
            ]
            for idx in indexes:
                try:
                    session.run(idx)
                except:
                    pass
            
            print("[+] Veritabani sifirlandi - Bos ve hazir!")
            return True
    
    def init_schema(self):
        """Şema indexlerini oluştur (veri eklemeden)"""
        if not self.is_connected():
            return
        
        with self.driver.session() as session:
            indexes = [
                "CREATE INDEX tweet_id IF NOT EXISTS FOR (t:Tweet) ON (t.id)",
                "CREATE INDEX tweet_status IF NOT EXISTS FOR (t:Tweet) ON (t.status)",
                "CREATE INDEX tweet_timestamp IF NOT EXISTS FOR (t:Tweet) ON (t.timestamp)",
                "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
                "CREATE INDEX entity_value IF NOT EXISTS FOR (e:Entity) ON (e.value)",
            ]
            for idx in indexes:
                try:
                    session.run(idx)
                except:
                    pass
            print("[+] Neo4j semasi hazir (bos veritabani)")
    
    # ==========================================
    # TWEET OPERATIONS
    # ==========================================
    
    def save_tweet(self, tweet_data: Dict) -> Optional[int]:
        """
        Tweet'i tüm NER çıktılarıyla kaydet.
        
        tweet_data örneği:
        {
            "id": 1,
            "text": "Hatay Antakya'da enkaz altında 3 kişi...",
            "entities": {
                "İL": ["Hatay"],
                "İLÇE": ["Antakya"],
                "DURUM": ["enkaz altında"],
                "KİŞİ_SAYISI": ["3 kişi"]
            },
            "status": "acil",
            "source": "telegram:AfetKoordinasyon",
            ...
        }
        """
        if not self.is_connected():
            return None
        
        with self.driver.session() as session:
            tweet_id = tweet_data.get('id')
            
            # 1. Tweet node oluştur
            session.run("""
                CREATE (t:Tweet {
                    id: $id,
                    text: $text,
                    preprocessed_text: $preprocessed_text,
                    status: $status,
                    confidence: $confidence,
                    is_help_request: $is_help_request,
                    source: $source,
                    time: $time,
                    timestamp: $timestamp
                })
            """,
                id=tweet_id,
                text=tweet_data.get('text', ''),
                preprocessed_text=tweet_data.get('preprocessed_text', ''),
                status=tweet_data.get('status', 'normal'),
                confidence=tweet_data.get('confidence', 0),
                is_help_request=tweet_data.get('is_help_request', False),
                source=tweet_data.get('source', 'unknown'),
                time=tweet_data.get('time', ''),
                timestamp=tweet_data.get('timestamp', datetime.now().isoformat())
            )
            
            # 2. Entity'leri oluştur ve tweet'e bağla
            entities = tweet_data.get('entities', {})
            for entity_type, values in entities.items():
                if values:
                    for value in values:
                        if value:  # None veya boş değilse
                            session.run("""
                                MATCH (t:Tweet {id: $tweet_id})
                                MERGE (e:Entity {type: $entity_type, value: $value})
                                MERGE (t)-[:MENTIONS]->(e)
                            """, tweet_id=tweet_id, entity_type=entity_type, value=value)
            
            # 3. Source node oluştur ve bağla
            source = tweet_data.get('source', '')
            if source:
                session.run("""
                    MATCH (t:Tweet {id: $tweet_id})
                    MERGE (s:Source {name: $source})
                    MERGE (t)-[:FROM]->(s)
                """, tweet_id=tweet_id, source=source)
            
            return tweet_id
    
    def get_tweets(self, limit: int = 50, status: str = None) -> List[Dict]:
        """Tweet'leri entity'leriyle birlikte getir"""
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            query = "MATCH (t:Tweet)"
            if status:
                query += " WHERE t.status = $status"
            
            query += """
                OPTIONAL MATCH (t)-[:MENTIONS]->(e:Entity)
                WITH t, collect({type: e.type, value: e.value}) as entities
                RETURN t, entities
                ORDER BY t.timestamp DESC
                LIMIT $limit
            """
            
            result = session.run(query, limit=limit, status=status)
            
            tweets = []
            for record in result:
                tweet_node = record['t']
                tweet = dict(tweet_node)
                
                # DateTime objelerini string'e çevir
                for key, value in list(tweet.items()):
                    if hasattr(value, 'isoformat'):
                        tweet[key] = value.isoformat()
                    elif hasattr(value, 'to_native'):
                        tweet[key] = str(value)
                
                # Entity'leri grupla (type -> [values])
                entities_grouped = {}
                for ent in record['entities']:
                    if ent['type'] and ent['value']:
                        if ent['type'] not in entities_grouped:
                            entities_grouped[ent['type']] = []
                        entities_grouped[ent['type']].append(ent['value'])
                
                tweet['entities'] = entities_grouped
                tweets.append(tweet)
            
            return tweets
    
    def get_tweet_by_id(self, tweet_id: int) -> Optional[Dict]:
        """Belirli bir tweet'i getir"""
        if not self.is_connected():
            return None
        
        tweets = self.get_tweets(limit=1000)
        for t in tweets:
            if t.get('id') == tweet_id:
                return t
        return None
    
    def resolve_tweet(self, tweet_id: int) -> bool:
        """Tweet'i çözüldü olarak işaretle"""
        if not self.is_connected():
            return False
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (t:Tweet {id: $tweet_id})
                WHERE t.status <> 'cozuldu'
                SET t.status = 'cozuldu'
                RETURN t.id as id
            """, tweet_id=tweet_id)
            
            return result.single() is not None
    
    def get_next_tweet_id(self) -> int:
        """Sonraki tweet ID'sini al"""
        if not self.is_connected():
            return 1
        
        with self.driver.session() as session:
            result = session.run("MATCH (t:Tweet) RETURN max(t.id) as max_id")
            record = result.single()
            max_id = record['max_id'] if record and record['max_id'] else 0
            return max_id + 1
    
    # ==========================================
    # ENTITY QUERIES
    # ==========================================
    
    def get_entities_by_type(self, entity_type: str) -> List[Dict]:
        """Belirli tipteki tüm entity'leri getir"""
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity {type: $entity_type})<-[:MENTIONS]-(t:Tweet)
                WITH e.value as value, count(t) as mention_count,
                     sum(CASE WHEN t.status = 'acil' THEN 1 ELSE 0 END) as urgent_count
                RETURN value, mention_count, urgent_count
                ORDER BY mention_count DESC
            """, entity_type=entity_type)
            
            return [dict(record) for record in result]
    
    def get_city_stats(self) -> Dict:
        """İL bazında istatistikler (harita için)"""
        if not self.is_connected():
            return {}
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity {type: 'İL'})<-[:MENTIONS]-(t:Tweet)
                WITH e.value as city_name,
                     count(t) as total,
                     sum(CASE WHEN t.status = 'acil' THEN 1 ELSE 0 END) as urgent,
                     sum(CASE WHEN t.status = 'cozuldu' THEN 1 ELSE 0 END) as resolved
                RETURN city_name, total, urgent, resolved
            """)
            
            stats = {}
            for record in result:
                city_name = record['city_name']
                # Key oluştur (Türkçe karakterleri dönüştür)
                city_key = city_name.lower()
                for old, new in [('ı', 'i'), ('ş', 's'), ('ğ', 'g'), ('ü', 'u'), ('ö', 'o'), ('ç', 'c')]:
                    city_key = city_key.replace(old, new)
                
                stats[city_key] = {
                    'name': city_name,
                    'total': record['total'],
                    'urgent': record['urgent'],
                    'resolved': record['resolved']
                }
            
            return stats
    
    # ==========================================
    # ANALYTICS
    # ==========================================
    
    def get_needs_breakdown(self) -> Dict:
        """İhtiyaç tipi dağılımı"""
        if not self.is_connected():
            return {"enkaz": 0, "saglik": 0, "gida": 0, "barinma": 0, "diger": 0}
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)<-[:MENTIONS]-(t:Tweet)
                WHERE e.type IN ['ENKAZ', 'DURUM', 'SAĞLIK', 'TIBBİ', 'GIDA', 'BARINMA', 'İHTİYAÇ']
                RETURN e.type as type, count(DISTINCT t) as count
            """)
            
            needs = {"enkaz": 0, "saglik": 0, "gida": 0, "barinma": 0, "diger": 0}
            type_mapping = {
                'ENKAZ': 'enkaz', 'DURUM': 'enkaz',
                'SAĞLIK': 'saglik', 'TIBBİ': 'saglik',
                'GIDA': 'gida',
                'BARINMA': 'barinma',
                'İHTİYAÇ': 'diger'
            }
            
            for record in result:
                category = type_mapping.get(record['type'], 'diger')
                needs[category] += record['count']
            
            return needs
    
    def get_timeline(self, hours: int = 12) -> List[Dict]:
        """Saatlik mesaj akışı"""
        if not self.is_connected():
            return []
        
        from datetime import timedelta
        now = datetime.now()
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (t:Tweet)
                WHERE t.timestamp IS NOT NULL
                RETURN t.timestamp as ts, t.status as status
            """)
            
            hourly = {}
            for i in range(hours):
                hour = (now - timedelta(hours=hours-1-i)).strftime("%H:00")
                hourly[hour] = {"hour": hour, "urgent": 0, "normal": 0}
            
            for record in result:
                try:
                    ts = record['ts']
                    if ts:
                        if hasattr(ts, 'isoformat'):
                            dt = ts.to_native() if hasattr(ts, 'to_native') else ts
                        else:
                            dt = datetime.fromisoformat(str(ts).replace('Z', '+00:00'))
                        
                        hour_key = dt.strftime("%H:00")
                        if hour_key in hourly:
                            if record['status'] == 'acil':
                                hourly[hour_key]['urgent'] += 1
                            else:
                                hourly[hour_key]['normal'] += 1
                except:
                    pass
            
            return list(hourly.values())
    
    def get_all_entity_types(self) -> List[str]:
        """Tüm entity tiplerini listele"""
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)
                RETURN DISTINCT e.type as type, count(*) as count
                ORDER BY count DESC
            """)
            return [record['type'] for record in result]
    
    def get_graph_overview(self) -> Dict:
        """Graf özeti - kaç node, kaç relationship"""
        if not self.is_connected():
            return {}
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (t:Tweet) WITH count(t) as tweets
                MATCH (e:Entity) WITH tweets, count(e) as entities
                MATCH ()-[r:MENTIONS]->() WITH tweets, entities, count(r) as mentions
                RETURN tweets, entities, mentions
            """)
            record = result.single()
            if record:
                return {
                    'tweets': record['tweets'],
                    'entities': record['entities'],
                    'mentions': record['mentions']
                }
            return {'tweets': 0, 'entities': 0, 'mentions': 0}
    
    # ==========================================
    # RESOURCE (KAYNAK) OPERATIONS
    # ==========================================
    
    def save_resource(self, resource_data: Dict) -> Optional[int]:
        """
        Kaynak ekle (eldeki yardim malzemesi).
        
        resource_data ornegi:
        {
            "id": 1,
            "type": "su",  # su, yemek, cadir, battaniye, vs.
            "quantity": 500,
            "location": "Hatay",  # Il
            "provider_name": "Ahmet Yilmaz",
            "provider_phone": "05551234567",
            "notes": "Temiz icme suyu"
        }
        """
        if not self.is_connected():
            return None
        
        with self.driver.session() as session:
            resource_id = resource_data.get('id')
            
            # Resource node olustur
            session.run("""
                CREATE (r:Resource {
                    id: $id,
                    type: $type,
                    quantity: $quantity,
                    initial_quantity: $quantity,
                    location: $location,
                    provider_name: $provider_name,
                    provider_phone: $provider_phone,
                    notes: $notes,
                    created_at: $created_at,
                    is_active: true
                })
            """,
                id=resource_id,
                type=resource_data.get('type', ''),
                quantity=resource_data.get('quantity', 0),
                location=resource_data.get('location', ''),
                provider_name=resource_data.get('provider_name', ''),
                provider_phone=resource_data.get('provider_phone', ''),
                notes=resource_data.get('notes', ''),
                created_at=datetime.now().isoformat()
            )
            
            # Kaynak tipini Entity olarak da kaydet (eslestirme icin)
            resource_type = resource_data.get('type', '')
            if resource_type:
                session.run("""
                    MATCH (r:Resource {id: $resource_id})
                    MERGE (e:Entity {type: 'KAYNAK_TIPI', value: $resource_type})
                    MERGE (r)-[:PROVIDES]->(e)
                """, resource_id=resource_id, resource_type=resource_type)
            
            # Lokasyonu Entity olarak kaydet
            location = resource_data.get('location', '')
            if location:
                session.run("""
                    MATCH (r:Resource {id: $resource_id})
                    MERGE (e:Entity {type: 'IL', value: $location})
                    MERGE (r)-[:LOCATED_IN]->(e)
                """, resource_id=resource_id, location=location)
            
            return resource_id
    
    def get_resources(self, location: str = None, resource_type: str = None, 
                      only_available: bool = True) -> List[Dict]:
        """Kaynaklari listele"""
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            query = "MATCH (r:Resource)"
            conditions = []
            
            if only_available:
                conditions.append("r.is_active = true AND r.quantity > 0")
            if location:
                conditions.append("r.location = $location")
            if resource_type:
                conditions.append("r.type = $resource_type")
            
            if conditions:
                query += " WHERE " + " AND ".join(conditions)
            
            query += " RETURN r ORDER BY r.created_at DESC"
            
            result = session.run(query, location=location, resource_type=resource_type)
            
            resources = []
            for record in result:
                resource = dict(record['r'])
                # DateTime cevirisi
                for key, value in list(resource.items()):
                    if hasattr(value, 'isoformat'):
                        resource[key] = value.isoformat()
                resources.append(resource)
            
            return resources
    
    def get_resource_by_id(self, resource_id: int) -> Optional[Dict]:
        """Belirli bir kaynagi getir"""
        if not self.is_connected():
            return None
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (r:Resource {id: $resource_id})
                RETURN r
            """, resource_id=resource_id)
            
            record = result.single()
            if record:
                resource = dict(record['r'])
                for key, value in list(resource.items()):
                    if hasattr(value, 'isoformat'):
                        resource[key] = value.isoformat()
                return resource
            return None
    
    def get_next_resource_id(self) -> int:
        """Sonraki resource ID'sini al"""
        if not self.is_connected():
            return 1
        
        with self.driver.session() as session:
            result = session.run("MATCH (r:Resource) RETURN max(r.id) as max_id")
            record = result.single()
            max_id = record['max_id'] if record and record['max_id'] else 0
            return max_id + 1
    
    def update_resource_quantity(self, resource_id: int, new_quantity: int) -> bool:
        """Kaynak miktarini guncelle"""
        if not self.is_connected():
            return False
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (r:Resource {id: $resource_id})
                SET r.quantity = $new_quantity,
                    r.is_active = CASE WHEN $new_quantity > 0 THEN true ELSE false END
                RETURN r.id as id
            """, resource_id=resource_id, new_quantity=new_quantity)
            
            return result.single() is not None
    
    def delete_resource(self, resource_id: int) -> bool:
        """Kaynagi sil"""
        if not self.is_connected():
            return False
        
        with self.driver.session() as session:
            result = session.run("""
                MATCH (r:Resource {id: $resource_id})
                DETACH DELETE r
                RETURN count(*) as deleted
            """, resource_id=resource_id)
            return True
    
    # ==========================================
    # MATCHING (ESLESTIRME) OPERATIONS
    # ==========================================
    
    def create_match(self, resource_id: int, tweet_id: int, quantity: int) -> Optional[int]:
        """
        Kaynak-ihtiyac eslestirmesi olustur.
        Stoktan duser, eslestirme kaydeder.
        """
        if not self.is_connected():
            return None
        
        with self.driver.session() as session:
            # Kontrol: Kaynak var mi ve yeterli miktar var mi?
            check = session.run("""
                MATCH (r:Resource {id: $resource_id})
                RETURN r.quantity as available
            """, resource_id=resource_id)
            
            record = check.single()
            if not record or record['available'] < quantity:
                return None  # Yetersiz stok
            
            # Match ID olustur
            match_result = session.run("MATCH ()-[m:FULFILLED]->() RETURN max(m.id) as max_id")
            match_record = match_result.single()
            match_id = (match_record['max_id'] or 0) + 1 if match_record else 1
            
            # Eslestirme olustur ve stoktan dus
            session.run("""
                MATCH (r:Resource {id: $resource_id})
                MATCH (t:Tweet {id: $tweet_id})
                CREATE (r)-[:FULFILLED {
                    id: $match_id,
                    quantity: $quantity,
                    matched_at: $matched_at,
                    is_cancelled: false
                }]->(t)
                SET r.quantity = r.quantity - $quantity,
                    r.is_active = CASE WHEN r.quantity - $quantity > 0 THEN true ELSE false END
            """, 
                resource_id=resource_id, 
                tweet_id=tweet_id, 
                match_id=match_id,
                quantity=quantity,
                matched_at=datetime.now().isoformat()
            )
            
            # Tweet'i eslesti olarak isaretle
            session.run("""
                MATCH (t:Tweet {id: $tweet_id})
                SET t.status = 'eslesti'
            """, tweet_id=tweet_id)
            
            return match_id
    
    def cancel_match(self, match_id: int) -> bool:
        """
        Eslestirmeyi iptal et.
        Stogu geri yukle.
        """
        if not self.is_connected():
            return False
        
        with self.driver.session() as session:
            # Eslestirme bilgisini al
            result = session.run("""
                MATCH (r:Resource)-[m:FULFILLED {id: $match_id}]->(t:Tweet)
                WHERE m.is_cancelled = false
                RETURN r.id as resource_id, m.quantity as quantity, t.id as tweet_id
            """, match_id=match_id)
            
            record = result.single()
            if not record:
                return False
            
            # Stogu geri yukle ve eslestirmeyi iptal et
            session.run("""
                MATCH (r:Resource)-[m:FULFILLED {id: $match_id}]->(t:Tweet)
                SET m.is_cancelled = true,
                    m.cancelled_at = $cancelled_at,
                    r.quantity = r.quantity + m.quantity,
                    r.is_active = true,
                    t.status = 'acil'
            """, match_id=match_id, cancelled_at=datetime.now().isoformat())
            
            return True
    
    def get_matches(self, include_cancelled: bool = False) -> List[Dict]:
        """Tum eslesmeleri getir"""
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            query = """
                MATCH (r:Resource)-[m:FULFILLED]->(t:Tweet)
            """
            if not include_cancelled:
                query += " WHERE m.is_cancelled = false"
            
            query += """
                RETURN m.id as match_id, 
                       r.id as resource_id, r.type as resource_type, 
                       r.provider_name as provider_name, r.provider_phone as provider_phone,
                       r.location as resource_location,
                       t.id as tweet_id, t.text as tweet_text,
                       m.quantity as quantity, m.matched_at as matched_at,
                       m.is_cancelled as is_cancelled
                ORDER BY m.matched_at DESC
            """
            
            result = session.run(query)
            
            matches = []
            for record in result:
                match_data = dict(record)
                # DateTime cevirisi
                for key, value in list(match_data.items()):
                    if hasattr(value, 'isoformat'):
                        match_data[key] = value.isoformat()
                matches.append(match_data)
            
            return matches
    
    def get_matching_resources(self, tweet_id: int) -> List[Dict]:
        """
        Bir tweet icin uygun kaynaklari getir.
        Tweet'teki ihtiyac tipi ve lokasyona gore filtrele.
        """
        if not self.is_connected():
            return []
        
        with self.driver.session() as session:
            # Tweet'in lokasyonunu ve ihtiyaclarini al
            tweet_info = session.run("""
                MATCH (t:Tweet {id: $tweet_id})-[:MENTIONS]->(e:Entity)
                WHERE e.type IN ['IL', 'ILCE', 'GIDA', 'BARINMA', 'SAGLIK', 'IHTIYAC']
                RETURN collect({type: e.type, value: e.value}) as entities
            """, tweet_id=tweet_id)
            
            tweet_record = tweet_info.single()
            entities = tweet_record['entities'] if tweet_record else []
            
            # Lokasyonu bul
            location = None
            need_types = []
            for ent in entities:
                if ent['type'] == 'IL':
                    location = ent['value']
                elif ent['type'] in ['GIDA', 'BARINMA', 'SAGLIK', 'IHTIYAC']:
                    need_types.append(ent['value'])
            
            # Uygun kaynaklari getir (once ayni lokasyon, sonra diger)
            resources = []
            
            # Ayni lokasyondaki kaynaklar
            if location:
                result = session.run("""
                    MATCH (r:Resource)
                    WHERE r.is_active = true AND r.quantity > 0 AND r.location = $location
                    RETURN r, true as same_location
                    ORDER BY r.quantity DESC
                """, location=location)
                
                for record in result:
                    resource = dict(record['r'])
                    resource['same_location'] = True
                    for key, value in list(resource.items()):
                        if hasattr(value, 'isoformat'):
                            resource[key] = value.isoformat()
                    resources.append(resource)
            
            # Diger lokasyonlardaki kaynaklar
            result = session.run("""
                MATCH (r:Resource)
                WHERE r.is_active = true AND r.quantity > 0 
                      AND ($location IS NULL OR r.location <> $location)
                RETURN r, false as same_location
                ORDER BY r.quantity DESC
            """, location=location)
            
            for record in result:
                resource = dict(record['r'])
                resource['same_location'] = False
                for key, value in list(resource.items()):
                    if hasattr(value, 'isoformat'):
                        resource[key] = value.isoformat()
                resources.append(resource)
            
            return resources


# Singleton instance
_db_instance = None

def get_db() -> Neo4jHandler:
    """Veritabanı instance'ını getir (singleton)"""
    global _db_instance
    if _db_instance is None:
        _db_instance = Neo4jHandler()
        if _db_instance.is_connected():
            _db_instance.init_schema()
    return _db_instance


if __name__ == "__main__":
    # Test ve reset
    import sys
    
    db = get_db()
    
    if db.is_connected():
        if len(sys.argv) > 1 and sys.argv[1] == '--reset':
            db.reset_database()
        
        print("\n📊 Graf Özeti:")
        overview = db.get_graph_overview()
        print(f"   Tweet: {overview.get('tweets', 0)}")
        print(f"   Entity: {overview.get('entities', 0)}")
        print(f"   Mentions: {overview.get('mentions', 0)}")
        
        print("\n📍 Entity Tipleri:")
        types = db.get_all_entity_types()
        for t in types[:10]:
            print(f"   - {t}")
        
        print("\n✅ Neo4j bağlantısı test edildi!")
    else:
        print("\n⚠️ Neo4j'e bağlanılamadı.")
