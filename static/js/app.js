const form = document.getElementById("weather-form");
const presetSelect = document.getElementById("preset-city");
const cityInput = document.getElementById("city-input");
const compareInput = document.getElementById("compare-city-input");
const addCompareBtn = document.getElementById("add-compare-btn");
const compareChips = document.getElementById("compare-chips");
const startInput = document.getElementById("start-date");
const endInput = document.getElementById("end-date");
const analyzeBtn = document.getElementById("analyze-btn");
const pdfBtn = document.getElementById("download-pdf-btn");
const csvBtn = document.getElementById("download-csv-btn");
const focusSearchBtn = document.getElementById("focus-search-btn");
const statusBanner = document.getElementById("status-banner");
const resultsSection = document.getElementById("results-section");
const recentCardsContainer = document.getElementById("recent-cards");
const heroStage = document.getElementById("hero-stage");

let compareCities = ["Kolkata, West Bengal, India"];
let lastQuery = null;

const RECENT_STORAGE_KEY = "weathercover_recent_cities_v2";
const DEFAULT_RECENT = [
  { city: "Kharagpur, West Bengal, India", temp: "27°", cond: "Period summary", icon: "rain" },
  { city: "Kolkata, West Bengal, India", temp: "29°", cond: "Period summary", icon: "cloud" },
  { city: "New Delhi, India", temp: "26°", cond: "Period summary", icon: "sun" },
];

function getWeatherIconSvg(kind) {
  if (kind === "rain") {
    return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#e2e8f0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 13a4 4 0 0 0 0-8 5 5 0 0 0-9.7-1.4A3.5 3.5 0 0 0 6.5 13H16z"/><line x1="8" y1="17" x2="7" y2="20"/><line x1="12" y1="17" x2="11" y2="20"/><line x1="16" y1="17" x2="15" y2="20"/></svg>`;
  }
  if (kind === "sun") {
    return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fde68a" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32l1.41-1.41"/></svg>`;
  }
  return `<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#f1f5f9" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 19H9a4 4 0 0 1-.8-7.92A5.5 5.5 0 0 1 18.8 12a3.5 3.5 0 0 1-1.3 7z"/></svg>`;
}

function loadRecentCards() {
  try {
    const raw = localStorage.getItem(RECENT_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
  } catch {
    // Ignore localStorage parse errors
  }
  return DEFAULT_RECENT;
}

function saveRecentEntry(city, avgTemp, cond, icon) {
  const existing = loadRecentCards().filter((item) => item.city.toLowerCase() !== city.toLowerCase());
  const updated = [{ city, temp: `${Math.round(avgTemp)}°`, cond, icon }, ...existing].slice(0, 3);
  try {
    localStorage.setItem(RECENT_STORAGE_KEY, JSON.stringify(updated));
  } catch {
    // Ignore quota errors
  }
  renderRecentCards(updated);
}

function renderRecentCards(items = loadRecentCards()) {
  recentCardsContainer.innerHTML = "";
  items.forEach((item) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "recent-tile";
    btn.innerHTML = `
      <div class="recent-tile-top">
        ${getWeatherIconSvg(item.icon)}
        <span class="recent-tile-temp">${item.temp}</span>
      </div>
      <span class="recent-tile-city" title="${item.city}">${item.city}</span>
      <span class="recent-tile-cond">${item.cond}</span>
    `;
    btn.addEventListener("click", () => {
      cityInput.value = item.city;
      form.requestSubmit();
    });
    recentCardsContainer.appendChild(btn);
  });
}

function renderCompareChips() {
  compareChips.innerHTML = "";
  compareCities.forEach((city, idx) => {
    const chip = document.createElement("span");
    chip.className = "city-chip";

    const label = document.createElement("span");
    label.textContent = city;

    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.setAttribute("aria-label", `Remove ${city}`);
    removeBtn.textContent = "×";
    removeBtn.addEventListener("click", () => {
      compareCities.splice(idx, 1);
      renderCompareChips();
    });

    chip.appendChild(label);
    chip.appendChild(removeBtn);
    compareChips.appendChild(chip);
  });
}

function addCompareCitiesFromInput() {
  const raw = compareInput.value.trim();
  if (!raw) return;
  raw.split(";").forEach((part) => {
    const cleaned = part.trim();
    if (!cleaned) return;
    const exists = compareCities.some((c) => c.toLowerCase() === cleaned.toLowerCase());
    if (!exists) {
      compareCities.push(cleaned);
    }
  });
  compareInput.value = "";
  renderCompareChips();
}

function deriveDynamicPeriodSummary(summary) {
  const rain = summary.total_rainfall_mm;
  const rainyDays = summary.rainy_days;
  const days = Math.max(summary.days_analyzed, 1);
  const hum = summary.avg_humidity_pct;
  const temp = summary.avg_temperature_c;
  const swing = summary.avg_diurnal_range_c;
  const rainRatio = rainyDays / days;

  const statsLine =
    `${rain.toFixed(1)} mm rainfall (${rainyDays}/${days} rainy days) • ` +
    `${hum.toFixed(0)}% avg humidity • ${summary.temp_trend_label}`;

  const shortTileLabel = `${rain.toFixed(0)} mm • ${hum.toFixed(0)}% RH`;

  if (rain >= 80 || rainRatio >= 0.4) {
    return {
      headline: `Wet & Rainy\n(${summary.temp_trend_label})`,
      statsLine,
      short: shortTileLabel,
      tag: `${rain.toFixed(0)} mm Rain`,
      icon: "rain",
      theme: "rainy",
    };
  }
  if (rain >= 15 || rainyDays >= 3) {
    return {
      headline: `Periodic Showers\n(${summary.temp_trend_label})`,
      statsLine,
      short: shortTileLabel,
      tag: `${rainyDays} Rainy Days`,
      icon: "rain",
      theme: "rainy",
    };
  }
  if (temp >= 28) {
    return {
      headline: `Warm & ${hum >= 70 ? "Humid" : "Dry"}\n(${summary.temp_trend_label})`,
      statsLine,
      short: shortTileLabel,
      tag: hum >= 70 ? `${hum.toFixed(0)}% Humid` : `${temp.toFixed(1)}°C Avg`,
      icon: "sun",
      theme: "warm",
    };
  }
  if (temp <= 18) {
    return {
      headline: `Cool & ${rain < 5 ? "Dry" : "Crisp"}\n(${summary.temp_trend_label})`,
      statsLine,
      short: shortTileLabel,
      tag: `${swing.toFixed(1)}°C Swing`,
      icon: "cloud",
      theme: "cool",
    };
  }
  if (hum >= 72) {
    return {
      headline: `Humid & Mild\n(${summary.temp_trend_label})`,
      statsLine,
      short: shortTileLabel,
      tag: `${hum.toFixed(0)}% Humidity`,
      icon: "cloud",
      theme: "humid",
    };
  }
  return {
    headline: `Mild & Balanced\n(${summary.temp_trend_label})`,
    statsLine,
    short: shortTileLabel,
    tag: `${temp.toFixed(1)}°C Avg`,
    icon: "sun",
    theme: "mild",
  };
}

renderCompareChips();
renderRecentCards();

addCompareBtn.addEventListener("click", addCompareCitiesFromInput);
compareInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addCompareCitiesFromInput();
  }
});

