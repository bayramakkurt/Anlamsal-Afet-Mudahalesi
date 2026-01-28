// Türkiye'nin 81 İli - Alfabetik Sıralı
const TURKEY_CITIES = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan", "Artvin",
    "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur",
    "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan",
    "Erzurum", "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul",
    "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kırıkkale", "Kırklareli", "Kırşehir",
    "Kilis", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa", "Mardin", "Mersin", "Muğla", "Muş",
    "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas",
    "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak"
];

// Deprem bölgesi illeri (öncelikli)
const EARTHQUAKE_ZONE_CITIES = [
    "Hatay", "Kahramanmaraş", "Adıyaman", "Gaziantep", "Malatya", "Diyarbakır",
    "Şanlıurfa", "Adana", "Osmaniye", "Kilis", "Elazığ", "Mardin", "Batman", "Şırnak"
];

// İl key oluşturma (Türkçe karakterleri dönüştür)
function getCityKey(cityName) {
    return cityName.toLowerCase()
        .replace(/ı/g, 'i').replace(/ş/g, 's').replace(/ğ/g, 'g')
        .replace(/ü/g, 'u').replace(/ö/g, 'o').replace(/ç/g, 'c');
}

// Dropdown için HTML option'ları oluştur
function generateCityOptions(includeEmpty = true, prioritizeEarthquakeZone = true) {
    let html = includeEmpty ? '<option value="">Seçiniz...</option>' : '';

    if (prioritizeEarthquakeZone) {
        // Önce deprem bölgesi illeri
        html += '<optgroup label="Deprem Bölgesi">';
        EARTHQUAKE_ZONE_CITIES.forEach(city => {
            html += `<option value="${city}">${city}</option>`;
        });
        html += '</optgroup>';

        // Sonra diğer iller
        html += '<optgroup label="Diğer İller">';
        TURKEY_CITIES.filter(c => !EARTHQUAKE_ZONE_CITIES.includes(c)).forEach(city => {
            html += `<option value="${city}">${city}</option>`;
        });
        html += '</optgroup>';
    } else {
        TURKEY_CITIES.forEach(city => {
            html += `<option value="${city}">${city}</option>`;
        });
    }

    return html;
}

// Sayfa yüklendiğinde dropdown'ları güncelle
function populateCityDropdowns() {
    // Kaynak ekleme modal'ındaki dropdown
    const resourceLocationSelect = document.getElementById('resource-location');
    if (resourceLocationSelect) {
        resourceLocationSelect.innerHTML = generateCityOptions(true, true);
    }

    // Sidebar'daki bölge filtresi
    const cityFilterSelect = document.getElementById('city-filter');
    if (cityFilterSelect) {
        cityFilterSelect.innerHTML = '<option value="">Tüm İller</option>' +
            TURKEY_CITIES.map(city => `<option value="${getCityKey(city)}">${city}</option>`).join('');
    }
}

// Export
window.TURKEY_CITIES = TURKEY_CITIES;
window.EARTHQUAKE_ZONE_CITIES = EARTHQUAKE_ZONE_CITIES;
window.getCityKey = getCityKey;
window.generateCityOptions = generateCityOptions;
window.populateCityDropdowns = populateCityDropdowns;
