/**
 * TÜRKİYE HARİTASI - GeoJSON
 * Gerçek il sınırları, yüzdeye göre renklendirme
 */

// Türkiye GeoJSON - YEREL dosya
const TURKEY_GEOJSON_URL = 'tr-cities.json';

let mapSvg = null;
let provincesData = null;
let provinceStats = {};
let isFullscreen = false;

// İl merkez koordinatları (isim göstermek için)
const provinceCenters = {};

// Harita oluştur
async function createTurkeyMap(containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;

  container.innerHTML = '';

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("id", "turkey-svg");
  svg.setAttribute("width", "100%");
  svg.setAttribute("height", "100%");
  svg.setAttribute("viewBox", "0 0 800 400");
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  svg.style.background = "#111827";
  container.appendChild(svg);

  mapSvg = svg;

  try {
    const response = await fetch(TURKEY_GEOJSON_URL);
    const geoData = await response.json();
    provincesData = geoData;
    renderMap(geoData);
  } catch (error) {
    console.error('GeoJSON yüklenemedi:', error);
    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("x", "400");
    text.setAttribute("y", "200");
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("fill", "#fff");
    text.textContent = "Harita yüklenemedi";
    svg.appendChild(text);
  }
}

function renderMap(geoData) {
  if (!mapSvg) return;

  const projection = {
    project: function (lon, lat) {
      const x = (lon - 26) * (800 / 19);
      const y = (42 - lat) * (400 / 6);
      return [x, y];
    }
  };

  const features = geoData.features || geoData;

  features.forEach(feature => {
    const provinceName = feature.properties?.name || 'Unknown';
    const cityId = getCityId(provinceName);

    const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
    group.setAttribute("class", "province");
    group.setAttribute("data-city", cityId);
    group.setAttribute("data-name", provinceName);

    // Path çiz
    const pathString = geometryToPath(feature.geometry, projection);
    let centerX = 0, centerY = 0;

    if (pathString) {
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", pathString);
      path.setAttribute("fill", "#374151");
      path.setAttribute("stroke", "rgba(255,255,255,0.3)");
      path.setAttribute("stroke-width", "0.5");
      path.setAttribute("class", "province-path");
      path.style.cursor = "pointer";
      path.style.transition = "all 0.2s ease";

      // Merkez hesapla (bbox'tan)
      const bbox = getPathBBox(feature.geometry, projection);
      centerX = bbox.x + bbox.width / 2;
      centerY = bbox.y + bbox.height / 2;
      provinceCenters[cityId] = { x: centerX, y: centerY, name: provinceName };

      path.addEventListener('mouseenter', () => {
        path.style.opacity = '0.8';
        path.style.strokeWidth = '1';
      });

      path.addEventListener('mouseleave', () => {
        path.style.opacity = '1';
        path.style.strokeWidth = '0.5';
      });

      path.addEventListener('click', () => {
        if (typeof showCityPopup === 'function') {
          showCityPopup(cityId);
        }
        highlightProvince(cityId);
      });

      group.appendChild(path);

      // İl ismi ekle
      const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
      text.setAttribute("x", centerX);
      text.setAttribute("y", centerY);
      text.setAttribute("text-anchor", "middle");
      text.setAttribute("dominant-baseline", "middle");
      text.setAttribute("fill", "#ffffff");
      text.setAttribute("font-size", "6");
      text.setAttribute("font-weight", "400");
      text.setAttribute("pointer-events", "none");
      text.setAttribute("class", "province-label");
      text.style.textShadow = "0 0 2px #000";
      text.textContent = provinceName;
      group.appendChild(text);
    }

    mapSvg.appendChild(group);
  });
}

function getPathBBox(geometry, projection) {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;

  function processCoord(coord) {
    const [x, y] = projection.project(coord[0], coord[1]);
    minX = Math.min(minX, x);
    minY = Math.min(minY, y);
    maxX = Math.max(maxX, x);
    maxY = Math.max(maxY, y);
  }

  function processRing(ring) {
    ring.forEach(processCoord);
  }

  if (geometry.type === 'Polygon') {
    geometry.coordinates.forEach(processRing);
  } else if (geometry.type === 'MultiPolygon') {
    geometry.coordinates.forEach(polygon => polygon.forEach(processRing));
  }

  return { x: minX, y: minY, width: maxX - minX, height: maxY - minY };
}

