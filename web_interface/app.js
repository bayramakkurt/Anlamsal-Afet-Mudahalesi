/**
 * AFET KOORDİNASYON - MAIN APP JS
 * Backend API ile entegre çalışır
 */

// ==========================================
// CONFIG
// ==========================================

const API_BASE = 'http://localhost:5000/api';
let map = null;
let cityMarkers = {};
let cityLayers = {};

// City coordinates for Turkey
const cityCoords = {
    "hatay": { lat: 36.2, lng: 36.15, name: "Hatay" },
    "kahramanmaras": { lat: 37.58, lng: 36.93, name: "Kahramanmaraş" },
    "adiyaman": { lat: 37.76, lng: 38.27, name: "Adıyaman" },
    "gaziantep": { lat: 37.07, lng: 37.38, name: "Gaziantep" },
    "malatya": { lat: 38.35, lng: 38.31, name: "Malatya" },
    "diyarbakir": { lat: 37.91, lng: 40.21, name: "Diyarbakır" },
    "sanliurfa": { lat: 37.16, lng: 38.79, name: "Şanlıurfa" },
    "adana": { lat: 37.0, lng: 35.32, name: "Adana" },
    "osmaniye": { lat: 37.07, lng: 36.25, name: "Osmaniye" },
    "kilis": { lat: 36.72, lng: 37.12, name: "Kilis" },
    "elazig": { lat: 38.67, lng: 39.22, name: "Elazığ" },
    "mersin": { lat: 36.8, lng: 34.63, name: "Mersin" },
    "ankara": { lat: 39.93, lng: 32.86, name: "Ankara" },
    "istanbul": { lat: 41.01, lng: 28.97, name: "İstanbul" },
    "izmir": { lat: 38.42, lng: 27.13, name: "İzmir" },
    "antalya": { lat: 36.88, lng: 30.7, name: "Antalya" },
    "konya": { lat: 37.87, lng: 32.48, name: "Konya" },
    "kayseri": { lat: 38.73, lng: 35.49, name: "Kayseri" },
    "sivas": { lat: 39.75, lng: 37.02, name: "Sivas" },
    "trabzon": { lat: 41.0, lng: 39.73, name: "Trabzon" },
    "erzurum": { lat: 39.9, lng: 41.27, name: "Erzurum" },
    "van": { lat: 38.49, lng: 43.38, name: "Van" },
    "bursa": { lat: 40.19, lng: 29.06, name: "Bursa" },
    "eskisehir": { lat: 39.77, lng: 30.52, name: "Eskişehir" },
    "samsun": { lat: 41.29, lng: 36.33, name: "Samsun" }
};

// City statistics
let cityStats = {};

// Processed tweets
let tweets = [];

// Chart instances
let needsChart = null;
let timelineChart = null;

// Filter State
let filterLock = false;

// ==========================================
// DOM ELEMENTS
// ==========================================

const tweetsContainer = document.getElementById('tweets-container');
const tweetInput = document.getElementById('tweet-input');
const analyzeBtn = document.getElementById('analyze-btn');
const clearBtn = document.getElementById('clear-btn');
const cityDetailsModal = document.getElementById('city-details-modal');
const popupClose = document.getElementById('popup-close');
const cityFilter = document.getElementById('city-filter');
const analysisResult = document.getElementById('analysis-result');
const loadingOverlay = document.getElementById('loading-overlay');
const toast = document.getElementById('toast');
const apiStatus = document.getElementById('api-status');
const filterLockToggle = document.getElementById('filter-lock-toggle');

// ==========================================
// API FUNCTIONS
// ==========================================

async function checkAPIHealth() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        if (response.ok) {
            apiStatus.querySelector('.status-dot').className = 'status-dot online';
            return true;
        }
    } catch (e) {
        apiStatus.querySelector('.status-dot').className = 'status-dot offline';
    }
    return false;
}

async function analyzeTweet(text) {
    showLoading(true);
    try {
        const response = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text })
        });
        const data = await response.json();
        showLoading(false);
        return data;
    } catch (e) {
        showLoading(false);
        // Fallback to local analysis
        return localAnalyze(text);
    }
}

async function fetchCityStats() {
    try {
        const response = await fetch(`${API_BASE}/cities`);
        cityStats = await response.json();
        updateMapColors();
        updateSidebarStats();
    } catch (e) {
        // Use default stats
        cityStats = getDefaultStats();
    }
}

async function checkBotStatus() {
    try {
        const response = await fetch(`${API_BASE}/bot/status`);
        const data = await response.json();
        updateBotButton(data.active);
    } catch (e) {
        console.log('Could not fetch bot status');
    }
}

async function toggleBot() {
    try {
        const response = await fetch(`${API_BASE}/bot/status`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})  // Boş body gönder
        });
        const data = await response.json();
        updateBotButton(data.active);
        showToast(data.message, data.active ? 'success' : 'info');
    } catch (e) {
        showToast('Bot durumu değiştirilemedi', 'error');
    }
}

function updateBotButton(isActive) {
    const botToggle = document.getElementById('bot-toggle');
    if (botToggle) {
        botToggle.className = `bot-toggle ${isActive ? 'active' : 'inactive'}`;
        botToggle.querySelector('span').textContent = isActive ? 'Bot Aktif' : 'Bot Pasif';
    }
}

async function fetchTweets() {
    try {
        const response = await fetch(`${API_BASE}/tweets`);
        const data = await response.json();
        const newTweets = data.tweets || [];

        // Yeni tweet kontrolü ve ses bildirimi
        if (typeof checkNewTweets === 'function') {
            checkNewTweets(newTweets.length);
        }

        tweets = newTweets;

        // Eğer filtre kilitli değilse veya ilk yükleme ise render et
        // Filtre kilitli ise de yeni verilerle mevcut filtreyi tekrar uygula (akış devam etsin ama filtre bozulmasın)
        applyFiltersAndRender();

    } catch (e) {
        console.log('Could not fetch tweets from API');
    }
}

async function resolveTweet(tweetId) {
    try {
        await fetch(`${API_BASE}/tweets/${tweetId}/resolve`, { method: 'POST' });
        showToast('Tweet çözüldü olarak işaretlendi');
        fetchTweets();
        fetchCityStats();  // İstatistikleri güncelle
    } catch (e) {
        // Local update
        const tweet = tweets.find(t => t.id === tweetId);
        if (tweet) {
            tweet.status = 'cozuldu';
            renderTweets();
            showToast('Tweet çözüldü olarak işaretlendi');
        }
    }
}

// ==========================================
// LOCAL ANALYSIS (Fallback)
// ==========================================

function localAnalyze(text) {
    const result = {
        'İL': [], 'İLÇE': [], 'ADRES': [], 'TELEFON': [],
        'BARINMA': [], 'GIDA': [], 'TIBBİ': [], 'EKİPMAN': [],
        'DURUM': [], 'KİŞİ_ADI': []
    };

    // İller
    const cities = ['Hatay', 'Kahramanmaraş', 'Adıyaman', 'Gaziantep', 'Malatya',
        'Diyarbakır', 'Adana', 'Osmaniye', 'Şanlıurfa', 'Kilis', 'Elazığ', 'Antep', 'Maraş'];

    // İlçeler
    const districts = ['Antakya', 'Samandağ', 'Defne', 'İskenderun', 'Pazarcık', 'Reyhanlı',
        'Elbistan', 'Nurdağı', 'Battalgazi', 'Merkez', 'Dulkadiroğlu', 'Onikişubat', 'Besni'];

    // İhtiyaçlar
    const barinma = ['çadır', 'battaniye', 'yatak', 'uyku tulumu', 'barınma', 'mont', 'kıyafet'];
    const gida = ['su', 'yemek', 'gıda', 'ekmek', 'yiyecek', 'içecek', 'mama', 'erzak'];
    const tibbi = ['ilaç', 'doktor', 'ambulans', 'tıbbi', 'sargı', 'yaralı', 'hastane', 'sağlık'];
    const ekipman = ['vinç', 'kepçe', 'iş makinesi', 'jeneratör', 'kurtarma ekibi', 'arama köpeği'];

    // Durumlar
    const statuses = ['enkaz altında', 'mahsur', 'kurtarılmayı bekliyor', 'hayat belirtisi', 'acil'];

    const textLower = text.toLowerCase();

    // İl/İlçe tespit
    cities.forEach(c => { if (textLower.includes(c.toLowerCase())) result['İL'].push(c); });
    districts.forEach(d => { if (textLower.includes(d.toLowerCase())) result['İLÇE'].push(d); });

    // Telefon numarası tespit (regex ile)
    const phoneRegex = /(?:0|\+90)?\s*(?:5\d{2}|\(5\d{2}\))\s*\d{3}\s*\d{2}\s*\d{2}/g;
    const phones = text.match(phoneRegex);
    if (phones) result['TELEFON'] = phones.map(p => p.replace(/\s/g, ''));

    // Adres tespit (mahalle, sokak, no)
    const adresRegex = /(?:[A-ZÇĞİÖŞÜa-zçğıöşü]+\s+(?:Mah(?:allesi)?|Sok(?:ak)?|Cad(?:desi)?|No|Apt))(?:[^,\.]+)?/gi;
    const adresler = text.match(adresRegex);
    if (adresler) result['ADRES'] = adresler.map(a => a.trim());

    // İhtiyaçlar tespit
    barinma.forEach(n => { if (textLower.includes(n)) result['BARINMA'].push(n.charAt(0).toUpperCase() + n.slice(1)); });
    gida.forEach(n => { if (textLower.includes(n)) result['GIDA'].push(n.charAt(0).toUpperCase() + n.slice(1)); });
    tibbi.forEach(n => { if (textLower.includes(n)) result['TIBBİ'].push(n.charAt(0).toUpperCase() + n.slice(1)); });
    ekipman.forEach(n => { if (textLower.includes(n)) result['EKİPMAN'].push(n.charAt(0).toUpperCase() + n.slice(1)); });

    // Durum tespit
    statuses.forEach(s => { if (textLower.includes(s)) result['DURUM'].push(s.charAt(0).toUpperCase() + s.slice(1)); });

    // Yardım tweeti mi?
    const helpKeywords = ['yardım', 'acil', 'enkaz', 'mahsur', 'lazım', 'ihtiyaç', 'gerekiyor', 'kurtarın'];
    const isHelp = helpKeywords.some(k => textLower.includes(k));

    // Boş değerleri temizle
    Object.keys(result).forEach(key => {
        result[key] = [...new Set(result[key])]; // Tekrarları kaldır
    });

    return {
        text: text,
        is_help_request: isHelp,
        confidence: isHelp ? 0.85 : 0.75,
        entities: result,
        status: isHelp ? 'acil' : 'normal'
    };
}