presetSelect.addEventListener("change", () => {
  if (presetSelect.value) {
    cityInput.value = presetSelect.value;
  }
});

focusSearchBtn.addEventListener("click", () => {
  document.getElementById("controls-card").scrollIntoView({ behavior: "smooth" });
  setTimeout(() => cityInput.focus(), 250);
});

document.querySelectorAll(".period-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    const days = parseInt(pill.dataset.days, 10);
    if (!days) return;
    document.querySelectorAll(".period-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");

    const endVal = endInput.value ? new Date(`${endInput.value}T00:00:00`) : new Date();
    const startVal = new Date(endVal);
    startVal.setDate(endVal.getDate() - (days - 1));
    startInput.value = startVal.toISOString().slice(0, 10);
    form.requestSubmit();
  });
});

function getTemperatureBandAnimation(summary) {
  const temp = summary.avg_temperature_c;
  const rain = summary.total_rainfall_mm;
  const isStorm = rain >= 80;
  const isRainy = rain >= 15 || summary.rainy_days >= 3;

  // 7 distinct temperature-driven animation profiles (<20, 20-21, 21-22, 22-23, 23-24, 24-25, >=25)
  let band;
  if (temp < 20) {
    band = {
      key: "lt-20",
      label: `${temp.toFixed(1)}°C • Cool Mist & Frost Breeze`,
      orbColor: "#93C5FD",
      glowColor: "rgba(147, 197, 253, 0.35)",
      cloudColor: "#CBD5E1",
      accent: "frost",
    };
  } else if (temp < 21) {
    band = {
      key: "20-21",
      label: `${temp.toFixed(1)}°C • Cool Morning Dew`,
      orbColor: "#5EEAD4",
      glowColor: "rgba(94, 234, 212, 0.30)",
      cloudColor: "#CBD5E1",
      accent: "dew",
    };
  } else if (temp < 22) {
    band = {
      key: "21-22",
      label: `${temp.toFixed(1)}°C • Breezy & Partly Cloudy`,
      orbColor: "#7DD3FC",
      glowColor: "rgba(125, 211, 252, 0.35)",
      cloudColor: "#E2E8F0",
      accent: "wind",
    };
  } else if (temp < 23) {
    band = {
      key: "22-23",
      label: `${temp.toFixed(1)}°C • Mild Golden Cloud Glow`,
      orbColor: "#FDE68A",
      glowColor: "rgba(253, 230, 138, 0.36)",
      cloudColor: "#E2E8F0",
      accent: "halo",
    };
  } else if (temp < 24) {
    band = {
      key: "23-24",
      label: `${temp.toFixed(1)}°C • Pleasant Sunbeams`,
      orbColor: "#FBBF24",
      glowColor: "rgba(251, 191, 36, 0.38)",
      cloudColor: "#F1F5F9",
      accent: "sunbeams",
    };
  } else if (temp < 25) {
    band = {
      key: "24-25",
      label: `${temp.toFixed(1)}°C • Warm Breeze & Corona`,
      orbColor: "#FB923C",
      glowColor: "rgba(251, 146, 60, 0.42)",
      cloudColor: "#F1F5F9",
      accent: "corona",
    };
  } else {
    band = {
      key: "gte-25",
      label: `${temp.toFixed(1)}°C • Radiant Solar Warmth`,
      orbColor: "#F97316",
      glowColor: "rgba(249, 115, 22, 0.46)",
      cloudColor: "#FEF3C7",
      accent: "heat",
    };
  }

  if (isStorm) {
    band.label = `${temp.toFixed(1)}°C • Heavy Rain (${rain.toFixed(0)} mm)`;
  } else if (isRainy) {
    band.label = `${temp.toFixed(1)}°C • Showers (${rain.toFixed(0)} mm)`;
  }

  return { band, isRainy, isStorm };
}