function geometryToPath(geometry, projection) {
  if (!geometry) return '';

  let pathString = '';

  function processCoords(coords) {
    return coords.map(coord => {
      const [x, y] = projection.project(coord[0], coord[1]);
      return `${x},${y}`;
    });
  }

  if (geometry.type === 'Polygon') {
    geometry.coordinates.forEach(ring => {
      const points = processCoords(ring);
      pathString += 'M' + points.join(' L') + ' Z ';
    });
  } else if (geometry.type === 'MultiPolygon') {
    geometry.coordinates.forEach(polygon => {
      polygon.forEach(ring => {
        const points = processCoords(ring);
        pathString += 'M' + points.join(' L') + ' Z ';
      });
    });
  }

  return pathString;
}

function getCityId(name) {
  return name
    .replace(/ı/g, 'i').replace(/ğ/g, 'g').replace(/ü/g, 'u')
    .replace(/ş/g, 's').replace(/ö/g, 'o').replace(/ç/g, 'c')
    .replace(/İ/g, 'i').replace(/Ğ/g, 'g').replace(/Ü/g, 'u')
    .replace(/Ş/g, 's').replace(/Ö/g, 'o').replace(/Ç/g, 'c')
    .toLowerCase().replace(/\s+/g, '');
}

// YÜZDEYE GÖRE RENKLENDIRME (toplam tweet yüzdesi)
function updateProvinceColors(cityStats) {
  provinceStats = cityStats || {};

  // Toplam tweet sayısını hesapla
  const totalTweets = Object.values(provinceStats).reduce((sum, s) => sum + (s.urgent || 0), 0);

  if (totalTweets === 0) {
    document.querySelectorAll('.province-path').forEach(path => {
      path.style.fill = '#374151';
    });
    return;
  }

  document.querySelectorAll('.province').forEach(group => {
    const cityId = group.getAttribute('data-city');
    const path = group.querySelector('.province-path');
    if (!path) return;

    const stats = provinceStats[cityId];
    const count = stats?.urgent || 0;

    let color = '#374151';

    if (count > 0) {
      // Yüzde hesapla (toplam tweete göre)
      const percentage = count / totalTweets;

      // %40+ kırmızı, %25-40 turuncu, %10-25 sarı, <10% yeşil
      if (percentage >= 0.40) {
        color = '#dc2626'; // Kırmızı
      } else if (percentage >= 0.25) {
        color = '#f59e0b'; // Turuncu
      } else if (percentage >= 0.10) {
        color = '#fbbf24'; // Sarı
      } else {
        color = '#22c55e'; // Yeşil
      }
    }

    path.style.fill = color;
  });
}

function getProvinceColor(cityId) {
  const stats = provinceStats[cityId];
  if (!stats || !stats.urgent) return '#374151';

  const totalTweets = Object.values(provinceStats).reduce((sum, s) => sum + (s.urgent || 0), 0);
  if (totalTweets === 0) return '#374151';

  const percentage = stats.urgent / totalTweets;

  if (percentage >= 0.40) return '#dc2626';
  if (percentage >= 0.25) return '#f59e0b';
  if (percentage >= 0.10) return '#fbbf24';
  return '#22c55e';
}

function highlightProvince(cityId) {
  document.querySelectorAll('.province-path').forEach(path => {
    path.style.stroke = 'rgba(255,255,255,0.3)';
    path.style.strokeWidth = '0.5';
    path.style.filter = '';
  });

  const group = document.querySelector(`.province[data-city="${cityId}"]`);
  if (group) {
    const path = group.querySelector('.province-path');
    if (path) {
      path.style.stroke = '#06b6d4';
      path.style.strokeWidth = '2';
      path.style.filter = 'drop-shadow(0 0 5px #06b6d4)';
    }
  }
}

// Tam ekran toggle
function toggleMapFullscreen() {
  const mapPanel = document.querySelector('.map-panel');
  const mapContainer = document.getElementById('map');

  if (!isFullscreen) {
    mapPanel.style.position = 'fixed';
    mapPanel.style.top = '0';
    mapPanel.style.left = '0';
    mapPanel.style.width = '100vw';
    mapPanel.style.height = '100vh';
    mapPanel.style.zIndex = '9999';
    mapPanel.style.borderRadius = '0';
    mapContainer.style.height = 'calc(100vh - 120px)';
    isFullscreen = true;
  } else {
    mapPanel.style.position = '';
    mapPanel.style.top = '';
    mapPanel.style.left = '';
    mapPanel.style.width = '';
    mapPanel.style.height = '';
    mapPanel.style.zIndex = '';
    mapPanel.style.borderRadius = '';
    mapContainer.style.height = '';
    isFullscreen = false;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  setTimeout(() => {
    createTurkeyMap('map');
  }, 100);
});