// ==========================================
// MAP FUNCTIONS - Custom SVG Harita
// ==========================================

function initMap() {
    // Custom SVG haritayı oluştur (turkey-map.js'den)
    if (typeof createTurkeyMap === 'function') {
        createTurkeyMap('map');
    }

    // Zoom kontrolleri için basit scale
    let currentScale = 1;
    const mapContainer = document.getElementById('map');

    document.getElementById('zoom-in').addEventListener('click', () => {
        currentScale = Math.min(2, currentScale + 0.2);
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(${currentScale})`;
    });

    document.getElementById('zoom-out').addEventListener('click', () => {
        currentScale = Math.max(0.5, currentScale - 0.2);
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(${currentScale})`;
    });

    document.getElementById('reset-view').addEventListener('click', () => {
        currentScale = 1;
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(1)`;
    });

    // Tam ekran butonu
    const fullscreenBtn = document.getElementById('fullscreen-btn');
    if (fullscreenBtn) {
        fullscreenBtn.addEventListener('click', () => {
            if (typeof toggleMapFullscreen === 'function') {
                toggleMapFullscreen();
            }
        });
    }
}

function updateMapColors() {
    // Custom harita renklendirme fonksiyonunu çağır
    if (typeof updateProvinceColors === 'function') {
        updateProvinceColors(cityStats);
    }
}

function focusCityOnMap(cityId) {
    // İli vurgula
    if (typeof highlightProvince === 'function') {
        highlightProvince(cityId);
    }
    showCityPopup(cityId);
}

// Orantılı renklendirme için toplam hesapla
function getProportionalColor(cityId) {
    const stats = cityStats[cityId] || { urgent: 0 };
    const count = stats.urgent;

    // Tüm şehirlerin toplam acil çağrısını bul
    const allCounts = Object.values(cityStats).map(s => s.urgent || 0).filter(c => c > 0);
    if (allCounts.length === 0) return '#374151';

    const maxCount = Math.max(...allCounts);
    const minCount = Math.min(...allCounts);

    if (count === 0) return '#374151'; // Gri - yok

    // Yüzde hesapla
    const range = maxCount - minCount || 1;
    const percentage = (count - minCount) / range;

    // Renk seç: Kırmızı > Turuncu > Sarı > Yeşil
    if (percentage >= 0.75) return '#dc2626'; // Kritik - Kırmızı
    if (percentage >= 0.5) return '#f59e0b';  // Yüksek - Turuncu
    if (percentage >= 0.25) return '#fbbf24'; // Orta - Sarı
    return '#22c55e';                          // Düşük - Yeşil
}

function getColorByCount(count) {
    // Backward compatibility için
    if (count >= 100) return '#dc2626';
    if (count >= 50) return '#f59e0b';
    if (count >= 10) return '#fbbf24';
    if (count > 0) return '#22c55e';
    return '#374151';
}

function showCityPopup(cityId) {
    const stats = cityStats[cityId] || getDefaultStats()[cityId] || {};
    const city = cityCoords[cityId];

    document.getElementById('popup-city-name').textContent = city?.name || cityId;
    document.getElementById('popup-urgent').textContent = stats.urgent || 0;
    document.getElementById('popup-resolved').textContent = stats.resolved || 0;
    document.getElementById('popup-enkaz').textContent = stats.enkaz || 0;
    document.getElementById('popup-saglik').textContent = stats.saglik || 0;
    document.getElementById('popup-gida').textContent = stats.gida || 0;
    document.getElementById('popup-barinma').textContent = stats.barinma || 0;

    // Update filter button
    document.getElementById('popup-filter').onclick = () => {
        cityFilter.value = cityId;
        filterTweets();
        hideCityPopup();
    };

    cityPopup.classList.add('active');

    // Center map on city
    if (city) {
        map.setView([city.lat, city.lng], 8);
    }
}

function hideCityPopup() {
    cityPopup.classList.remove('active');
}

function focusCityOnMap(cityId) {
    const city = cityCoords[cityId];
    if (city && map) {
        map.setView([city.lat, city.lng], 9);
        showCityPopup(cityId);
    }
}

// ==========================================
// TWEET RENDERING
// ==========================================

function createTweetCard(tweet) {
    const card = document.createElement('div');
    card.className = `tweet-card ${tweet.status === 'cozuldu' ? 'resolved' : ''} ${tweet.status === 'eslesti' ? 'matched' : ''}`;
    card.dataset.id = tweet.id;

    let entitiesHtml = '';
    const entities = tweet.entities || {};

    // Location entities
    ['İL', 'İLÇE', 'ADRES'].forEach(key => {
        if (entities[key]) {
            entities[key].forEach(val => {
                entitiesHtml += `<span class="entity-tag location"><i class="fas fa-map-marker-alt"></i> ${val}</span>`;
            });
        }
    });

    // Need entities
    ['BARINMA', 'GIDA', 'TIBBİ', 'EKİPMAN'].forEach(key => {
        if (entities[key]) {
            entities[key].forEach(val => {
                entitiesHtml += `<span class="entity-tag need"><i class="fas fa-exclamation-triangle"></i> ${val}</span>`;
            });
        }
    });

    // Person entities
    if (entities['KİŞİ_ADI']) {
        entities['KİŞİ_ADI'].forEach(val => {
            entitiesHtml += `<span class="entity-tag person"><i class="fas fa-user"></i> ${val}</span>`;
        });
    }

    // Phone/Contact entities
    if (entities['TELEFON']) {
        entities['TELEFON'].forEach(val => {
            entitiesHtml += `<span class="entity-tag contact"><i class="fas fa-phone"></i> ${val}</span>`;
        });
    }

    // Status entities
    if (entities['DURUM']) {
        entities['DURUM'].forEach(val => {
            entitiesHtml += `<span class="entity-tag status"><i class="fas fa-info-circle"></i> ${val}</span>`;
        });
    }

    const confidence = tweet.confidence ? `${(tweet.confidence * 100).toFixed(0)}%` : '';

    // Status text ve class - eslesti durumu eklendi
    let statusText, statusClass;
    switch (tweet.status) {
        case 'acil':
            statusText = 'ACİL';
            statusClass = 'acil';
            break;
        case 'cozuldu':
            statusText = 'ÇÖZÜLDÜ';
            statusClass = 'cozuldu';
            break;
        case 'eslesti':
            statusText = 'EŞLEŞTİ';
            statusClass = 'eslesti';
            break;
        default:
            statusText = 'NORMAL';
            statusClass = 'normal';
    }

    // Kaynak bilgisi - Telegram:KanalAdı formatından sadece kanal adını al
    let sourceInfo = '';
    if (tweet.source) {
        const sourceName = tweet.source.replace('telegram:', '').replace('Telegram:', '');
        sourceInfo = `<span class="source-badge"><i class="fab fa-telegram"></i> ${sourceName}</span>`;
    }

    // Buton durumları
    const canMatch = tweet.status === 'acil';
    const canResolve = tweet.status !== 'cozuldu';
    const isMatched = tweet.status === 'eslesti';

    // Yarı-otomatik eşleştirme - eşleşen kaynakları bul
    let matchingSuggestionsHtml = '';
    if (canMatch && typeof findMatchingResources === 'function') {
        const matchingResources = findMatchingResources(entities);
        if (matchingResources.length > 0) {
            const chips = matchingResources.slice(0, 3).map(r => `
                <span class="matching-chip" data-resource-id="${r.id}" data-tweet-id="${tweet.id}">
                    ${r.sameLocation ? '<i class="fas fa-map-marker-alt"></i>' : ''}
                    <span class="matching-chip-type">${r.type}</span>
                    <span class="matching-chip-quantity">${r.quantity}</span>
                </span>
            `).join('');

            matchingSuggestionsHtml = `
                <div class="tweet-matching-resources">
                    <div class="tweet-matching-header">
                        <i class="fas fa-lightbulb"></i>
                        Eşleşen Kaynaklar
                    </div>
                    <div class="matching-resource-chips">
                        ${chips}
                    </div>
                </div>
            `;
        }
    }

    card.innerHTML = `
        <div class="tweet-header">
            <div class="tweet-status">
                <span class="status-badge ${statusClass}">${statusText}</span>
                ${confidence ? `<span class="confidence-badge">${confidence}</span>` : ''}
                ${sourceInfo}
            </div>
            <span class="tweet-time">${tweet.time || 'Şimdi'}</span>
        </div>
        <div class="tweet-content">${highlightEntities(tweet.text, entities)}</div>
        ${entitiesHtml ? `<div class="tweet-entities">${entitiesHtml}</div>` : ''}
        ${matchingSuggestionsHtml}
        <div class="tweet-actions">
            <button class="tweet-btn btn-map" data-city="${getCityFromEntities(entities)}">
                <i class="fas fa-map-location-dot"></i> Haritada Göster
            </button>
            ${canMatch ? `
                <button class="tweet-btn match-btn btn-match">
                    <i class="fas fa-handshake"></i> Yardım Eşleştir
                </button>
            ` : ''}
            ${isMatched ? `
                <button class="tweet-btn btn-matched" disabled>
                    <i class="fas fa-check-double"></i> Eşleştirildi
                </button>
            ` : ''}
            <button class="tweet-btn btn-resolve" ${!canResolve ? 'disabled' : ''}>
                <i class="fas fa-check"></i> ${tweet.status === 'cozuldu' ? 'Çözüldü' : 'Çözüldü İşaretle'}
            </button>
            <button class="tweet-btn btn-share">
                <i class="fas fa-share"></i> Paylaş
            </button>
        </div>
    `;

    // Matching chip click events
    card.querySelectorAll('.matching-chip').forEach(chip => {
        chip.addEventListener('click', () => {
            const resourceId = parseInt(chip.dataset.resourceId);
            const matchingResource = resources.find(r => r.id === resourceId);
            if (matchingResource) {
                selectedResource = matchingResource;
                selectedTweetForMatch = tweet;

                // Doğrudan miktar sorma modal'ı aç
                const quantity = prompt(`${matchingResource.type} için gönderilecek miktar? (Mevcut: ${matchingResource.quantity})`);
                if (quantity && parseInt(quantity) > 0) {
                    const qty = parseInt(quantity);
                    if (qty > matchingResource.quantity) {
                        showToast(`Yetersiz stok! Mevcut: ${matchingResource.quantity}`, 'error');
                    } else {
                        // Eşleştirme yap
                        fetch(`${API_BASE}/matches`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({
                                resource_id: resourceId,
                                tweet_id: tweet.id,
                                quantity: qty
                            })
                        }).then(r => r.json()).then(data => {
                            if (data.success) {
                                showToast(`${qty} adet ${matchingResource.type} eşleştirildi!`, 'success');
                                fetchTweets();
                                fetchResources();
                            } else {
                                showToast(data.error || 'Eşleştirme başarısız', 'error');
                            }
                        });
                    }
                }
            }
        });
    });

    // Button events
    card.querySelector('.btn-map').addEventListener('click', (e) => {
        const cityId = e.currentTarget.dataset.city;
        if (cityId) focusCityOnMap(cityId);
    });

    // Match button event
    const matchBtn = card.querySelector('.btn-match');
    if (matchBtn) {
        matchBtn.addEventListener('click', () => {
            openMatchModal(tweet);
        });
    }

    card.querySelector('.btn-resolve').addEventListener('click', () => {
        resolveTweet(tweet.id);
    });

    card.querySelector('.btn-share').addEventListener('click', () => {
        navigator.clipboard.writeText(tweet.text);
        showToast('Tweet metni panoya kopyalandı');
    });

    return card;
}

function highlightEntities(text, entities) {
    let result = text;

    // Highlight locations
    ['İL', 'İLÇE', 'ADRES'].forEach(key => {
        if (entities[key]) {
            entities[key].forEach(val => {
                const regex = new RegExp(`(${escapeRegex(val)})`, 'gi');
                result = result.replace(regex, '<span class="highlight-location">$1</span>');
            });
        }
    });

    // Highlight needs
    ['BARINMA', 'GIDA', 'TIBBİ', 'EKİPMAN'].forEach(key => {
        if (entities[key]) {
            entities[key].forEach(val => {
                const regex = new RegExp(`(${escapeRegex(val)})`, 'gi');
                result = result.replace(regex, '<span class="highlight-need">$1</span>');
            });
        }
    });

    // Hashtags
    result = result.replace(/#(\w+)/g, '<span class="hashtag">#$1</span>');

    return result;
}

function escapeRegex(string) {
    return string.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function getCityFromEntities(entities) {
    if (entities['İL'] && entities['İL'].length > 0) {
        const cityName = entities['İL'][0].toLowerCase()
            .replace(/ı/g, 'i').replace(/ş/g, 's').replace(/ğ/g, 'g')
            .replace(/ü/g, 'u').replace(/ö/g, 'o').replace(/ç/g, 'c');
        return cityName;
    }
    return '';
}

// Filtreleme ve Render (Eski renderTweets ve filterTweets yerine)
function applyFiltersAndRender() {
    const selectedCity = cityFilter.value.toLowerCase();

    // Filtreleme
    const filteredTweets = tweets.filter(tweet => {
        let cityMatch = true;

        if (selectedCity) {
            const tweetCity = getCityFromEntities(tweet.entities || {});
            if (!tweetCity || !tweetCity.includes(selectedCity)) {
                cityMatch = false;
            }
        }

        // Diğer filtreler (deprecated kategori checkboxları) kaldırıldığı için sadece şehir ve aktiflik
        return cityMatch;
    });

    // Render
    if (filteredTweets.length === 0) {
        tweetsContainer.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-inbox"></i>
                <p>Görüntülenecek tweet yok</p>
                <p class="hint">${selectedCity ? 'Bu şehir için henüz tweet düşmedi' : 'Filtrenizi genişletmeyi deneyin'}</p>
            </div>
        `;
    } else {
        tweetsContainer.innerHTML = '';
        filteredTweets.forEach(tweet => {
            tweetsContainer.appendChild(createTweetCard(tweet));
        });
    }

    document.getElementById('stat-processed').textContent = tweets.length;
}

// Map Functions Update
function initMap() {
    // Custom SVG haritayı oluştur (turkey-map.js'den)
    if (typeof createTurkeyMap === 'function') {
        createTurkeyMap('map');
    }

    // Zoom kontrolleri
    let currentScale = 1;
    const mapContainer = document.getElementById('map');

    document.getElementById('zoom-in')?.addEventListener('click', () => {
        currentScale = Math.min(2, currentScale + 0.2);
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(${currentScale})`;
    });

    document.getElementById('zoom-out')?.addEventListener('click', () => {
        currentScale = Math.max(0.5, currentScale - 0.2);
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(${currentScale})`;
    });

    // Harita etkileşimi (Gecikmeli yükleme için setTimeout)
    setTimeout(() => {
        const paths = mapContainer.querySelectorAll('path');
        paths.forEach(path => {
            // Tıklama ile şehir detaylarını aç
            path.addEventListener('click', (e) => {
                const cityId = path.id;
                const cityName = path.getAttribute('data-name') || cityId;
                openCityDetails(cityId, cityName);
            });
        });
    }, 1000);

    // Fullscreen Toggle
    document.getElementById('fullscreen-btn')?.addEventListener('click', toggleMapFullscreen);

    // Reset View
    document.getElementById('reset-view')?.addEventListener('click', () => {
        currentScale = 1;
        const svg = mapContainer.querySelector('svg');
        if (svg) svg.style.transform = `scale(1)`;
        if (typeof toggleMapFullscreen === 'function' && isMapFullscreen) {
            toggleMapFullscreen(); // Tam ekransa çık
        }

        // Highlight temizle
        document.querySelectorAll('.province-path').forEach(p => {
            p.classList.remove('highlight-city');
            p.style.stroke = 'rgba(255,255,255,0.3)';
            p.style.strokeWidth = '0.5';
        });
    });
}

let isMapFullscreen = false;

function toggleMapFullscreen() {
    const mapPanel = document.querySelector('.map-panel');
    const mapContainer = document.getElementById('map');
    const btn = document.getElementById('fullscreen-btn');
    const icon = btn.querySelector('i');

    if (!isMapFullscreen) {
        // Enter Fullscreen
        mapPanel.classList.add('fullscreen');
        if (mapPanel.requestFullscreen) {
            mapPanel.requestFullscreen();
        }
        icon.classList.remove('fa-expand-arrows-alt');
        icon.classList.add('fa-compress-arrows-alt');
        isMapFullscreen = true;
    } else {
        // Exit Fullscreen
        mapPanel.classList.remove('fullscreen');
        if (document.exitFullscreen) {
            document.exitFullscreen();
        }
        icon.classList.remove('fa-compress-arrows-alt');
        icon.classList.add('fa-expand-arrows-alt');
        isMapFullscreen = false;
    }
}

// Şehir Detay Popup
function openCityDetails(cityId, cityName) {
    // Modal elementleri
    const modal = document.getElementById('city-details-modal');
    const title = document.getElementById('city-popup-title');
    const urgentCount = document.getElementById('city-urgent-count');
    const resourceCount = document.getElementById('city-resource-count');
    const needsList = document.getElementById('city-needs-list');
    const filterBtn = document.getElementById('city-filter-actions-btn');
    const closeBtn = document.getElementById('city-details-close');

    if (!modal) return;

    // Şehir istatistiklerini hesapla
    const cityTweets = tweets.filter(t => {
        const c = getCityFromEntities(t.entities || {});
        return c && (c === cityId || c.includes(cityId));
    });

    const urgentTweets = cityTweets.filter(t => t.status === 'acil').length;

    // Şehirdeki kaynakları hesapla
    const cityResources = resources.filter(r => {
        const rc = r.location.toLowerCase()
            .replace(/ı/g, 'i').replace(/ş/g, 's').replace(/ğ/g, 'g')
            .replace(/ü/g, 'u').replace(/ö/g, 'o').replace(/ç/g, 'c');
        return rc.includes(cityId);
    });

    const totalResourceQty = cityResources.reduce((sum, r) => sum + r.quantity, 0);

    // İhtiyaç dağılımını hesapla
    const needs = {};
    cityTweets.forEach(t => {
        ['GIDA', 'BARINMA', 'TIBBİ', 'EKİPMAN'].forEach(cat => {
            if (t.entities && t.entities[cat]) {
                needs[cat] = (needs[cat] || 0) + 1;
            }
        });
    });

    // UI Güncelleme
    title.textContent = cityName.toUpperCase() + ' DURUM RAPORU';
    urgentCount.textContent = urgentTweets;
    resourceCount.textContent = totalResourceQty;

    if (Object.keys(needs).length === 0) {
        needsList.innerHTML = '<div style="color:var(--text-muted); text-align:center;">Kayıtlı ihtiyaç dağılımı yok</div>';
    } else {
        needsList.innerHTML = Object.entries(needs)
            .sort((a, b) => b[1] - a[1]) // En çoktan aza
            .map(([key, count]) => `
                <div class="city-need-item">
                    <span class="city-need-name">
                        <i class="fas fa-exclamation-circle"></i> ${key}
                    </span>
                    <span class="city-need-count">${count} talep</span>
                </div>
            `).join('');
    }

    // Buton aksiyonu
    filterBtn.onclick = () => {
        // Toggle kapalıysa aç (filtreyi kilitle)
        if (!filterLockToggle.checked) {
            filterLockToggle.checked = true;
            filterLock = true;
        }

        // Filtreyi ayarla
        cityFilter.value = cityId; // value eşleşmeli
        applyFiltersAndRender();

        modal.classList.remove('active');
        showToast(`${cityName} filtresi uygulandı`, 'success');

        // Mobile scroll to tweets
        document.getElementById('tweets-container').scrollIntoView({ behavior: 'smooth' });
    };

    closeBtn.onclick = () => modal.classList.remove('active');

    // Modal'ı aç
    modal.classList.add('active');
}

// Haritada şehri odakla
function focusCityOnMap(cityId) {
    if (!cityId) return;

    // Normalize cityId
    const normalizedCityId = cityId.toLowerCase()
        .replace(/ı/g, 'i').replace(/ü/g, 'u').replace(/ö/g, 'o')
        .replace(/ş/g, 's').replace(/ğ/g, 'g').replace(/ç/g, 'c')
        .replace(/\s+/g, '');

    // SVG path'ini bul
    const provinces = document.querySelectorAll('.province');
    let targetPath = null;
    let targetName = '';

    // Önce hepsini temizle
    document.querySelectorAll('.province-path').forEach(p => {
        p.classList.remove('highlight-city');
        p.style.stroke = 'rgba(255,255,255,0.3)'; // Reset
        p.style.strokeWidth = '0.5';
    });

    // Hedefi bul
    provinces.forEach(p => {
        if (p.getAttribute('data-city') === normalizedCityId) {
            targetPath = p.querySelector('.province-path');
            targetName = p.getAttribute('data-name');
        }
    });

    if (targetPath) {
        // Class ekle (CSS ile animasyon ve stil)
        targetPath.classList.add('highlight-city');

        // CSS override için style'ı temizle (stroke rengini CSS'ten alsın)
        targetPath.style.stroke = '';
        targetPath.style.strokeWidth = '';

        // Eğer focusCityOnMap bir butondan geliyorsa toaster göster
        showToast(`${targetName} haritada işaretlendi`, 'info');
    } else {
        console.log('City not found on map:', normalizedCityId);
    }
}

// ==========================================
// ANALYSIS UI
// ==========================================

async function handleAnalyze() {
    const text = tweetInput.value.trim();
    if (!text) {
        showToast('Lütfen tweet metni girin', 'warning');
        return;
    }

    const result = await analyzeTweet(text);

    // Show analysis result
    showAnalysisResult(result);

    // If help request, add to tweets
    if (result.is_help_request) {
        const newTweet = {
            id: Date.now(),
            text: result.text || text,
            entities: result.entities,
            confidence: result.confidence,
            status: 'acil',
            time: 'Şimdi'
        };

        tweets.unshift(newTweet);
        renderTweets();

        // Update stats
        updateStatsFromTweet(result);

        showToast('Yardım tweeti tespit edildi ve eklendi!', 'success');
    } else {
        showToast('Bu bir yardım tweeti olarak algılanmadı', 'info');
    }
}

function showAnalysisResult(result) {
    const isHelp = result.is_help_request;
    const confidence = (result.confidence * 100).toFixed(1);

    let entitiesHtml = '';
    if (result.entities) {
        Object.entries(result.entities).forEach(([key, values]) => {
            if (values && values.length > 0) {
                entitiesHtml += `<div class="result-entity"><strong>${key}:</strong> ${values.join(', ')}</div>`;
            }
        });
    }

    analysisResult.innerHTML = `
        <div class="result-header ${isHelp ? 'help' : 'normal'}">
            <i class="fas ${isHelp ? 'fa-exclamation-triangle' : 'fa-check-circle'}"></i>
            <span>${isHelp ? 'YARDIM TWEETİ' : 'NORMAL TWEET'}</span>
            <span class="result-confidence">${confidence}% güven</span>
        </div>
        ${entitiesHtml ? `<div class="result-entities">${entitiesHtml}</div>` : '<div class="result-no-entity">Varlık tespit edilemedi</div>'}
    `;
    analysisResult.style.display = 'block';
}

function updateStatsFromTweet(result) {
    // Update header stats
    const urgentEl = document.getElementById('stat-urgent');
    urgentEl.textContent = parseInt(urgentEl.textContent || 0) + 1;

    // Update city stats if location found
    if (result.entities && result.entities['İL']) {
        result.entities['İL'].forEach(il => {
            const cityKey = il.toLowerCase()
                .replace(/ı/g, 'i').replace(/ş/g, 's').replace(/ğ/g, 'g')
                .replace(/ü/g, 'u').replace(/ö/g, 'o').replace(/ç/g, 'c');

            // Şehir yoksa oluştur
            if (!cityStats[cityKey]) {
                cityStats[cityKey] = { name: il, urgent: 0, resolved: 0, enkaz: 0, saglik: 0, gida: 0, barinma: 0 };
            }
            cityStats[cityKey].urgent++;
            updateMapColors();
        });
    }
}

// ==========================================
// SIDEBAR STATS
// ==========================================

function updateSidebarStats() {
    let totalEnkaz = 0, totalSaglik = 0, totalGida = 0, totalBarinma = 0;
    let totalUrgent = 0, totalResolved = 0;

    Object.values(cityStats).forEach(stats => {
        totalEnkaz += stats.enkaz || 0;
        totalSaglik += stats.saglik || 0;
        totalGida += stats.gida || 0;
        totalBarinma += stats.barinma || 0;
        totalUrgent += stats.urgent || 0;
        totalResolved += stats.resolved || 0;
    });

    // Sidebar kategorileri kaldırıldığı için bu satırlar iptal edildi
    // document.getElementById('count-enkaz').textContent = `(${totalEnkaz})`;
    // document.getElementById('count-saglik').textContent = `(${totalSaglik})`;
    // document.getElementById('count-gida').textContent = `(${totalGida})`;
    // document.getElementById('count-barinma').textContent = `(${totalBarinma})`;

    const statUrgent = document.getElementById('stat-urgent');
    const statResolved = document.getElementById('stat-resolved');
    const statLocation = document.getElementById('stat-location');

    if (statUrgent) statUrgent.textContent = totalUrgent.toLocaleString();
    if (statResolved) statResolved.textContent = totalResolved.toLocaleString();
    if (statLocation) statLocation.textContent = (totalUrgent + totalResolved).toLocaleString();
}

function getDefaultStats() {
    return {}; // Boş başla
}

// ==========================================
// FILTERS
// ==========================================

function filterTweets() {
    const selectedCity = cityFilter.value;

    if (!selectedCity) {
        renderTweets();
        return;
    }

    const filtered = tweets.filter(tweet => {
        if (tweet.entities && tweet.entities['İL']) {
            return tweet.entities['İL'].some(il => {
                const cityKey = il.toLowerCase()
                    .replace(/ı/g, 'i').replace(/ş/g, 's').replace(/ğ/g, 'g')
                    .replace(/ü/g, 'u').replace(/ö/g, 'o').replace(/ç/g, 'c');
                return cityKey === selectedCity;
            });
        }
        return false;
    });

    if (filtered.length === 0) {
        tweetsContainer.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-filter"></i>
                <p>Bu il için tweet bulunamadı</p>
            </div>
        `;
    } else {
        tweetsContainer.innerHTML = '';
        filtered.forEach(tweet => {
            tweetsContainer.appendChild(createTweetCard(tweet));
        });
    }
}

// ==========================================
// UI HELPERS
// ==========================================

function showLoading(show) {
    loadingOverlay.style.display = show ? 'flex' : 'none';
}

function showToast(message, type = 'success') {
    const icons = {
        success: 'fa-check-circle',
        warning: 'fa-exclamation-triangle',
        info: 'fa-info-circle',
        error: 'fa-times-circle'
    };

    toast.querySelector('i').className = `fas ${icons[type] || icons.success}`;
    toast.querySelector('span').textContent = message;
    toast.className = `toast ${type} show`;

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ==========================================
// CHARTS & ANALYTICS
// ==========================================

async function initCharts() {
    await updateNeedsChart();
    await updateTimelineChart();
}

async function updateNeedsChart() {
    try {
        const response = await fetch(`${API_BASE}/analytics/needs`);
        const data = await response.json();
        const needs = data.needs;

        const ctx = document.getElementById('needsChart');
        if (!ctx) return;

        // Destroy existing chart
        if (needsChart) {
            needsChart.destroy();
        }

        needsChart = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Enkaz', 'Sağlık', 'Gıda', 'Barınma', 'Diğer'],
                datasets: [{
                    data: [needs.enkaz, needs.saglik, needs.gida, needs.barinma, needs.diger],
                    backgroundColor: [
                        '#ef4444',
                        '#8b5cf6',
                        '#f59e0b',
                        '#fbbf24',
                        '#6b7280'
                    ],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'right',
                        labels: {
                            color: '#9ca3af',
                            font: { size: 10 },
                            boxWidth: 12,
                            padding: 8
                        }
                    }
                },
                cutout: '60%'
            }
        });
    } catch (e) {
        console.log('Could not load needs chart');
    }
}

async function updateTimelineChart() {
    try {
        const response = await fetch(`${API_BASE}/analytics/timeline`);
        const data = await response.json();
        const timeline = data.timeline;

        const ctx = document.getElementById('timelineChart');
        if (!ctx) return;

        // Destroy existing chart
        if (timelineChart) {
            timelineChart.destroy();
        }

        timelineChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: timeline.map(t => t.hour),
                datasets: [
                    {
                        label: 'Acil',
                        data: timeline.map(t => t.urgent),
                        borderColor: '#ef4444',
                        backgroundColor: 'rgba(239, 68, 68, 0.1)',
                        fill: true,
                        tension: 0.4
                    },
                    {
                        label: 'Normal',
                        data: timeline.map(t => t.normal),
                        borderColor: '#06b6d4',
                        backgroundColor: 'rgba(6, 182, 212, 0.1)',
                        fill: true,
                        tension: 0.4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            color: '#9ca3af',
                            font: { size: 10 },
                            boxWidth: 12
                        }
                    }
                },
                scales: {
                    x: {
                        ticks: { color: '#6b7280', font: { size: 9 } },
                        grid: { color: 'rgba(107, 114, 128, 0.1)' }
                    },
                    y: {
                        ticks: { color: '#6b7280', font: { size: 9 } },
                        grid: { color: 'rgba(107, 114, 128, 0.1)' },
                        beginAtZero: true
                    }
                }
            }
        });
    } catch (e) {
        console.log('Could not load timeline chart');
    }
}

async function refreshAnalytics() {
    await updateNeedsChart();
    await updateTimelineChart();
    showToast('Analitikler güncellendi', 'info');
}

// ==========================================
// EXPORT FUNCTIONS
// ==========================================

function exportToJSON() {
    window.open(`${API_BASE}/export/json`, '_blank');
    showToast('JSON raporu indirildi', 'success');
}

function exportToCSV() {
    window.open(`${API_BASE}/export/csv`, '_blank');
    showToast('CSV raporu indirildi', 'success');
}

function exportToPDF() {
    // PDF için basit bir HTML rapor oluştur ve yazdır
    const reportWindow = window.open('', '_blank');

    const urgentCount = document.getElementById('stat-urgent').textContent;
    const resolvedCount = document.getElementById('stat-resolved').textContent;
    const locationCount = document.getElementById('stat-location').textContent;

    let tweetsHTML = '';
    tweets.slice(0, 20).forEach(tweet => {
        tweetsHTML += `
            <tr>
                <td>${tweet.id}</td>
                <td>${tweet.text.substring(0, 100)}...</td>
                <td>${tweet.status === 'acil' ? '🔴 Acil' : (tweet.status === 'cozuldu' ? '🟢 Çözüldü' : '⚪ Normal')}</td>
                <td>${tweet.source || '-'}</td>
                <td>${tweet.time || '-'}</td>
            </tr>
        `;
    });

    reportWindow.document.write(`
        <!DOCTYPE html>
        <html>
        <head>
            <title>Afet Koordinasyon Raporu</title>
            <style>
                body { font-family: Arial, sans-serif; padding: 40px; }
                h1 { color: #1a1f2e; border-bottom: 2px solid #ef4444; padding-bottom: 10px; }
                .stats { display: flex; gap: 30px; margin: 20px 0; }
                .stat-box { padding: 20px; background: #f3f4f6; border-radius: 8px; text-align: center; }
                .stat-value { font-size: 2rem; font-weight: bold; color: #ef4444; }
                .stat-label { color: #6b7280; margin-top: 5px; }
                table { width: 100%; border-collapse: collapse; margin-top: 20px; }
                th, td { border: 1px solid #ddd; padding: 10px; text-align: left; }
                th { background: #1a1f2e; color: white; }
                tr:nth-child(even) { background: #f9fafb; }
                .footer { margin-top: 30px; text-align: center; color: #9ca3af; font-size: 0.9rem; }
            </style>
        </head>
        <body>
            <h1>🆘 Afet Koordinasyon Raporu</h1>
            <p><strong>Oluşturulma Tarihi:</strong> ${new Date().toLocaleString('tr-TR')}</p>
            
            <div class="stats">
                <div class="stat-box">
                    <div class="stat-value">${urgentCount}</div>
                    <div class="stat-label">Acil Çağrı</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">${resolvedCount}</div>
                    <div class="stat-label">Çözülen</div>
                </div>
                <div class="stat-box">
                    <div class="stat-value">${locationCount}</div>
                    <div class="stat-label">Konum Tespiti</div>
                </div>
            </div>
            
            <h2>📋 Son Mesajlar</h2>
            <table>
                <tr>
                    <th>ID</th>
                    <th>Mesaj</th>
                    <th>Durum</th>
                    <th>Kaynak</th>
                    <th>Zaman</th>
                </tr>
                ${tweetsHTML}
            </table>
            
            <div class="footer">
                AfetKoordinasyon.ai - Bu rapor otomatik olarak oluşturulmuştur.
            </div>
        </body>
        </html>
    `);

    reportWindow.document.close();
    reportWindow.print();
    showToast('PDF raporu hazırlandı', 'success');
}

// ==========================================
// INITIALIZATION
// ==========================================

document.addEventListener('DOMContentLoaded', async () => {
    // Initialize map
    initMap();

    // Check API health
    const apiOk = await checkAPIHealth();

    // Load initial data
    cityStats = getDefaultStats();
    updateMapColors();
    updateSidebarStats();

    if (apiOk) {
        fetchCityStats();
        fetchTweets();
        checkBotStatus();  // Bot durumunu kontrol et
        initCharts();      // Grafikleri başlat
    }

    // Event listeners
    analyzeBtn.addEventListener('click', handleAnalyze);

    // Bot toggle button
    document.getElementById('bot-toggle').addEventListener('click', toggleBot);

    // Analytics refresh button
    document.getElementById('refresh-analytics')?.addEventListener('click', refreshAnalytics);

    // Export buttons
    document.getElementById('export-pdf')?.addEventListener('click', exportToPDF);
    document.getElementById('export-excel')?.addEventListener('click', exportToCSV);
    document.getElementById('export-json')?.addEventListener('click', exportToJSON);

    clearBtn.addEventListener('click', () => {
        tweetInput.value = '';
        analysisResult.style.display = 'none';
    });

    tweetInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleAnalyze();
        }
    });

    popupClose.addEventListener('click', hideCityPopup);
    cityFilter.addEventListener('change', filterTweets);

    // Search functionality
    document.getElementById('search-input').addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        if (query.length < 2) {
            renderTweets();
            return;
        }

        const filtered = tweets.filter(t => t.text.toLowerCase().includes(query));
        tweetsContainer.innerHTML = '';
        filtered.forEach(tweet => {
            tweetsContainer.appendChild(createTweetCard(tweet));
        });
    });

    // Periodic API check
    setInterval(checkAPIHealth, 30000);

    // Periodic tweet polling - her 5 saniyede bir Telegram mesajlarını çek
    setInterval(async () => {
        const apiOk = await checkAPIHealth();
        if (apiOk) {
            fetchTweets();
            fetchCityStats();
        }
    }, 5000);

    // Grafik güncelleme - her 30 saniyede bir
    setInterval(async () => {
        const apiOk = await checkAPIHealth();
        if (apiOk) {
            updateNeedsChart();
            updateTimelineChart();
        }
    }, 30000);

    // Kaynak modal event listeners
    initResourceModal();
    initMatchModal();

    console.log('🚀 Afet Koordinasyon arayüzü hazır!');
    console.log('📡 Telegram mesajları 5 saniyede bir güncelleniyor...');
    console.log('📊 Grafikler 30 saniyede bir güncelleniyor...');
    console.log('📦 Kaynak-İhtiyaç eşleştirme sistemi aktif!');
});

// ==========================================
// KAYNAK (RESOURCE) MANAGEMENT
// ==========================================

let resources = [];

function initResourceModal() {
    const addBtn = document.getElementById('add-resource-btn');
    const modal = document.getElementById('resource-modal');
    const closeBtn = document.getElementById('resource-modal-close');
    const cancelBtn = document.getElementById('resource-cancel');
    const submitBtn = document.getElementById('resource-submit');

    if (!addBtn || !modal) return;

    addBtn.addEventListener('click', () => {
        modal.classList.add('active');
    });

    closeBtn.addEventListener('click', () => {
        modal.classList.remove('active');
        resetResourceForm();
    });

    cancelBtn.addEventListener('click', () => {
        modal.classList.remove('active');
        resetResourceForm();
    });

    submitBtn.addEventListener('click', submitResource);

    // Close on overlay click
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('active');
            resetResourceForm();
        }
    });
}

function resetResourceForm() {
    document.getElementById('resource-type').value = '';
    document.getElementById('resource-quantity').value = '';
    document.getElementById('resource-location').value = '';
    document.getElementById('provider-name').value = '';
    document.getElementById('provider-phone').value = '';
    document.getElementById('resource-notes').value = '';
}

async function submitResource() {
    const type = document.getElementById('resource-type').value;
    const quantity = document.getElementById('resource-quantity').value;
    const location = document.getElementById('resource-location').value;
    const providerName = document.getElementById('provider-name').value;
    const providerPhone = document.getElementById('provider-phone').value;
    const notes = document.getElementById('resource-notes').value;

    // Validation
    if (!type || !quantity || !location || !providerName || !providerPhone) {
        showToast('Lütfen zorunlu alanları doldurun', 'warning');
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/resources`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                type, quantity: parseInt(quantity), location,
                provider_name: providerName,
                provider_phone: providerPhone,
                notes
            })
        });

        const data = await response.json();

        if (response.ok) {
            showToast(`${quantity} adet ${type} eklendi!`, 'success');
            document.getElementById('resource-modal').classList.remove('active');
            resetResourceForm();
            fetchResources();
        } else {
            showToast(data.error || 'Kaynak eklenemedi', 'error');
        }
    } catch (e) {
        showToast('Sunucu hatası', 'error');
    }
}

async function fetchResources() {
    try {
        const response = await fetch(`${API_BASE}/resources`);
        const data = await response.json();
        resources = data.resources || [];
        // Sidebar'da kaynak listesini güncelle (opsiyonel)
    } catch (e) {
        console.log('Kaynaklar yüklenemedi');
    }
}

// ==========================================
// ESLESTIRME (MATCHING) MANAGEMENT
// ==========================================

let selectedResources = []; // Array for multi-select
let selectedTweetForMatch = null;

function initMatchModal() {
    const modal = document.getElementById('match-modal');
    const closeBtn = document.getElementById('match-modal-close');
    const cancelBtn = document.getElementById('match-cancel');
    const submitBtn = document.getElementById('match-submit');

    if (!modal) return;

    closeBtn?.addEventListener('click', closeMatchModal);
    cancelBtn?.addEventListener('click', closeMatchModal);

    submitBtn?.addEventListener('click', submitMatch);

    // Close on overlay click
    modal?.addEventListener('click', (e) => {
        if (e.target === modal) {
            closeMatchModal();
        }
    });
}

function closeMatchModal() {
    document.getElementById('match-modal').classList.remove('active');
    selectedResources = [];
    selectedTweetForMatch = null;
    document.getElementById('match-form-container').style.display = 'none';
    document.getElementById('match-submit').disabled = true;
}

async function openMatchModal(tweet) {
    selectedTweetForMatch = tweet;
    selectedResources = [];

    // Tweet bilgisini göster
    const tweetInfo = document.getElementById('match-tweet-info');
    let entitiesHtml = '';
    if (tweet.entities) {
        for (const [type, values] of Object.entries(tweet.entities)) {
            if (values && values.length > 0) {
                values.forEach(v => {
                    entitiesHtml += `<span class="entity-tag">${type}: ${v}</span>`;
                });
            }
        }
    }

    tweetInfo.innerHTML = `
        <div class="tweet-text">${tweet.text}</div>
        <div class="tweet-entities">${entitiesHtml || '<span class="entity-tag">Entity yok</span>'}</div>
    `;

    // Uygun kaynakları yükle
    const resourcesList = document.getElementById('match-resources-list');
    resourcesList.innerHTML = '<p style="color: var(--text-muted);">Yükleniyor...</p>';

    try {
        const response = await fetch(`${API_BASE}/tweets/${tweet.id}/matching-resources`);
        const data = await response.json();
        const matchingResources = data.resources || [];

        if (matchingResources.length === 0) {
            resourcesList.innerHTML = '<p class="no-resources">Uygun kaynak bulunamadı</p>';
        } else {
            // Render multi-select options
            resourcesList.innerHTML = matchingResources.map(r => `
                <div class="resource-option multi-select ${r.same_location ? 'same-location' : ''}" 
                     data-resource-id="${r.id}">
                    <div class="checkbox-indicator"></div>
                    <div class="resource-option-info">
                        <span class="resource-option-type">${r.type}</span>
                        <span class="resource-option-meta">${r.location} - ${r.provider_name}</span>
                    </div>
                    <span class="resource-option-quantity">${r.quantity} adet</span>
                </div>
            `).join('');

            // Container for selected resources input
            const formContainer = document.getElementById('match-form-container');
            formContainer.innerHTML = `
                <h4 class="selected-resources-title">Seçilen Kaynaklar ve Miktarlar</h4>
                <div id="selected-resources-list" class="selected-resources-list"></div>
                <div class="form-group" style="margin-top: 10px;">
                    <small>Toplam <span id="total-match-quantity">0</span> adet yardım eşleştirilecek.</small>
                </div>
            `;

            // Kaynak seçim event'leri
            resourcesList.querySelectorAll('.resource-option').forEach(el => {
                el.addEventListener('click', () => toggleResourceSelection(el, matchingResources));
            });
        }
    } catch (e) {
        resourcesList.innerHTML = '<p class="no-resources">Kaynaklar yüklenemedi</p>';
    }

    document.getElementById('match-modal').classList.add('active');
}

function toggleResourceSelection(element, allResources) {
    const resourceId = parseInt(element.dataset.resourceId);
    const resource = allResources.find(r => r.id === resourceId);

    if (!resource) return;

    // Toggle logic
    const index = selectedResources.findIndex(r => r.id === resourceId);
    if (index === -1) {
        // Add
        selectedResources.push({ ...resource, matchQuantity: 1 });
        element.classList.add('selected');
    } else {
        // Remove
        selectedResources.splice(index, 1);
        element.classList.remove('selected');
    }

    updateSelectedResourcesUI();
}

function updateSelectedResourcesUI() {
    const listContainer = document.getElementById('selected-resources-list');
    const formContainer = document.getElementById('match-form-container');
    const submitBtn = document.getElementById('match-submit');
    const totalQtyEl = document.getElementById('total-match-quantity');

    if (selectedResources.length > 0) {
        formContainer.style.display = 'block';
        submitBtn.disabled = false;
    } else {
        formContainer.style.display = 'none';
        submitBtn.disabled = true;
    }

    // Render selected list with quantity inputs
    listContainer.innerHTML = selectedResources.map(r => `
        <div class="selected-resource-item">
            <div class="selected-resource-info">
                <strong>${r.type}</strong>
                <small>(${r.location})</small>
            </div>
            <div style="display: flex; align-items: center; gap: 8px;">
                <input type="number" class="selected-resource-quantity-input" 
                       min="1" max="${r.quantity}" value="${r.matchQuantity}"
                       data-id="${r.id}" onchange="updateMatchQuantity(${r.id}, this)">
                <span style="font-size: 0.75rem; color: var(--text-muted);">/ ${r.quantity}</span>
                <button class="selected-resource-remove" onclick="removeSelectedResource(${r.id})">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        </div>
    `).join('');

    // Update total
    const total = selectedResources.reduce((sum, r) => sum + r.matchQuantity, 0);
    if (totalQtyEl) totalQtyEl.textContent = total;
}

// Global scope functions for HTML events
window.updateMatchQuantity = function (id, input) {
    const resource = selectedResources.find(r => r.id === id);
    if (resource) {
        let val = parseInt(input.value);
        if (val < 1) val = 1;
        if (val > resource.quantity) {
            val = resource.quantity;
            showToast(`Maksimum stok: ${resource.quantity}`, 'warning');
        }
        input.value = val;
        resource.matchQuantity = val;

        // Update total
        const total = selectedResources.reduce((sum, r) => sum + r.matchQuantity, 0);
        document.getElementById('total-match-quantity').textContent = total;
    }
};

window.removeSelectedResource = function (id) {
    const index = selectedResources.findIndex(r => r.id === id);
    if (index !== -1) {
        selectedResources.splice(index, 1);

        // UI update (remove selected class)
        const option = document.querySelector(`.resource-option[data-resource-id="${id}"]`);
        if (option) option.classList.remove('selected');

        updateSelectedResourcesUI();
    }
};

async function submitMatch() {
    if (selectedResources.length === 0 || !selectedTweetForMatch) return;

    let successCount = 0;
    let failCount = 0;

    // Her kaynak için ayrı istek gönder
    showToast('Eşleştirmeler yapılıyor...', 'info');
    document.getElementById('match-submit').disabled = true;

    for (const resource of selectedResources) {
        try {
            const response = await fetch(`${API_BASE}/matches`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    resource_id: resource.id,
                    tweet_id: selectedTweetForMatch.id,
                    quantity: resource.matchQuantity
                })
            });

            if (response.ok) {
                successCount++;
            } else {
                failCount++;
            }
        } catch (e) {
            failCount++;
        }
    }

    if (successCount > 0) {
        showToast(`${successCount} kaynak başarıyla eşleştirildi!`, 'success');
        if (failCount > 0) showToast(`${failCount} eşleştirme başarısız oldu.`, 'error');

        closeMatchModal();
        fetchTweets();
        fetchResources();
    } else {
        showToast('Eşleştirme yapılamadı.', 'error');
        document.getElementById('match-submit').disabled = false;
    }
}

async function cancelMatchById(matchId) {
    if (!confirm('Bu eşleştirmeyi iptal etmek istediğinize emin misiniz? Stok geri yüklenecek.')) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/matches/${matchId}/cancel`, {
            method: 'POST'
        });

        const data = await response.json();

        if (response.ok) {
            showToast('Eşleştirme iptal edildi', 'info');
            fetchTweets();
            fetchResources();
        } else {
            showToast(data.error || 'İptal başarısız', 'error');
        }
    } catch (e) {
        showToast('Sunucu hatası', 'error');
    }
}

// ==========================================
// TELEFON VALIDASYONU
// ==========================================

function validatePhoneNumber(phone) {
    // Türkiye telefon formatları: 05XX XXX XX XX, +90 5XX XXX XX XX
    const cleanPhone = phone.replace(/\s/g, '').replace(/[()-]/g, '');
    const pattern = /^(\+90|0)?5\d{9}$/;
    return pattern.test(cleanPhone);
}

function setupPhoneValidation() {
    const phoneInput = document.getElementById('provider-phone');
    if (!phoneInput) return;

    // Validation message elementi
    let validationMsg = phoneInput.parentElement.querySelector('.validation-message');
    if (!validationMsg) {
        validationMsg = document.createElement('div');
        validationMsg.className = 'validation-message';
        phoneInput.parentElement.appendChild(validationMsg);
    }

    phoneInput.addEventListener('input', (e) => {
        const value = e.target.value;

        if (value.length === 0) {
            phoneInput.classList.remove('valid', 'invalid');
            validationMsg.textContent = '';
            return;
        }

        if (validatePhoneNumber(value)) {
            phoneInput.classList.remove('invalid');
            phoneInput.classList.add('valid');
            validationMsg.className = 'validation-message success';
            validationMsg.textContent = '✓ Geçerli telefon numarası';
        } else {
            phoneInput.classList.remove('valid');
            phoneInput.classList.add('invalid');
            validationMsg.className = 'validation-message error';
            validationMsg.textContent = 'Geçersiz format (05XX XXX XX XX)';
        }
    });
}

// ==========================================
// SES BİLDİRİMİ (Improved)
// ==========================================

let soundEnabled = true;
let soundVolume = 0.5;
let lastTweetCount = 0;

function initSoundToggle() {
    const soundToggle = document.getElementById('sound-toggle');
    const soundPopup = document.getElementById('sound-popup');
    const soundEnabledCheck = document.getElementById('sound-enabled-check');
    const volumeSlider = document.getElementById('volume-slider');
    const testSoundBtn = document.getElementById('test-sound-btn');

    if (!soundToggle) return;

    // LocalStorage'dan durum oku
    soundEnabled = localStorage.getItem('soundEnabled') !== 'false';
    soundVolume = parseFloat(localStorage.getItem('soundVolume') || '0.5');

    if (soundEnabledCheck) soundEnabledCheck.checked = soundEnabled;
    if (volumeSlider) volumeSlider.value = soundVolume * 100;

    updateSoundToggleUI();

    // Toggle butonuna tıklayınca popup aç/kapat
    soundToggle.addEventListener('click', (e) => {
        e.stopPropagation();
        soundPopup?.classList.toggle('active');
    });

    // Popup dışına tıklayınca kapat
    document.addEventListener('click', (e) => {
        if (!soundPopup?.contains(e.target) && e.target !== soundToggle) {
            soundPopup?.classList.remove('active');
        }
    });

    // Ses açık/kapalı
    soundEnabledCheck?.addEventListener('change', (e) => {
        soundEnabled = e.target.checked;
        localStorage.setItem('soundEnabled', soundEnabled);
        updateSoundToggleUI();
    });

    // Ses seviyesi
    volumeSlider?.addEventListener('input', (e) => {
        soundVolume = e.target.value / 100;
        localStorage.setItem('soundVolume', soundVolume);
        const audio = document.getElementById('notification-sound');
        if (audio) audio.volume = soundVolume;
    });

    // Test sesi
    testSoundBtn?.addEventListener('click', () => {
        playNotificationSound(true);
    });
}

function updateSoundToggleUI() {
    const soundToggle = document.getElementById('sound-toggle');
    if (!soundToggle) return;

    if (soundEnabled) {
        soundToggle.classList.add('active');
        soundToggle.querySelector('i').className = 'fas fa-volume-up';
    } else {
        soundToggle.classList.remove('active');
        soundToggle.querySelector('i').className = 'fas fa-volume-mute';
    }
}

function playNotificationSound(force = false) {
    if (!soundEnabled && !force) return;

    // Web Audio API ile ses oluştur
    try {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const oscillator = audioContext.createOscillator();
        const gainNode = audioContext.createGain();

        oscillator.connect(gainNode);
        gainNode.connect(audioContext.destination);

        // Ding sesi
        oscillator.frequency.setValueAtTime(880, audioContext.currentTime); // A5
        oscillator.frequency.setValueAtTime(1318.51, audioContext.currentTime + 0.1); // E6
        oscillator.frequency.setValueAtTime(1760, audioContext.currentTime + 0.2); // A6

        oscillator.type = 'sine';

        gainNode.gain.setValueAtTime(soundVolume * 0.5, audioContext.currentTime);
        gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.5);

        oscillator.start(audioContext.currentTime);
        oscillator.stop(audioContext.currentTime + 0.5);
    } catch (e) {
        console.log('Audio playback failed');
    }
}

function checkNewTweets(newCount) {
    if (newCount > lastTweetCount && lastTweetCount > 0) {
        playNotificationSound();
    }
    lastTweetCount = newCount;
}

// ==========================================
// KAYNAKLAR POPUP MODAL
// ==========================================

function initResourcesModal() {
    const viewBtn = document.getElementById('view-resources-btn');
    const modal = document.getElementById('resources-modal');
    const closeBtn = document.getElementById('resources-modal-close');
    const addFromModal = document.getElementById('add-resource-from-modal');

    if (!viewBtn || !modal) return;

    viewBtn.addEventListener('click', () => {
        renderResourcesModal();
        modal.classList.add('active');
    });

    closeBtn?.addEventListener('click', () => {
        modal.classList.remove('active');
    });

    modal.addEventListener('click', (e) => {
        if (e.target === modal) modal.classList.remove('active');
    });

    addFromModal?.addEventListener('click', () => {
        modal.classList.remove('active');
        document.getElementById('resource-modal')?.classList.add('active');
    });
}

function renderResourcesModal() {
    const grid = document.getElementById('resources-grid');
    const summary = document.getElementById('resources-summary');

    if (!grid) return;

    if (resources.length === 0) {
        grid.innerHTML = '<p class="no-resources">Henüz kaynak eklenmedi</p>';
        if (summary) summary.innerHTML = '';
        return;
    }

    // Özet hesapla
    const totalStock = resources.reduce((sum, r) => sum + (r.quantity || 0), 0);
    const typeCount = [...new Set(resources.map(r => r.type))].length;
    const locationCount = [...new Set(resources.map(r => r.location))].length;

    if (summary) {
        summary.innerHTML = `
            <div class="resources-summary-item">
                <div class="resources-summary-value">${resources.length}</div>
                <div class="resources-summary-label">Kaynak</div>
            </div>
            <div class="resources-summary-item">
                <div class="resources-summary-value">${totalStock}</div>
                <div class="resources-summary-label">Toplam Adet</div>
            </div>
            <div class="resources-summary-item">
                <div class="resources-summary-value">${typeCount}</div>
                <div class="resources-summary-label">Farklı Tip</div>
            </div>
            <div class="resources-summary-item">
                <div class="resources-summary-value">${locationCount}</div>
                <div class="resources-summary-label">Farklı Konum</div>
            </div>
        `;
    }

    grid.innerHTML = resources.map(r => `
        <div class="resource-card-large" data-resource-id="${r.id}">
            <div class="resource-header">
                <span class="resource-type">${r.type}</span>
                <span class="resource-quantity">${r.quantity} adet</span>
            </div>
            <div class="resource-details">
                <span><i class="fas fa-map-marker-alt"></i> ${r.location}</span>
                <span><i class="fas fa-user"></i> ${r.provider_name}</span>
                <span><i class="fas fa-phone"></i> ${r.provider_phone}</span>
            </div>
            ${r.notes ? `<div class="resource-notes">${r.notes}</div>` : ''}
            <div class="resource-actions">
                <button class="resource-delete-btn" onclick="deleteResource(${r.id})">
                    <i class="fas fa-trash"></i> Sil
                </button>
            </div>
        </div>
    `).join('');
}

async function deleteResource(resourceId) {
    if (!confirm('Bu kaynağı silmek istediğinize emin misiniz?')) return;

    try {
        const response = await fetch(`${API_BASE}/resources/${resourceId}`, {
            method: 'DELETE'
        });

        if (response.ok) {
            showToast('Kaynak silindi', 'info');
            fetchResources();
            renderResourcesModal();
        }
    } catch (e) {
        showToast('Silme başarısız', 'error');
    }
}

function updateResourceCount() {
    const countEl = document.getElementById('resource-total-count');
    if (!countEl) return;

    const totalStock = resources.reduce((sum, r) => sum + (r.quantity || 0), 0);
    countEl.textContent = totalStock;
}

// fetchResources fonksiyonunu güncelle
const originalFetchResources = fetchResources;
fetchResources = async function () {
    await originalFetchResources();
    updateResourceCount();
};

// ==========================================
// YARI-OTOMATİK EŞLEŞTİRME ÖNERİLERİ
// ==========================================

// Tweet'teki ihtiyaçlara göre uygun kaynakları bul
function findMatchingResources(tweetEntities) {
    if (!tweetEntities || resources.length === 0) return [];

    const matches = [];

    // İhtiyaç anahtar kelimeleri
    const needKeywords = {
        'su': ['Su', 'su', 'İçme suyu'],
        'yemek': ['Yemek', 'yemek', 'Gıda', 'gıda', 'yiyecek'],
        'çadır': ['Çadır', 'çadır', 'Barınak'],
        'battaniye': ['Battaniye', 'battaniye', 'Isınma'],
        'ilaç': ['İlaç', 'ilaç', 'Tıbbi'],
        'fener': ['Fener', 'fener', 'El feneri'],
        'powerbank': ['Powerbank', 'powerbank', 'Şarj'],
        'giysi': ['Giysi', 'giysi', 'Kıyafet'],
        'hijyen': ['Hijyen', 'hijyen']
    };

    // Tweet'teki lokasyonu bul
    const tweetLocations = tweetEntities['İL'] || [];

    // Tweet'teki ihtiyaçları bul
    const tweetNeeds = [
        ...(tweetEntities['GIDA'] || []),
        ...(tweetEntities['BARINMA'] || []),
        ...(tweetEntities['TIBBİ'] || []),
        ...(tweetEntities['EKİPMAN'] || []),
        ...(tweetEntities['İHTİYAÇ'] || [])
    ];

    resources.forEach(resource => {
        if (resource.quantity <= 0) return;

        // 1. Tip eşleşmesi kontrol et
        let typeMatches = false;
        const resourceType = resource.type.toLowerCase();

        for (const [keyword, variations] of Object.entries(needKeywords)) {
            if (resourceType.includes(keyword)) {
                // Tweet'te bu ihtiyaç var mı?
                tweetNeeds.forEach(need => {
                    const needLower = need.toLowerCase();
                    if (variations.some(v => needLower.includes(v.toLowerCase()) || v.toLowerCase().includes(needLower))) {
                        typeMatches = true;
                    }
                });
            }
        }

        // 2. Lokasyon önceliği
        const sameLocation = tweetLocations.some(loc =>
            resource.location.toLowerCase().includes(loc.toLowerCase()) ||
            loc.toLowerCase().includes(resource.location.toLowerCase())
        );

        if (typeMatches) {
            matches.push({
                ...resource,
                sameLocation,
                priority: sameLocation ? 1 : 2
            });
        }
    });

    // Önceliğe göre sırala (aynı lokasyon önce)
    return matches.sort((a, b) => a.priority - b.priority);
}

// ==========================================
// INITIALIZATION UPDATES
// ==========================================

// Sayfa yüklendiğinde çalışacak ek fonksiyonlar
document.addEventListener('DOMContentLoaded', function () {
    // İl dropdown'larını doldur
    if (typeof populateCityDropdowns === 'function') {
        populateCityDropdowns();
    }

    // Telefon validasyonu
    setupPhoneValidation();

    // Ses toggle
    initSoundToggle();

    // Kaynak popup
    initResourcesModal();

    // Kaynakları yükle ve kaynak sayısını güncelle
    fetchResources();

    // Event Listeners for Filters
    if (cityFilter) {
        cityFilter.addEventListener('change', () => {
            applyFiltersAndRender();
            // Şehir değiştiğinde lock otomatik açılsın mı? Hayır, kullanıcı kontrolü.
        });
    }

    if (filterLockToggle) {
        filterLockToggle.addEventListener('change', (e) => {
            filterLock = e.target.checked;
            if (filterLock) {
                showToast('Filtre kilitlendi. Yeni tweetler filtreyi bozmayacak.', 'info');
            } else {
                showToast('Filtre kilidi açıldı.', 'info');
            }
        });
    }
});