function renderHeroWeatherAnimation(summary) {
  const container = document.getElementById("hero-weather-scene");
  if (!container) return;

  const { band, isRainy, isStorm } = getTemperatureBandAnimation(summary);
  const rainMarkup = isRainy
    ? `
      <g stroke="#7DD3FC" stroke-width="2.4" stroke-linecap="round">
        <line class="anim-rain" style="animation-delay:0s" x1="88" y1="116" x2="82" y2="132" />
        <line class="anim-rain" style="animation-delay:0.28s" x1="114" y1="118" x2="108" y2="134" />
        <line class="anim-rain" style="animation-delay:0.55s" x1="140" y1="115" x2="134" y2="131" />
        <line class="anim-rain" style="animation-delay:0.18s" x1="164" y1="118" x2="158" y2="134" />
        ${isStorm ? `<line class="anim-rain" style="animation-delay:0.42s" x1="101" y1="122" x2="95" y2="138" />
                     <line class="anim-rain" style="animation-delay:0.72s" x1="152" y1="122" x2="146" y2="138" />
                     <polygon class="anim-flash" points="134,108 122,130 132,130 124,152 146,124 135,124" fill="#FDE047" />` : ""}
      </g>`
    : "";

  let accentMarkup = "";
  if (band.accent === "frost") {
    accentMarkup = `
      <g fill="#E0F2FE">
        <circle class="anim-frost" style="animation-delay:0s" cx="92" cy="118" r="2.6" />
        <circle class="anim-frost" style="animation-delay:1.1s" cx="132" cy="115" r="3.2" />
        <circle class="anim-frost" style="animation-delay:2.2s" cx="168" cy="120" r="2.4" />
        <circle class="anim-frost" style="animation-delay:0.6s" cx="112" cy="126" r="2.0" />
      </g>`;
  } else if (band.accent === "dew") {
    accentMarkup = `
      <g fill="#99F6E4" opacity="0.85">
        <circle class="anim-frost" style="animation-delay:0s" cx="98" cy="120" r="2.8" />
        <circle class="anim-frost" style="animation-delay:1.4s" cx="138" cy="122" r="2.4" />
        <circle class="anim-frost" style="animation-delay:0.8s" cx="162" cy="118" r="3.0" />
      </g>`;
  } else if (band.accent === "wind") {
    accentMarkup = `
      <g fill="none" stroke="#BAE6FD" stroke-width="2.4" stroke-linecap="round">
        <path class="anim-wind" d="M 48 124 Q 95 112 142 124 T 216 120" />
        <path class="anim-wind" style="animation-delay:0.9s" d="M 62 138 Q 108 128 154 138 T 212 134" />
      </g>`;
  } else if (band.accent === "halo") {
    accentMarkup = `
      <circle class="anim-ripple" cx="166" cy="64" r="32" fill="none" stroke="${band.orbColor}" stroke-width="2" />`;
  } else if (band.accent === "sunbeams") {
    accentMarkup = `
      <g class="anim-spin" stroke="${band.orbColor}" stroke-width="2.6" stroke-linecap="round" opacity="0.9">
        <line x1="166" y1="22" x2="166" y2="32" />
        <line x1="166" y1="96" x2="166" y2="106" />
        <line x1="124" y1="64" x2="134" y2="64" />
        <line x1="198" y1="64" x2="208" y2="64" />
        <line x1="136" y1="34" x2="143" y2="41" />
        <line x1="189" y1="87" x2="196" y2="94" />
        <line x1="196" y1="34" x2="189" y2="41" />
        <line x1="143" y1="87" x2="136" y2="94" />
      </g>`;
  } else if (band.accent === "corona") {
    accentMarkup = `
      <circle class="anim-ripple" cx="166" cy="64" r="30" fill="none" stroke="${band.orbColor}" stroke-width="2.2" />
      <path class="anim-wind" d="M 54 130 Q 104 118 156 130 T 214 126" fill="none" stroke="#FDBA74" stroke-width="2.2" stroke-linecap="round" />`;
  } else {
    accentMarkup = `
      <circle class="anim-ripple" cx="166" cy="64" r="32" fill="none" stroke="${band.orbColor}" stroke-width="2.2" />
      <circle class="anim-ripple anim-ripple-delay" cx="166" cy="64" r="32" fill="none" stroke="#FDE047" stroke-width="1.8" />
      <g fill="#FDBA74">
        <circle class="anim-heat" style="animation-delay:0s" cx="94" cy="126" r="2.8" />
        <circle class="anim-heat" style="animation-delay:0.9s" cx="132" cy="130" r="2.4" />
        <circle class="anim-heat" style="animation-delay:1.8s" cx="172" cy="126" r="3.0" />
      </g>`;
  }

  const showCloud = band.key !== "gte-25" || isRainy;
  const cloudMarkup = showCloud
    ? `
      <g class="anim-cloud-back" opacity="0.55">
        <path d="M 155 96 H 96 A 18 18 0 0 1 94 61 A 24 24 0 0 1 140 54 A 20 20 0 0 1 155 96 Z" fill="${band.cloudColor}" />
      </g>
      <g class="anim-cloud">
        <path d="M 178 108 H 84 A 21 21 0 0 1 81 67 A 29 29 0 0 1 138 56 A 24 24 0 0 1 178 108 Z" fill="${band.cloudColor}" opacity="0.92" />
      </g>`
    : `
      <g class="anim-cloud-back" opacity="0.38">
        <path d="M 138 106 H 76 A 15 15 0 0 1 74 77 A 20 20 0 0 1 114 70 A 16 16 0 0 1 138 106 Z" fill="${band.cloudColor}" />
      </g>`;

  container.setAttribute("data-temp-band", band.key);
  container.innerHTML = `
    <svg class="scene-svg" viewBox="0 0 260 160" role="img" aria-label="${band.label}">
      <defs>
        <radialGradient id="orbGrad" cx="40%" cy="35%" r="65%">
          <stop offset="0%" stop-color="#FFFBEB" />
          <stop offset="55%" stop-color="${band.orbColor}" />
          <stop offset="100%" stop-color="${band.orbColor}" stop-opacity="0.85" />
        </radialGradient>
        <filter id="orbBlur" x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="12" />
        </filter>
      </defs>
      <circle cx="166" cy="64" r="44" fill="${band.glowColor}" filter="url(#orbBlur)" />
      ${accentMarkup}
      <circle class="anim-pulse" cx="166" cy="64" r="24" fill="url(#orbGrad)" />
      ${cloudMarkup}
      ${rainMarkup}
    </svg>
    <span class="scene-badge">${band.label}</span>
  `;
}

function showStatus(message, type = "info") {
  statusBanner.textContent = message;
  statusBanner.className = `status-banner ${type}`;
}

function hideStatus() {
  statusBanner.className = "status-banner hidden";
  statusBanner.textContent = "";
}

function renderResults(data) {
  const loc = data.location;
  const s = data.summary;
  const periodSummary = deriveDynamicPeriodSummary(s);

  // Hero stage bindings + reactive theme + dynamic weather animation
  heroStage.setAttribute("data-weather-theme", periodSummary.theme);
  renderHeroWeatherAnimation(s);
  document.getElementById("resolved-city-name").textContent = loc.display_name;
  document.getElementById("resolved-date-span").textContent = `(${s.start_date} to ${s.end_date})`;
  document.getElementById("hero-avg-temp").textContent = `${s.avg_temperature_c.toFixed(1)}°`;
  document.getElementById("hero-max-temp").textContent = `${s.max_temperature_c.toFixed(1)}°`;
  document.getElementById("hero-min-temp").textContent = `${s.min_temperature_c.toFixed(1)}°`;
  document.getElementById("hero-condition").innerHTML = periodSummary.headline.replace("\n", "<br />");
  document.getElementById("hero-period-stats").textContent = periodSummary.statsLine;
  document.getElementById("resolved-meta").textContent =
    `Coordinates: ${loc.latitude.toFixed(4)}°, ${loc.longitude.toFixed(4)}° • ${s.days_analyzed} days analyzed`;

  const cacheBadge = document.getElementById("cache-badge");
  cacheBadge.textContent = data.from_cache ? "Served from Cache" : "Live Open-Meteo API";

  saveRecentEntry(loc.display_name, s.avg_temperature_c, periodSummary.short, periodSummary.icon);

  // KPI cards
  document.getElementById("kpi-avg-temp").textContent = `${s.avg_temperature_c.toFixed(1)} °C`;
  document.getElementById("kpi-temp-trend").textContent =
    `${s.temp_trend_label} (${s.temp_trend_change_c >= 0 ? "+" : ""}${s.temp_trend_change_c.toFixed(1)} °C)`;

  document.getElementById("kpi-max-min-temp").textContent =
    `${s.max_temperature_c.toFixed(1)}° / ${s.min_temperature_c.toFixed(1)} °C`;
  document.getElementById("kpi-temp-dates").textContent =
    `Max ${s.max_temperature_date} • Min ${s.min_temperature_date}`;

  document.getElementById("kpi-humidity").textContent = `${s.avg_humidity_pct.toFixed(1)} %`;
  document.getElementById("kpi-humidity-range").textContent =
    `Range: ${s.min_humidity_pct.toFixed(1)}% – ${s.max_humidity_pct.toFixed(1)}%`;

  document.getElementById("kpi-rainfall").textContent = `${s.total_rainfall_mm.toFixed(1)} mm`;
  document.getElementById("kpi-rain-days").textContent =
    `Peak ${s.max_daily_rainfall_mm.toFixed(1)} mm (${s.max_rainfall_date}) • ${s.rainy_days} rainy day(s)`;

  const obsList = document.getElementById("observations-list");
  obsList.innerHTML = "";
  data.observations.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    obsList.appendChild(li);
  });

  resultsSection.classList.remove("hidden");

  Plotly.newPlot("chart-temperature", data.charts.temperature.data, data.charts.temperature.layout, { responsive: true });
  Plotly.newPlot("chart-rainfall", data.charts.rainfall.data, data.charts.rainfall.layout, { responsive: true });
  Plotly.newPlot("chart-humidity", data.charts.humidity.data, data.charts.humidity.layout, { responsive: true });

  const cmpSection = document.getElementById("comparison-section");
  if (data.comparison_rows && data.comparison_rows.length > 1) {
    cmpSection.classList.remove("hidden");
    const cmpBody = document.querySelector("#comparison-table tbody");
    cmpBody.innerHTML = "";
    data.comparison_rows.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${row.city}</td>
        <td>${row.days}</td>
        <td>${row.avg_temp_c.toFixed(1)}</td>
        <td>${row.max_temp_c.toFixed(1)}</td>
        <td>${row.min_temp_c.toFixed(1)}</td>
        <td>${row.avg_humidity_pct.toFixed(1)}</td>
        <td>${row.total_rainfall_mm.toFixed(1)}</td>
        <td>${row.trend}</td>
      `;
      cmpBody.appendChild(tr);
    });
    if (data.charts.comparison) {
      Plotly.newPlot("chart-comparison", data.charts.comparison.data, data.charts.comparison.layout, { responsive: true });
    }
    if (data.charts.comparison_rainfall) {
      Plotly.newPlot(
        "chart-comparison-rainfall",
        data.charts.comparison_rainfall.data,
        data.charts.comparison_rainfall.layout,
        { responsive: true }
      );
    }
  } else {
    cmpSection.classList.add("hidden");
  }

  const recordsBody = document.querySelector("#records-table tbody");
  recordsBody.innerHTML = "";
  data.records.forEach((rec) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${rec.date}</td>
      <td>${rec.temp_max_c.toFixed(2)}</td>
      <td>${rec.temp_min_c.toFixed(2)}</td>
      <td>${rec.temp_mean_c.toFixed(2)}</td>
      <td>${rec.humidity_pct.toFixed(2)}</td>
      <td>${rec.precipitation_mm.toFixed(2)}</td>
    `;
    recordsBody.appendChild(tr);
  });

  pdfBtn.disabled = false;
  csvBtn.disabled = false;
}

async function runAnalysis(event) {
  if (event) event.preventDefault();
  hideStatus();
  addCompareCitiesFromInput();

  const city = cityInput.value.trim();
  const startDate = startInput.value;
  const endDate = endInput.value;
  const selectedCompare = [...compareCities];

  if (!city || !startDate || !endDate) {
    showStatus("Please provide a city name, start date, and end date.", "error");
    return;
  }

  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing...";
  showStatus("Fetching historical weather data from Open-Meteo...", "info");

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        city,
        start_date: startDate,
        end_date: endDate,
        compare_cities: selectedCompare,
      }),
    });

    const data = await response.json();
    if (!response.ok) {
      showStatus(data.error || "Failed to analyze weather data.", "error");
      return;
    }

    lastQuery = { city, startDate, endDate, compareCities: selectedCompare };
    hideStatus();
    renderResults(data);
  } catch {
    showStatus("Network error while communicating with the server.", "error");
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze Weather";
  }
}

form.addEventListener("submit", runAnalysis);

async function downloadReportFile(url, buttonEl, loadingText, defaultText, fallbackFilename) {
  buttonEl.disabled = true;
  buttonEl.textContent = loadingText;
  hideStatus();

  try {
    const response = await fetch(url);
    if (!response.ok) {
      let msg = "Failed to generate download.";
      try {
        const errData = await response.json();
        if (errData.error) msg = errData.error;
      } catch {
        // Ignore non-JSON error body
      }
      showStatus(msg, "error");
      return;
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename\*?=(?:UTF-8'')?["']?([^"';]+)["']?/i);
    const filename = match ? decodeURIComponent(match[1]) : fallbackFilename;

    const blobUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  } catch {
    showStatus("Network error while downloading report.", "error");
  } finally {
    buttonEl.disabled = false;
    buttonEl.textContent = defaultText;
  }
}

pdfBtn.addEventListener("click", () => {
  if (!lastQuery) return;
  const params = new URLSearchParams({
    city: lastQuery.city,
    start_date: lastQuery.startDate,
    end_date: lastQuery.endDate,
  });
  if (lastQuery.compareCities.length > 0) {
    params.set("compare_cities", lastQuery.compareCities.join(";"));
  }
  downloadReportFile(
    `/api/report/pdf?${params.toString()}`,
    pdfBtn,
    "Generating PDF...",
    "Download PDF Report",
    "weather_report.pdf"
  );
});

csvBtn.addEventListener("click", () => {
  if (!lastQuery) return;
  const params = new URLSearchParams({
    city: lastQuery.city,
    start_date: lastQuery.startDate,
    end_date: lastQuery.endDate,
  });
  downloadReportFile(
    `/api/report/csv?${params.toString()}`,
    csvBtn,
    "Exporting CSV...",
    "Export CSV",
    "weather_data.csv"
  );
});

// Automatically populate hero & dashboard on initial load for the default city/dates
window.addEventListener("DOMContentLoaded", () => {
  runAnalysis(null);
});
