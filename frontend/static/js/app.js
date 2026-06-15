// ═══════════════════════════════════════════════════════════════
// SECTION 1: CONFIGURATION
// ═══════════════════════════════════════════════════════════════
const API_BASE = '';
const ALERT_THRESHOLD_STORAGE_KEY = 'jti-alert-thresholds.v2';
const THEME_STORAGE_KEY = 'jti-theme';
const ALERT_THRESHOLD_DEFAULTS = {
  snapshotWarnScore: 40,
  snapshotBadScore: 70,
  liveSpeedWarnMax: 25,
  liveSpeedBadMax: 15,
  forecastGrowthWarnPct: 10,
  ciRatioWarn: 0.35,
  mapeWarn: 20,
  mapeBad: 50
};

// ═══════════════════════════════════════════════════════════════
// SECTION 2: STATE
// ═══════════════════════════════════════════════════════════════
let latestSnapshotPayload = null;
let latestStudyPayload = null;
let latestEdaPayload = null;
let latestLivePayload = null;
let latestSchedulerMonitorPayload = null;
let alertThresholds = { ...ALERT_THRESHOLD_DEFAULTS };
let activeTab = 'dashboard';

// ═══════════════════════════════════════════════════════════════
// SECTION 3: DOM REFERENCES
// ═══════════════════════════════════════════════════════════════
const els = {
  // Inputs & Selects
  road: document.getElementById('road'),
  direction: document.getElementById('direction'),
  target: document.getElementById('target'),
  snapshotSource: document.getElementById('snapshotSource'),
  snapshotProvider: document.getElementById('snapshotProvider'),
  snapshotAt: document.getElementById('snapshotAt'),
  liveProvider: document.getElementById('liveProvider'),
  historyLimit: document.getElementById('historyLimit'),
  horizon: document.getElementById('horizon'),
  mapView: document.getElementById('mapView'),
  mapIncidents: document.getElementById('mapIncidents'),

  // Buttons
  refreshBtn: document.getElementById('refreshBtn'),
  themeToggle: document.getElementById('themeToggle'),
  advancedToggle: document.getElementById('advancedToggle'),
  thresholdToggle: document.getElementById('thresholdToggle'),
  rankingBtn: document.getElementById('rankingBtn'),
  refreshSchedulerBtn: document.getElementById('refreshSchedulerBtn'),
  applyThresholdsBtn: document.getElementById('applyThresholdsBtn'),
  resetThresholdsBtn: document.getElementById('resetThresholdsBtn'),
  downloadTrendSvgBtn: document.getElementById('downloadTrendSvgBtn'),
  downloadHeatmapPngBtn: document.getElementById('downloadHeatmapPngBtn'),
  downloadSnapshotCsvBtn: document.getElementById('downloadSnapshotCsvBtn'),
  downloadStudyCsvBtn: document.getElementById('downloadStudyCsvBtn'),
  printAnalysisPdfBtn: document.getElementById('printAnalysisPdfBtn'),
  generateRankingExportBtn: document.getElementById('generateRankingExportBtn'),
  downloadRankingCsvBtn: document.getElementById('downloadRankingCsvBtn'),
  downloadRankingTopCsvBtn: document.getElementById('downloadRankingTopCsvBtn'),
  downloadRankingSummaryBtn: document.getElementById('downloadRankingSummaryBtn'),

  // Containers & Displays
  summaryGrid: document.getElementById('summaryGrid'),
  snapshotBody: document.getElementById('snapshotBody'),
  snapshotMeta: document.getElementById('snapshotMeta'),
  roadAlerts: document.getElementById('roadAlerts'),
  roadMapFrame: document.getElementById('roadMapFrame'),
  mapMeta: document.getElementById('mapMeta'),
  mapNote: document.getElementById('mapNote'),
  studyMetrics: document.getElementById('studyMetrics'),
  studyDiagnostics: document.getElementById('studyDiagnostics'),
  studyMeta: document.getElementById('studyMeta'),
  latestActual: document.getElementById('latestActual'),
  holdoutComparisonChart: document.getElementById('holdoutComparisonChart'),
  holdoutMeta: document.getElementById('holdoutMeta'),
  holdoutCaption: document.getElementById('holdoutCaption'),
  forecastList: document.getElementById('forecastList'),
  edaMetrics: document.getElementById('edaMetrics'),
  edaQualityBody: document.getElementById('edaQualityBody'),
  edaCorrelationBody: document.getElementById('edaCorrelationBody'),
  edaTrendBody: document.getElementById('edaTrendBody'),
  edaHourlyBody: document.getElementById('edaHourlyBody'),
  edaFindings: document.getElementById('edaFindings'),
  edaTrendSparkline: document.getElementById('edaTrendSparkline'),
  edaTrendCaption: document.getElementById('edaTrendCaption'),
  edaHeatmap: document.getElementById('edaHeatmap'),
  edaHeatmapCaption: document.getElementById('edaHeatmapCaption'),
  edaDescriptiveBody: document.getElementById('edaDescriptiveBody'),
  liveMetrics: document.getElementById('liveMetrics'),
  liveBody: document.getElementById('liveBody'),
  schedulerMetrics: document.getElementById('schedulerMetrics'),
  schedulerSnapshotBody: document.getElementById('schedulerSnapshotBody'),
  schedulerLogMeta: document.getElementById('schedulerLogMeta'),
  schedulerLogTail: document.getElementById('schedulerLogTail'),
  rankingBody: document.getElementById('rankingBody'),
  rankingExportStatus: document.getElementById('rankingExportStatus'),
  lastUpdated: document.getElementById('lastUpdated'),
  toastContainer: document.getElementById('toastContainer'),
  tabBar: document.getElementById('tabBar'),
  controlsAdvanced: document.getElementById('controlsAdvanced'),
  thresholdPanel: document.getElementById('thresholdPanel'),
  thresholdMeta: document.getElementById('thresholdMeta'),

  // Threshold Inputs
  snapshotWarnScore: document.getElementById('snapshotWarnScore'),
  snapshotBadScore: document.getElementById('snapshotBadScore'),
  liveSpeedWarnMax: document.getElementById('liveSpeedWarnMax'),
  liveSpeedBadMax: document.getElementById('liveSpeedBadMax'),
  forecastGrowthWarnPct: document.getElementById('forecastGrowthWarnPct'),
  ciRatioWarn: document.getElementById('ciRatioWarn'),
  mapeWarn: document.getElementById('mapeWarn'),
  mapeBad: document.getElementById('mapeBad')
};

// ═══════════════════════════════════════════════════════════════
// SECTION 4: UTILITY FUNCTIONS
// ═══════════════════════════════════════════════════════════════
function fmtNumber(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return '-';
  return Number(value).toLocaleString('en-US', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits
  });
}

function fmtRange(min, max, digits = 1) {
  return `${fmtNumber(min, digits)} – ${fmtNumber(max, digits)}`;
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function slugify(value) {
  return String(value ?? 'eda')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60) || 'eda';
}

function downloadBlob(filename, blob) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function csvEscape(value) {
  if (value === null || value === undefined) return '';
  const text = String(value);
  if (!/[",\n]/.test(text)) return text;
  return `"${text.replace(/"/g, '""')}"`;
}

function rowsToCsv(rows) {
  if (!rows.length) return '';
  const headerSet = new Set();
  rows.forEach(row => Object.keys(row).forEach(key => headerSet.add(key)));
  const headers = Array.from(headerSet);
  const lines = [headers.join(',')];
  rows.forEach(row => {
    lines.push(headers.map(key => csvEscape(row[key])).join(','));
  });
  return lines.join('\n');
}

function triggerCsvDownload(filename, rows) {
  if (!rows.length) {
    showToast('No data available to export to CSV.', 'error');
    return;
  }
  downloadBlob(filename, new Blob([rowsToCsv(rows)], { type: 'text/csv;charset=utf-8' }));
}

async function fetchJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch (e) { }
    throw new Error(detail);
  }
  return response.json();
}

async function downloadFile(url, fallbackFilename) {
  const response = await fetch(url);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch (e) { }
    throw new Error(detail);
  }
  const blob = await response.blob();
  const contentDisposition = response.headers.get('Content-Disposition') || '';
  const match = contentDisposition.match(/filename="?([^";]+)"?/i);
  const filename = match ? match[1] : fallbackFilename;
  downloadBlob(filename, blob);
}

function showToast(message, type = 'error') {
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  els.toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 5000);
}

function updateLastUpdated() {
  const now = new Date();
  els.lastUpdated.textContent = `Updated ${now.toLocaleTimeString('en-US', { hour12: false })}`;
}

// ═══════════════════════════════════════════════════════════════
// SECTION 5: THEME MANAGEMENT
// ═══════════════════════════════════════════════════════════════
function initTheme() {
  const saved = localStorage.getItem(THEME_STORAGE_KEY);
  const theme = saved ? saved : 'dark';
  document.documentElement.setAttribute('data-theme', theme);
  updateThemeIcons(theme);
}

function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem(THEME_STORAGE_KEY, next);
  updateThemeIcons(next);
  
  // Re-render charts based on theme if data exists
  if (latestStudyPayload) renderHoldoutChart(Array.isArray(latestStudyPayload.holdout_tail) ? latestStudyPayload.holdout_tail : []);
  if (latestEdaPayload) {
    renderTrendSparkline(latestEdaPayload.citywide_trend.slice(-24));
    renderWeekdayHourHeatmap(latestEdaPayload.weekday_hour);
  }
}

function updateThemeIcons(theme) {
  const moon = document.getElementById('themeIconMoon');
  const sun = document.getElementById('themeIconSun');
  if (theme === 'dark') {
    moon.style.display = 'block';
    sun.style.display = 'none';
  } else {
    moon.style.display = 'none';
    sun.style.display = 'block';
  }
}

// ═══════════════════════════════════════════════════════════════
// SECTION 6: TAB MANAGEMENT
// ═══════════════════════════════════════════════════════════════
function initTabs() {
  const tabBtns = els.tabBar.querySelectorAll('.tab-btn');
  tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      // Deactivate all
      tabBtns.forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      
      // Activate clicked
      btn.classList.add('active');
      activeTab = btn.getAttribute('data-tab');
      const panel = document.getElementById(`tab-${activeTab}`);
      if (panel) panel.classList.add('active');
    });
  });
}

// ═══════════════════════════════════════════════════════════════
// SECTION 7: THRESHOLD MANAGEMENT
// ═══════════════════════════════════════════════════════════════
function sanitizeThresholds(candidate) {
  const next = {
    snapshotWarnScore: Number(candidate.snapshotWarnScore ?? ALERT_THRESHOLD_DEFAULTS.snapshotWarnScore),
    snapshotBadScore: Number(candidate.snapshotBadScore ?? ALERT_THRESHOLD_DEFAULTS.snapshotBadScore),
    liveSpeedWarnMax: Number(candidate.liveSpeedWarnMax ?? ALERT_THRESHOLD_DEFAULTS.liveSpeedWarnMax),
    liveSpeedBadMax: Number(candidate.liveSpeedBadMax ?? ALERT_THRESHOLD_DEFAULTS.liveSpeedBadMax),
    forecastGrowthWarnPct: Number(candidate.forecastGrowthWarnPct ?? ALERT_THRESHOLD_DEFAULTS.forecastGrowthWarnPct),
    ciRatioWarn: Number(candidate.ciRatioWarn ?? ALERT_THRESHOLD_DEFAULTS.ciRatioWarn),
    mapeWarn: Number(candidate.mapeWarn ?? ALERT_THRESHOLD_DEFAULTS.mapeWarn),
    mapeBad: Number(candidate.mapeBad ?? ALERT_THRESHOLD_DEFAULTS.mapeBad),
  };

  if (!Number.isFinite(next.snapshotWarnScore)) next.snapshotWarnScore = ALERT_THRESHOLD_DEFAULTS.snapshotWarnScore;
  if (!Number.isFinite(next.snapshotBadScore)) next.snapshotBadScore = ALERT_THRESHOLD_DEFAULTS.snapshotBadScore;
  if (!Number.isFinite(next.liveSpeedWarnMax)) next.liveSpeedWarnMax = ALERT_THRESHOLD_DEFAULTS.liveSpeedWarnMax;
  if (!Number.isFinite(next.liveSpeedBadMax)) next.liveSpeedBadMax = ALERT_THRESHOLD_DEFAULTS.liveSpeedBadMax;
  if (!Number.isFinite(next.forecastGrowthWarnPct)) next.forecastGrowthWarnPct = ALERT_THRESHOLD_DEFAULTS.forecastGrowthWarnPct;
  if (!Number.isFinite(next.ciRatioWarn)) next.ciRatioWarn = ALERT_THRESHOLD_DEFAULTS.ciRatioWarn;
  if (!Number.isFinite(next.mapeWarn)) next.mapeWarn = ALERT_THRESHOLD_DEFAULTS.mapeWarn;
  if (!Number.isFinite(next.mapeBad)) next.mapeBad = ALERT_THRESHOLD_DEFAULTS.mapeBad;

  next.snapshotWarnScore = Math.max(0, Math.min(next.snapshotWarnScore, 100));
  next.snapshotBadScore = Math.max(next.snapshotWarnScore, Math.min(next.snapshotBadScore, 100));
  next.liveSpeedWarnMax = Math.max(0, next.liveSpeedWarnMax);
  next.liveSpeedBadMax = Math.max(0, Math.min(next.liveSpeedBadMax, next.liveSpeedWarnMax));
  next.forecastGrowthWarnPct = Math.max(0, next.forecastGrowthWarnPct);
  next.ciRatioWarn = Math.max(0, next.ciRatioWarn);
  next.mapeWarn = Math.max(0, next.mapeWarn);
  next.mapeBad = Math.max(next.mapeWarn, next.mapeBad);
  
  return next;
}

function syncThresholdInputs() {
  const map = {
    snapshotWarnScore: els.snapshotWarnScore,
    snapshotBadScore: els.snapshotBadScore,
    liveSpeedWarnMax: els.liveSpeedWarnMax,
    liveSpeedBadMax: els.liveSpeedBadMax,
    forecastGrowthWarnPct: els.forecastGrowthWarnPct,
    ciRatioWarn: els.ciRatioWarn,
    mapeWarn: els.mapeWarn,
    mapeBad: els.mapeBad
  };
  Object.entries(map).forEach(([key, input]) => {
    if (input) input.value = String(alertThresholds[key]);
  });
  if (els.thresholdMeta) {
    els.thresholdMeta.textContent = `score ${fmtNumber(alertThresholds.snapshotWarnScore, 0)}/${fmtNumber(alertThresholds.snapshotBadScore, 0)} | speed ${fmtNumber(alertThresholds.liveSpeedBadMax, 0)}/${fmtNumber(alertThresholds.liveSpeedWarnMax, 0)}`;
  }
}

function loadAlertThresholds() {
  try {
    const raw = localStorage.getItem(ALERT_THRESHOLD_STORAGE_KEY);
    if (!raw) {
      alertThresholds = { ...ALERT_THRESHOLD_DEFAULTS };
      syncThresholdInputs();
      return;
    }
    alertThresholds = sanitizeThresholds(JSON.parse(raw));
  } catch (error) {
    alertThresholds = { ...ALERT_THRESHOLD_DEFAULTS };
  }
  syncThresholdInputs();
}

function applyThresholdsFromInputs() {
  const candidate = {
    snapshotWarnScore: els.snapshotWarnScore.value,
    snapshotBadScore: els.snapshotBadScore.value,
    liveSpeedWarnMax: els.liveSpeedWarnMax.value,
    liveSpeedBadMax: els.liveSpeedBadMax.value,
    forecastGrowthWarnPct: els.forecastGrowthWarnPct.value,
    ciRatioWarn: els.ciRatioWarn.value,
    mapeWarn: els.mapeWarn.value,
    mapeBad: els.mapeBad.value
  };
  alertThresholds = sanitizeThresholds(candidate);
  localStorage.setItem(ALERT_THRESHOLD_STORAGE_KEY, JSON.stringify(alertThresholds));
  syncThresholdInputs();
  renderRoadAlerts();
  showToast('Thresholds updated successfully.', 'success');
}

function resetAlertThresholds() {
  alertThresholds = { ...ALERT_THRESHOLD_DEFAULTS };
  localStorage.removeItem(ALERT_THRESHOLD_STORAGE_KEY);
  syncThresholdInputs();
  renderRoadAlerts();
  showToast('Thresholds reset to defaults.', 'success');
}

// ═══════════════════════════════════════════════════════════════
// SECTION 8: ALERT RENDERING
// ═══════════════════════════════════════════════════════════════
function alertCard(severity, label, text) {
  return `<div class="alert-item ${severity}"><span class="alert-title">${escapeHtml(label)}</span><p class="alert-text">${escapeHtml(text)}</p></div>`;
}

function selectedSnapshotRow() {
  if (!latestSnapshotPayload || !Array.isArray(latestSnapshotPayload.rows)) return null;
  return latestSnapshotPayload.rows.find(row => row.road_name === els.road.value) || null;
}

function selectedLiveMatch() {
  if (!latestLivePayload || !Array.isArray(latestLivePayload.road_matches)) return null;
  return latestLivePayload.road_matches.find(row => row.matched_road_name === els.road.value) || null;
}

function renderRoadAlerts() {
  const container = els.roadAlerts;
  const alerts = [];
  const snapshotRow = selectedSnapshotRow();
  const liveMatch = selectedLiveMatch();
  const study = latestStudyPayload;
  const th = alertThresholds;

  // Snapshot Alerts
  if (snapshotRow) {
    const score = Number(snapshotRow.congestion_score);
    if (Number.isFinite(score) && score >= th.snapshotBadScore) {
      alerts.push(["bad", "Snapshot Status", `${snapshotRow.road_name} exceeds critical threshold with score ${fmtNumber(score, 1)}.`]);
    } else if (Number.isFinite(score) && score >= th.snapshotWarnScore) {
      alerts.push(["warn", "Snapshot Status", `${snapshotRow.road_name} exceeds warning threshold with score ${fmtNumber(score, 1)}.`]);
    } else {
      alerts.push(["ok", "Snapshot Status", `${snapshotRow.road_name} is within safe range.`]);
    }
  }

  // Live Alerts
  if (liveMatch) {
    const speed = Number(liveMatch.live_speed);
    if ((liveMatch.live_status || "") === "Macet" || (Number.isFinite(speed) && speed <= th.liveSpeedBadMax)) {
      alerts.push(["bad", "Live Overlay", `Provider shows high pressure at ${fmtNumber(speed, 1)} km/h.`]);
    } else if ((liveMatch.live_status || "") === "Padat" || (Number.isFinite(speed) && speed <= th.liveSpeedWarnMax)) {
      alerts.push(["warn", "Live Overlay", `Provider shows moderate slowdown at ${fmtNumber(speed, 1)} km/h.`]);
    } else {
      alerts.push(["ok", "Live Overlay", `Provider conditions are stable.`]);
    }
  } else if (latestLivePayload && latestLivePayload.provider && latestLivePayload.provider !== "OFF") {
    alerts.push(["warn", "Live Overlay", "No clear live match found; relying on research snapshot."]);
  }

  // Study / Forecast Alerts
  if (study && Array.isArray(study.forecast) && study.forecast.length) {
    const latestActual = Number(study.latest_actual?.actual);
    const peakForecast = Number(study.forecast_summary?.peak_forecast);
    const growthPct = Number.isFinite(latestActual) && latestActual !== 0 ? ((peakForecast - latestActual) / latestActual) * 100 : null;
    
    if (growthPct !== null && growthPct >= th.forecastGrowthWarnPct) {
      alerts.push(["warn", "Forecast Horizon", `Peak forecast ${fmtNumber(peakForecast, 1)} estimated ${fmtNumber(growthPct, 1)}% increase.`]);
    } else {
      alerts.push(["ok", "Forecast Horizon", `Peak forecast ${fmtNumber(peakForecast, 1)} remains near latest actual.`]);
    }

    const firstF = study.forecast[0];
    const ciWidth = Number(firstF.ci_upper) - Number(firstF.ci_lower);
    const ciRatio = Number(firstF.forecast) !== 0 ? ciWidth / Math.abs(Number(firstF.forecast)) : null;
    
    if (ciRatio !== null && ciRatio > th.ciRatioWarn) {
      alerts.push(["warn", "Forecast Confidence", `Prediction interval is wide (${fmtNumber(firstF.ci_lower, 1)} - ${fmtNumber(firstF.ci_upper, 1)}), interpret with caution.`]);
    } else {
      alerts.push(["ok", "Forecast Confidence", `Prediction interval is relatively tight (${fmtNumber(firstF.ci_lower, 1)} - ${fmtNumber(firstF.ci_upper, 1)}).`]);
    }

    const mape = Number(study.metrics?.mape);
    if (Number.isFinite(mape)) {
      if (mape >= th.mapeBad) {
        alerts.push(["bad", "Model Accuracy", `MAPE ${fmtNumber(mape, 2)}% exceeds critical threshold.`]);
      } else if (mape >= th.mapeWarn) {
        alerts.push(["warn", "Model Accuracy", `MAPE ${fmtNumber(mape, 2)}% exceeds warning threshold.`]);
      } else {
        alerts.push(["ok", "Model Accuracy", `MAPE ${fmtNumber(mape, 2)}% is within acceptable range.`]);
      }
    }
  }

  if (!alerts.length) {
    container.innerHTML = alertCard("ok", "System Status", "No active alerts based on current data.");
    return;
  }
  container.innerHTML = alerts.slice(0, 6).map(([sev, lbl, txt]) => alertCard(sev, lbl, txt)).join("");
}

// ═══════════════════════════════════════════════════════════════
// SECTION 9: CHART RENDERING
// ═══════════════════════════════════════════════════════════════
function getThemeColors() {
  const theme = document.documentElement.getAttribute('data-theme') || 'dark';
  return theme === 'dark' ? {
    bg: '#1a2030', grid: '#2a3343', text: '#6b7789', actual: '#60a5fa', pred: '#34d399', heatmapDark: '#12161f', heatmapLight: '#60a5fa'
  } : {
    bg: '#ffffff', grid: '#e8ecf1', text: '#9ca3af', actual: '#2563eb', pred: '#059669', heatmapDark: '#eef1f5', heatmapLight: '#2563eb'
  };
}

function renderHoldoutChart(rows) {
  const svg = els.holdoutComparisonChart;
  if (!rows.length) {
    svg.innerHTML = '';
    els.holdoutMeta.textContent = 'holdout test 20%';
    els.holdoutCaption.textContent = 'No holdout data available.';
    return;
  }

  const c = getThemeColors();
  const width = 580, height = 220;
  const padL = 48, padR = 20, padT = 20, padB = 32;
  const innerW = width - padL - padR, innerH = height - padT - padB;
  
  const allVals = rows.flatMap(r => [Number(r.actual), Number(r.predicted)]).filter(v => Number.isFinite(v));
  const min = Math.min(...allVals), max = Math.max(...allVals);
  const range = max - min || 1;
  
  const yFn = v => height - padB - ((v - min) / range) * innerH;
  const xFn = i => padL + (i / Math.max(rows.length - 1, 1)) * innerW;
  
  const actualPts = rows.map((r, i) => `${xFn(i)},${yFn(Number(r.actual))}`).join(' ');
  const predPts = rows.map((r, i) => `${xFn(i)},${yFn(Number(r.predicted))}`).join(' ');
  const grids = [0, 0.5, 1].map(ratio => max - ratio * range);
  
  const latest = rows[rows.length - 1];
  const lastGap = Math.abs(Number(latest.actual) - Number(latest.predicted));

  svg.innerHTML = `
    <rect x="0" y="0" width="${width}" height="${height}" rx="10" fill="${c.bg}"></rect>
    ${grids.map(v => {
      const y = yFn(v);
      return `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="${c.grid}" stroke-dasharray="4 5"></line>
      <text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="${c.text}" font-size="10" font-family="Inter">${fmtNumber(v, 1)}</text>`;
    }).join('')}
    <line x1="${padL}" y1="${height - padB}" x2="${width - padR}" y2="${height - padB}" stroke="${c.grid}"></line>
    <polyline points="${actualPts}" fill="none" stroke="${c.actual}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"></polyline>
    <polyline points="${predPts}" fill="none" stroke="${c.pred}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"></polyline>
    <circle cx="${xFn(rows.length - 1)}" cy="${yFn(Number(latest.actual))}" r="4" fill="${c.actual}"></circle>
    <circle cx="${xFn(rows.length - 1)}" cy="${yFn(Number(latest.predicted))}" r="4" fill="${c.pred}"></circle>
    <text x="${padL}" y="12" fill="${c.actual}" font-size="11" font-weight="600" font-family="Inter">Actual</text>
    <text x="${padL + 50}" y="12" fill="${c.pred}" font-size="11" font-weight="600" font-family="Inter">Predicted</text>
  `;

  els.holdoutMeta.textContent = `${rows.length} test points`;
  els.holdoutCaption.textContent = `Actual vs predicted on 20% test data. Period ${rows[0].datetime || '-'} to ${latest.datetime || '-'}, final gap ${fmtNumber(lastGap, 1)}.`;
}

function renderTrendSparkline(rows) {
  const svg = els.edaTrendSparkline;
  if (!rows.length) {
    svg.innerHTML = '';
    els.edaTrendCaption.textContent = 'No trend data.';
    return;
  }

  const c = getThemeColors();
  const vals = rows.map(r => Number(r.vol_smp ?? r.vehicle_total ?? 0));
  const min = Math.min(...vals), max = Math.max(...vals);
  const range = max - min || 1;
  const width = 400, height = 130;
  const padX = 8, padY = 10;
  const innerW = width - padX * 2, innerH = height - padY * 2;
  
  const pts = vals.map((v, i) => `${padX + (i / Math.max(vals.length - 1, 1)) * innerW},${height - padY - ((v - min) / range) * innerH}`);
  const areaPts = [`${padX},${height - padY}`, ...pts, `${width - padX},${height - padY}`].join(' ');
  const last = rows[rows.length - 1];

  svg.innerHTML = `
    <rect x="0" y="0" width="${width}" height="${height}" fill="transparent"></rect>
    <defs>
      <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${c.actual}" stop-opacity="0.24" />
        <stop offset="100%" stop-color="${c.actual}" stop-opacity="0.03" />
      </linearGradient>
    </defs>
    <polyline points="${areaPts}" fill="url(#trendFill)" stroke="none"></polyline>
    <polyline points="${pts.join(' ')}" fill="none" stroke="${c.actual}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"></polyline>
    <circle cx="${pts[pts.length - 1].split(',')[0]}" cy="${pts[pts.length - 1].split(',')[1]}" r="4" fill="${c.actual}"></circle>
  `;
  els.edaTrendCaption.textContent = `Trend ${rows[0].datetime || '-'} to ${last.datetime || '-'} | latest ${fmtNumber(last.vol_smp, 1)}`;
}

function renderWeekdayHourHeatmap(cells) {
  const canvas = els.edaHeatmap;
  const ctx = canvas.getContext('2d');
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!cells.length) {
    els.edaHeatmapCaption.textContent = 'No weekday-hour pattern available.';
    return;
  }

  const c = getThemeColors();
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const hours = Array.from({ length: 24 }, (_, i) => i);
  const vals = cells.map(cell => Number(cell.value ?? 0));
  const min = Math.min(...vals), max = Math.max(...vals);
  const range = max - min || 1;
  const padL = 36, padT = 12;
  const cellW = (w - padL - 8) / hours.length;
  const cellH = (h - padT - 20) / days.length;
  const lookup = new Map(cells.map(cell => [`${cell.weekday.slice(0, 3)}|${cell.hour}`, Number(cell.value ?? 0)]));

  function hexToRgb(hex) {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result ? [parseInt(result[1], 16), parseInt(result[2], 16), parseInt(result[3], 16)] : [0, 0, 0];
  }

  const darkRgb = hexToRgb(c.heatmapDark);
  const lightRgb = hexToRgb(c.heatmapLight);

  function colorFor(v) {
    const ratio = (v - min) / range;
    const r = Math.round(darkRgb[0] + ratio * (lightRgb[0] - darkRgb[0]));
    const g = Math.round(darkRgb[1] + ratio * (lightRgb[1] - darkRgb[1]));
    const b = Math.round(darkRgb[2] + ratio * (lightRgb[2] - darkRgb[2]));
    return `rgb(${r},${g},${b})`;
  }

  ctx.font = '10px Inter, sans-serif';
  ctx.fillStyle = c.text;
  ctx.textAlign = 'right';
  days.forEach((day, i) => {
    ctx.fillText(day, padL - 6, padT + i * cellH + cellH * 0.7);
  });
  ctx.textAlign = 'center';
  hours.forEach((hr, i) => {
    if (hr % 4 === 0) ctx.fillText(String(hr).padStart(2, '0'), padL + i * cellW + cellW / 2, h - 4);
  });

  days.forEach((day, rIdx) => {
    hours.forEach((hr, cIdx) => {
      const v = lookup.get(`${day}|${hr}`);
      ctx.fillStyle = v === undefined ? c.heatmapDark : colorFor(v);
      ctx.fillRect(padL + cIdx * cellW, padT + rIdx * cellH, cellW - 1, cellH - 1);
    });
  });

  els.edaHeatmapCaption.textContent = `Values range from ${fmtNumber(min, 1)} to ${fmtNumber(max, 1)}.`;
}

// ═══════════════════════════════════════════════════════════════
// SECTION 10: EDA FINDINGS
// ═══════════════════════════════════════════════════════════════
function buildTopFindings(payload) {
  const finds = [];
  const qty = Array.isArray(payload.quality_metrics) ? payload.quality_metrics : [];
  const miss = qty.filter(r => String(r.metric || '').startsWith('Missing')).map(r => ({ metric: r.metric, v: Number(r.value || 0) })).sort((a, b) => b.v - a.v);
  if (miss.length && miss[0].v > 0) finds.push({ label: 'Data Quality', text: `${miss[0].metric} is the largest gap with ${fmtNumber(miss[0].v, 0)} rows missing.` });

  const corr = Array.isArray(payload.correlation) ? payload.correlation : [];
  const pair = corr.filter(c => c.x && c.y && c.x !== c.y).map(c => ({ x: c.x, y: c.y, v: Number(c.value || 0), a: Math.abs(Number(c.value || 0)) })).sort((a, b) => b.a - a.a)[0];
  if (pair) finds.push({ label: 'Correlation', text: `Strongest ${pair.v >= 0 ? 'positive' : 'negative'} relationship is between ${pair.y} and ${pair.x} (r = ${fmtNumber(pair.v, 2)}).` });

  const cityRows = Array.isArray(payload.citywide_trend) ? payload.citywide_trend : [];
  const peakCity = cityRows.filter(r => r.vol_smp != null).reduce((best, r) => (!best || Number(r.vol_smp) > Number(best.vol_smp) ? r : best), null);
  if (peakCity) finds.push({ label: 'City Peak', text: `Aggregate city peak occurred at ${peakCity.datetime || '-'} with VOL_SMP ${fmtNumber(peakCity.vol_smp, 1)}.` });

  const hourly = Array.isArray(payload.hourly_distribution) ? payload.hourly_distribution : [];
  const peakHr = hourly.filter(r => r.median != null).reduce((best, r) => (!best || Number(r.median) > Number(best.median) ? r : best), null);
  if (peakHr) finds.push({ label: 'Peak Hour', text: `Highest median for target is at ${String(peakHr.hour).padStart(2, '0')}:00 with value ${fmtNumber(peakHr.median, 1)}.` });

  const wdayHr = Array.isArray(payload.weekday_hour) ? payload.weekday_hour : [];
  const hot = wdayHr.filter(r => r.value != null).reduce((best, r) => (!best || Number(r.value) > Number(best.value) ? r : best), null);
  if (hot) finds.push({ label: 'Temporal Hotspot', text: `Highest overall hotspot occurs on ${hot.weekday} at ${String(hot.hour).padStart(2, '0')}:00 with value ${fmtNumber(hot.value, 1)}.` });

  return finds.slice(0, 5);
}

function renderFindings(items) {
  if (!items.length) {
    els.edaFindings.innerHTML = `<div class="finding-item"><span class="finding-kicker">Finding</span>No significant findings available.</div>`;
    return;
  }
  els.edaFindings.innerHTML = items.map(it => `<div class="finding-item"><span class="finding-kicker">${escapeHtml(it.label)}</span>${escapeHtml(it.text)}</div>`).join('');
}

// ═══════════════════════════════════════════════════════════════
// SECTION 11: DATA EXPORT
// ═══════════════════════════════════════════════════════════════
function buildSnapshotCsvRows() {
  if (!latestSnapshotPayload || !Array.isArray(latestSnapshotPayload.rows)) return [];
  return latestSnapshotPayload.rows.map(row => ({
    snapshot_time: latestSnapshotPayload.snapshot_time, direction: latestSnapshotPayload.direction, source: latestSnapshotPayload.source, provider: latestSnapshotPayload.provider || '', road_name: row.road_name, status: row.status, congestion_score: row.congestion_score, vol_smp: row.vol_smp, avg_speed: row.avg_speed, vehicle_total: row.vehicle_total, latitude: row.latitude, longitude: row.longitude
  }));
}

function buildStudyCsvRows() {
  if (!latestStudyPayload) return [];
  const holdout = Array.isArray(latestStudyPayload.holdout_tail) ? latestStudyPayload.holdout_tail.map(r => ({
    row_type: 'holdout', road_name: latestStudyPayload.road_name, direction: latestStudyPayload.direction, target: latestStudyPayload.target, model_order: (latestStudyPayload.order || []).join(','), datetime: r.datetime, actual: r.actual, predicted: r.predicted, forecast: '', ci_lower: '', ci_upper: ''
  })) : [];
  const fcast = Array.isArray(latestStudyPayload.forecast) ? latestStudyPayload.forecast.map(r => ({
    row_type: 'forecast', road_name: latestStudyPayload.road_name, direction: latestStudyPayload.direction, target: latestStudyPayload.target, model_order: (latestStudyPayload.order || []).join(','), datetime: r.datetime, actual: '', predicted: '', forecast: r.forecast, ci_lower: r.ci_lower, ci_upper: r.ci_upper
  })) : [];
  return [...holdout, ...fcast];
}

function currentEdaFilenameBase() {
  return `eda-${slugify(els.road.value || 'road')}-${slugify(els.direction.value || 'both')}-${slugify(els.target.value || 'vol_smp')}`;
}

function downloadTrendSvg() {
  const svg = els.edaTrendSparkline;
  if (!svg || !svg.innerHTML.trim()) { showToast('SVG not ready.', 'error'); return; }
  let markup = svg.outerHTML;
  if (!markup.includes('xmlns=')) markup = markup.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ');
  downloadBlob(`${currentEdaFilenameBase()}-trend.svg`, new Blob([`<?xml version="1.0" encoding="UTF-8"?>\n${markup}`], { type: 'image/svg+xml;charset=utf-8' }));
}

function downloadHeatmapPng() {
  const canvas = els.edaHeatmap;
  if (!canvas) { showToast('Heatmap not ready.', 'error'); return; }
  canvas.toBlob(blob => {
    if (!blob) showToast('Failed to create PNG.', 'error');
    else downloadBlob(`${currentEdaFilenameBase()}-heatmap.png`, blob);
  }, 'image/png');
}

function printAnalysisPdf() {
  if (!latestSnapshotPayload || !latestStudyPayload) { showToast('Analysis data not ready for report.', 'error'); return; }
  const sRows = (latestSnapshotPayload.rows || []).slice(0, 8);
  const fRows = (latestStudyPayload.forecast || []).slice(0, 8);
  const hRows = (latestStudyPayload.holdout_tail || []).slice(-8);
  const alerts = els.roadAlerts.innerHTML || '';
  const win = window.open('', '_blank', 'noopener,noreferrer');
  if (!win) { showToast('Popup blocked. Cannot print PDF.', 'error'); return; }
  
  win.document.write(`
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8"><title>Traffic Analysis Report</title>
      <style>
        body { font-family: -apple-system, sans-serif; margin: 28px; color: #1f2933; }
        h1 { font-size: 24px; margin: 0 0 12px; } h2 { font-size: 16px; margin: 24px 0 12px; }
        table { width: 100%; border-collapse: collapse; font-size: 12px; }
        th, td { border: 1px solid #d7dce2; padding: 8px; text-align: left; } th { background: #f5f7fa; }
        .meta { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 20px;}
        .card { border: 1px solid #d7dce2; padding: 12px; border-radius: 8px; background: #fbfcfd; }
      </style>
    </head>
    <body>
      <h1>Jakarta Traffic Analysis Report</h1>
      <p>Segment: ${escapeHtml(latestStudyPayload.road_name)} | Snapshot: ${escapeHtml(latestSnapshotPayload.snapshot_time)}</p>
      <div class="meta">
        <div class="card"><strong>Direction:</strong> ${escapeHtml(latestStudyPayload.direction)}<br><strong>Target:</strong> ${escapeHtml(latestStudyPayload.target)}</div>
        <div class="card"><strong>Model:</strong> ARIMA(${escapeHtml((latestStudyPayload.order || []).join(','))})<br><strong>MAPE:</strong> ${escapeHtml(fmtNumber(latestStudyPayload.metrics?.mape, 2))}%</div>
      </div>
      <h2>Active Alerts</h2>${alerts || '<p>No alerts.</p>'}
      <h2>Top Congested Roads</h2>
      <table><tr><th>Road</th><th>Status</th><th>Score</th><th>VOL</th><th>Speed</th></tr>${sRows.map(r => `<tr><td>${escapeHtml(r.road_name)}</td><td>${escapeHtml(r.status)}</td><td>${fmtNumber(r.congestion_score,1)}</td><td>${fmtNumber(r.vol_smp,1)}</td><td>${fmtNumber(r.avg_speed,1)} km/h</td></tr>`).join('')}</table>
      <h2>Holdout Test Data</h2>
      <table><tr><th>Time</th><th>Actual</th><th>Predicted</th></tr>${hRows.map(r => `<tr><td>${escapeHtml(r.datetime)}</td><td>${fmtNumber(r.actual,1)}</td><td>${fmtNumber(r.predicted,1)}</td></tr>`).join('')}</table>
      <h2>Forecast</h2>
      <table><tr><th>Time</th><th>Forecast</th><th>Lower CI</th><th>Upper CI</th></tr>${fRows.map(r => `<tr><td>${escapeHtml(r.datetime)}</td><td>${fmtNumber(r.forecast,1)}</td><td>${fmtNumber(r.ci_lower,1)}</td><td>${fmtNumber(r.ci_upper,1)}</td></tr>`).join('')}</table>
    </body></html>
  `);
  win.document.close();
  setTimeout(() => { win.focus(); win.print(); }, 250);
}

// ═══════════════════════════════════════════════════════════════
// SECTION 12: API LOADING FUNCTIONS
// ═══════════════════════════════════════════════════════════════
async function loadRoads() {
  const p = await fetchJson(`${API_BASE}/v1/roads`);
  els.road.innerHTML = p.roads.map(r => `<option value="${r}">${r}</option>`).join('');
  if (p.roads.includes('Antasari')) els.road.value = 'Antasari';
}

async function loadSnapshot() {
  const dir = els.direction.value, src = els.snapshotSource.value, prov = els.snapshotProvider.value, at = els.snapshotAt.value;
  const p = new URLSearchParams({ direction: dir, source: src });
  if (prov) p.set('provider', prov);
  if (src === 'RESEARCH' && at) p.set('at', at);
  
  const payload = await fetchJson(`${API_BASE}/v1/snapshot/compact?${p.toString()}`);
  latestSnapshotPayload = payload;
  
  const sc = payload.summary.status_counts || {};
  els.summaryGrid.innerHTML = [
    ["Snapshot", payload.snapshot_time, `${payload.direction} / ${payload.source}`],
    ["Mapped Roads", payload.summary.mapped_roads, `${payload.summary.total_roads} total`],
    ["Total Vehicles", fmtNumber(payload.summary.total_vehicle, 0), "all segments combined"],
    ["Mean Speed", `${fmtNumber(payload.summary.mean_speed, 1)} km/h`, "citywide avg"],
    ["Lancar", sc.Lancar ?? 0, "clear traffic"],
    ["Padat", sc.Padat ?? 0, "heavy traffic"],
    ["Macet", sc.Macet ?? 0, "congested"]
  ].map(([l, v, n]) => `<div class="kpi-card"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-note">${n}</div></div>`).join('');

  els.snapshotMeta.textContent = `${payload.summary.top_congestion.road_name} | Max Score: ${fmtNumber(payload.summary.top_congestion.congestion_score, 1)}`;
  els.snapshotBody.innerHTML = payload.rows.slice(0, 12).map(r => `<tr><td><strong>${r.road_name}</strong><div class="mini">${r.snapshot_provider || r.provider_name || payload.provider || payload.source}</div></td><td><span class="status ${r.status}">${r.status}</span></td><td>${fmtNumber(r.congestion_score, 1)}</td><td>${fmtNumber(r.vol_smp, 1)}</td><td>${fmtNumber(r.avg_speed, 1)} km/h</td></tr>`).join('');
  
  renderRoadAlerts();
}

function loadMap() {
  const p = new URLSearchParams({ direction: els.direction.value, source: els.snapshotSource.value, view: els.mapView.value, focus_road: els.road.value, live_provider: els.liveProvider.value, include_incidents: els.mapIncidents.value });
  if (els.snapshotProvider.value) p.set('provider', els.snapshotProvider.value);
  if (els.snapshotSource.value === 'RESEARCH' && els.snapshotAt.value) p.set('at', els.snapshotAt.value);
  
  els.mapMeta.textContent = `${els.road.value} | ${els.mapView.value === 'FOCUS' ? 'Focused Area' : 'Citywide'}`;
  els.mapNote.textContent = els.mapView.value === 'FOCUS' ? 'Focus mode locks viewport to selected segment.' : 'Citywide mode displays all available segments.';
  els.roadMapFrame.src = `${API_BASE}/client/map?${p.toString()}`;
}

async function loadStudy() {
  const p = await fetchJson(`${API_BASE}/v1/road/${encodeURIComponent(els.road.value)}/study/compact?direction=${encodeURIComponent(els.direction.value)}&target=${encodeURIComponent(els.target.value)}&history_limit=${els.historyLimit.value}&horizon=${els.horizon.value}`);
  latestStudyPayload = p;
  
  els.studyMeta.textContent = `${p.road_name} | ${p.direction} | Target: ${p.target}`;
  els.latestActual.textContent = `Latest actual ${p.latest_actual.datetime}: ${fmtNumber(p.latest_actual.actual, 1)}`;
  
  els.studyMetrics.innerHTML = [
    ["Model Order", `(${p.order.join(',')})`, "ARIMA (p,d,q)"],
    ["AIC", fmtNumber(p.aic, 2), "model selection criterion"],
    ["Train Size", fmtNumber(p.train_size, 0), "80% of data"],
    ["Test Size", fmtNumber(p.test_size, 0), "20% holdout"],
    ["RMSE", fmtNumber(p.metrics.rmse, 2), "root mean squared error"],
    ["MAE", fmtNumber(p.metrics.mae, 2), "mean absolute error"],
    ["MSE", fmtNumber(p.metrics.mse, 2), "mean squared error"],
    ["MAPE", `${fmtNumber(p.metrics.mape, 2)}%`, `${p.forecast_summary.horizon}h horizon`]
  ].map(([l, v, n]) => `<div class="kpi-card"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-note">${n}</div></div>`).join('');

  const adfPVal = p.diagnostics.adf_pvalue;
  const ljungBoxPVal = p.diagnostics.ljungbox_pvalue;
  
  const adfBadge = adfPVal <= 0.05 ? '<span class="status Lancar">Stationary</span>' : '<span class="status Macet">Non-Stationary</span>';
  const ljungBoxBadge = ljungBoxPVal > 0.05 ? '<span class="status Lancar">White Noise</span>' : '<span class="status Padat">Autocorrelated</span>';

  els.studyDiagnostics.innerHTML = `
    <div class="kpi-card">
      <div class="card-header" style="margin-bottom:0.25rem;">
        <div class="kpi-label">ADF Stationarity Test</div>
        ${adfBadge}
      </div>
      <div class="kpi-value">p = ${fmtNumber(adfPVal, 4)}</div>
      <div class="kpi-note">Required p &le; 0.05 for valid ARIMA.</div>
    </div>
    <div class="kpi-card">
      <div class="card-header" style="margin-bottom:0.25rem;">
        <div class="kpi-label">Ljung-Box Test</div>
        ${ljungBoxBadge}
      </div>
      <div class="kpi-value">p = ${fmtNumber(ljungBoxPVal, 4)}</div>
      <div class="kpi-note">Required p &gt; 0.05 for white noise residuals.</div>
    </div>
  `;

  els.forecastList.innerHTML = p.forecast.map(r => `<div class="forecast-row"><div><strong>${r.datetime}</strong><div class="mini">CI ${fmtNumber(r.ci_lower, 1)} – ${fmtNumber(r.ci_upper, 1)}</div></div><div><strong>${fmtNumber(r.forecast, 1)}</strong></div></div>`).join('');
  
  renderHoldoutChart(Array.isArray(p.holdout_tail) ? p.holdout_tail : []);
  renderRoadAlerts();
}

async function loadEda() {
  const p = await fetchJson(`${API_BASE}/v1/eda/compact?road_name=${encodeURIComponent(els.road.value)}&direction=${encodeURIComponent(els.direction.value)}&target=${encodeURIComponent(els.target.value)}&city_limit=72`);
  latestEdaPayload = p;
  
  els.edaMetrics.innerHTML = [
    ["Dataset", fmtNumber(p.dataset.rows, 0), `${fmtNumber(p.dataset.roads, 0)} segments`],
    ["Selected", fmtNumber(p.selected_series.points, 0), `${p.selected_series.road_name}`],
    ["Target", p.selected_series.target, "analysis target"],
    ["Notes", p.notes.length ? p.notes[0] : "Ready", "data status"]
  ].map(([l, v, n]) => `<div class="kpi-card"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-note">${n}</div></div>`).join('');

  els.edaQualityBody.innerHTML = p.quality_metrics.map(r => `<tr><td><strong>${r.metric}</strong></td><td>${r.value}</td></tr>`).join('');
  
  const a = ["vehicle_total", "vol_smp", "avg_speed"];
  const l = new Map(p.correlation.map(c => [`${c.y}|${c.x}`, c.value]));
  els.edaCorrelationBody.innerHTML = a.map(y => `<tr><td><strong>${y}</strong></td>${a.map(x => `<td>${fmtNumber(l.get(`${y}|${x}`), 2)}</td>`).join('')}</tr>`).join('');
  
  els.edaTrendBody.innerHTML = p.citywide_trend.slice(-8).reverse().map(r => `<tr><td><strong>${r.datetime || '-'}</strong></td><td>${fmtNumber(r.vehicle_total, 0)}</td><td>${fmtNumber(r.vol_smp, 1)}</td><td>${fmtNumber(r.avg_speed, 1)} km/h</td></tr>`).join('');
  els.edaHourlyBody.innerHTML = p.hourly_distribution.map(r => `<tr><td><strong>${String(r.hour).padStart(2, '0')}:00</strong></td><td>${fmtNumber(r.median, 1)}</td><td>${fmtNumber(r.mean, 1)}</td><td>${fmtRange(r.min, r.max, 1)}</td></tr>`).join('');
  
  // Descriptive Statistics
  if (p.descriptive_stats && els.edaDescriptiveBody) {
    els.edaDescriptiveBody.innerHTML = p.descriptive_stats.map(r => `<tr><td><strong>${r.metric}</strong></td><td>${fmtNumber(r.count, 0)}</td><td>${fmtNumber(r.mean, 2)}</td><td>${fmtNumber(r.std, 2)}</td><td>${fmtNumber(r.min, 2)}</td><td>${fmtNumber(r.q25, 2)}</td><td>${fmtNumber(r.median, 2)}</td><td>${fmtNumber(r.q75, 2)}</td><td>${fmtNumber(r.max, 2)}</td></tr>`).join('');
  }
  
  renderFindings(buildTopFindings(p));
  renderTrendSparkline(p.citywide_trend.slice(-24));
  renderWeekdayHourHeatmap(p.weekday_hour);
}

async function loadRanking() {
  const p = await fetchJson(`${API_BASE}/v1/exports/ranking/latest?direction=${encodeURIComponent(els.direction.value)}&target=${encodeURIComponent(els.target.value)}`);
  const rows = p.rows && p.rows.length ? p.rows : (p.top_5 || []);
  els.rankingExportStatus.textContent = `Generated ${p.generated_at} | ${p.valid_models} valid models | ${p.error_count} errors | Showing ${rows.length} roads`;
  els.rankingBody.innerHTML = rows.map(r => {
    const adfOk = r.adf_pvalue != null && r.adf_pvalue <= 0.05;
    const lbOk = r.ljungbox_pvalue != null && r.ljungbox_pvalue > 0.05;
    const adfBadge = r.adf_pvalue != null ? `<span class="status ${adfOk ? 'Lancar' : 'Macet'}">${fmtNumber(r.adf_pvalue, 4)}</span>` : '-';
    const lbBadge = r.ljungbox_pvalue != null ? `<span class="status ${lbOk ? 'Lancar' : 'Padat'}">${fmtNumber(r.ljungbox_pvalue, 4)}</span>` : '-';
    return `<tr><td>${r.composite_rank ?? '-'}</td><td><strong>${r.road_name}</strong><div class="mini">${r.direction}</div></td><td>${r.order_text ?? '-'}</td><td>${fmtNumber(r.rmse, 2)}</td><td>${fmtNumber(r.mae, 2)}</td><td>${fmtNumber(r.mse, 2)}</td><td>${fmtNumber(r.mape, 2)}%</td><td>${adfBadge}</td><td>${lbBadge}</td><td>${r.forecast_quality ?? '-'}</td></tr>`;
  }).join('');
}

async function generateRankingExport() {
  const btn = els.generateRankingExportBtn;
  const origHTML = btn.innerHTML;
  btn.disabled = true;
  btn.textContent = 'Generating\u2026 Please wait';
  els.rankingExportStatus.textContent = "Generating batch export... This may take a few minutes.";
  try {
    const p = await fetchJson(`${API_BASE}/v1/exports/ranking/generate?direction=${encodeURIComponent(els.direction.value)}&target=${encodeURIComponent(els.target.value)}`);
    els.rankingExportStatus.textContent = `Generated ${p.generated_at} | ${p.rows} segments | ${p.valid_models} valid models`;
    showToast('Ranking batch generated successfully.', 'success');
    await loadRanking();
  } catch (e) {
    showToast(e.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = origHTML;
  }
}

async function downloadRankingExportFile(kind, fallback) {
  await downloadFile(`${API_BASE}/v1/exports/ranking/latest/file?direction=${encodeURIComponent(els.direction.value)}&target=${encodeURIComponent(els.target.value)}&kind=${encodeURIComponent(kind)}`, fallback);
}

async function loadLiveOverlay() {
  if (els.liveProvider.value === 'OFF') {
    latestLivePayload = { provider: 'OFF', road_matches: [] };
    els.liveMetrics.innerHTML = `<div class="kpi-card"><div class="kpi-label">Provider</div><div class="kpi-value">OFF</div><div class="kpi-note">live overlay disabled</div></div>`;
    els.liveBody.innerHTML = `<tr><td colspan="5" class="table-empty">Live overlay is disabled.</td></tr>`;
    renderRoadAlerts();
    return;
  }
  
  const p = await fetchJson(`${API_BASE}/v1/live/overlay?provider=${encodeURIComponent(els.liveProvider.value)}&include_incidents=true`);
  latestLivePayload = p;
  
  if (!p.available) {
    els.liveMetrics.innerHTML = `<div class="kpi-card"><div class="kpi-label">Provider</div><div class="kpi-value">${p.provider}</div><div class="kpi-note">${p.error || 'unavailable'}</div></div>`;
    els.liveBody.innerHTML = `<tr><td colspan="5" class="table-empty">${p.error || 'Live overlay unavailable.'}</td></tr>`;
    renderRoadAlerts();
    return;
  }

  els.liveMetrics.innerHTML = [
    ["Provider", p.provider, p.fetched_at || "-"],
    ["Flow Items", p.meta?.flow_count ?? p.flow_items.length, p.meta?.mode || "-"],
    ["Incidents", p.meta?.incident_count ?? p.incident_items.length, "external"],
    ["Matched Roads", p.road_matches.length, "hybrid"]
  ].map(([l, v, n]) => `<div class="kpi-card"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-note">${n}</div></div>`).join('');

  els.liveBody.innerHTML = p.road_matches.slice(0, 10).map(r => `<tr><td><strong>${r.matched_road_name ?? '-'}</strong><div class="mini">${r.provider_name ?? '-'}</div></td><td>${r.provider ?? '-'}</td><td>${fmtNumber(r.live_speed, 1)} km/h</td><td>${fmtNumber(r.live_score, 1)}</td><td>${r.live_status ?? '-'}</td></tr>`).join('') || `<tr><td colspan="5" class="table-empty">No road matches.</td></tr>`;
  renderRoadAlerts();
}

async function loadSchedulerMonitor() {
  const p = await fetchJson(`${API_BASE}/v1/live/history/monitor?provider=${encodeURIComponent(els.snapshotProvider.value || 'ALL')}&hours=24&recent_limit=6&tail_lines=8`);
  latestSchedulerMonitorPayload = p;
  const t = p.task || {};
  
  els.schedulerLogMeta.textContent = p.log_path || "tail log collector";
  
  els.schedulerMetrics.innerHTML = [
    ["Task State", t.state || (t.exists ? "-" : "Missing"), t.exists ? (t.repetition_interval || "registered") : "unregistered"],
    ["Next Run", t.next_run_time || "-", t.exists ? "scheduled" : "-"],
    ["Last Run", t.last_run_time || "-", t.last_task_result != null ? `result: ${t.last_task_result}` : "-"],
    ["Snapshots 24h", p.history_summary?.snapshots_last_window ?? 0, `${p.history_summary?.total_snapshots ?? 0} total`]
  ].map(([l, v, n]) => `<div class="kpi-card"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-note">${n}</div></div>`).join('');

  const r = Array.isArray(p.recent_snapshots) ? p.recent_snapshots : [];
  els.schedulerSnapshotBody.innerHTML = r.map(x => `<tr><td><strong>#${x.snapshot_id ?? '-'}</strong></td><td>${x.fetched_at ?? '-'}</td><td>${x.provider ?? '-'}</td><td>${x.road_match_count ?? '-'}</td><td>${x.error_text ?? '-'}</td></tr>`).join('') || `<tr><td colspan="5" class="table-empty">No recent snapshots.</td></tr>`;
  
  const tail = Array.isArray(p.log_tail) ? p.log_tail : [];
  els.schedulerLogTail.textContent = tail.length ? tail.join('\n') : "No log data.";
}

function syncSnapshotAtState() {
  const isRes = els.snapshotSource.value === 'RESEARCH';
  els.snapshotAt.disabled = !isRes;
}

// ═══════════════════════════════════════════════════════════════
// SECTION 13: REFRESH ORCHESTRATION
// ═══════════════════════════════════════════════════════════════
async function refreshAll(withRanking = false) {
  try {
    syncSnapshotAtState();
    
    // Map loads via iframe, doesn't need await. Start it immediately.
    loadMap();
    
    // Fetch everything in parallel
    const results = await Promise.allSettled([
      loadSnapshot(), loadStudy(), loadEda(), loadLiveOverlay(), loadSchedulerMonitor(),
      withRanking ? loadRanking() : Promise.resolve()
    ]);
    
    results.forEach(res => {
      if (res.status === 'rejected') showToast(res.reason.message || String(res.reason), 'error');
    });
    
    updateLastUpdated();
  } catch (err) {
    showToast(err.message || String(err), 'error');
  }
}

// ═══════════════════════════════════════════════════════════════
// SECTION 14: EVENT LISTENERS
// ═══════════════════════════════════════════════════════════════
els.refreshBtn.addEventListener('click', async () => {
  const origHTML = els.refreshBtn.innerHTML;
  els.refreshBtn.disabled = true;
  els.refreshBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" class="spin-icon"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg> Loading…`;
  try { await refreshAll(false); } finally {
    els.refreshBtn.disabled = false;
    els.refreshBtn.innerHTML = origHTML;
  }
});
els.rankingBtn.addEventListener('click', async () => { try { await loadRanking(); } catch (e) { showToast(e.message, 'error'); } });
els.themeToggle.addEventListener('click', toggleTheme);

els.advancedToggle.addEventListener('click', () => {
  const isHidden = els.controlsAdvanced.style.display === 'none';
  els.controlsAdvanced.style.display = isHidden ? 'grid' : 'none';
  els.advancedToggle.innerHTML = isHidden ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 15l-6-6-6 6"/></svg> Hide` : `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg> Advanced`;
});

els.thresholdToggle.addEventListener('click', () => {
  els.thresholdPanel.style.display = els.thresholdPanel.style.display === 'none' ? 'block' : 'none';
});

els.applyThresholdsBtn.addEventListener('click', applyThresholdsFromInputs);
els.resetThresholdsBtn.addEventListener('click', resetAlertThresholds);

els.downloadTrendSvgBtn.addEventListener('click', downloadTrendSvg);
els.downloadHeatmapPngBtn.addEventListener('click', downloadHeatmapPng);
els.downloadSnapshotCsvBtn.addEventListener('click', () => triggerCsvDownload(`snapshot-${slugify(els.snapshotSource.value)}-${slugify(els.direction.value)}.csv`, buildSnapshotCsvRows()));
els.downloadStudyCsvBtn.addEventListener('click', () => triggerCsvDownload(`study-${slugify(els.road.value)}-${slugify(els.direction.value)}-${slugify(els.target.value)}.csv`, buildStudyCsvRows()));
els.printAnalysisPdfBtn.addEventListener('click', printAnalysisPdf);

els.generateRankingExportBtn.addEventListener('click', async () => { try { await generateRankingExport(); } catch (e) { showToast(e.message, 'error'); } });
els.downloadRankingCsvBtn.addEventListener('click', async () => { try { await downloadRankingExportFile('csv', `rankings-${slugify(els.direction.value)}-${slugify(els.target.value)}.csv`); } catch (e) { showToast(e.message, 'error'); } });
els.downloadRankingTopCsvBtn.addEventListener('click', async () => { try { await downloadRankingExportFile('top_csv', `top-rankings-${slugify(els.direction.value)}-${slugify(els.target.value)}.csv`); } catch (e) { showToast(e.message, 'error'); } });
els.downloadRankingSummaryBtn.addEventListener('click', async () => { try { await downloadRankingExportFile('summary_md', `summary-${slugify(els.direction.value)}-${slugify(els.target.value)}.md`); } catch (e) { showToast(e.message, 'error'); } });

els.refreshSchedulerBtn.addEventListener('click', async () => { try { await loadSchedulerMonitor(); } catch (e) { showToast(e.message, 'error'); } });

// Change triggers
['direction', 'snapshotSource', 'snapshotProvider', 'snapshotAt', 'road', 'target'].forEach(id => {
  els[id].addEventListener('change', () => refreshAll(false));
});

els.liveProvider.addEventListener('change', async () => {
  try { loadMap(); await loadLiveOverlay(); } catch (e) { showToast(e.message, 'error'); }
});

['historyLimit', 'horizon'].forEach(id => {
  els[id].addEventListener('change', async () => { try { await loadStudy(); } catch (e) { showToast(e.message, 'error'); } });
});

['mapView', 'mapIncidents'].forEach(id => {
  els[id].addEventListener('change', loadMap);
});

// ═══════════════════════════════════════════════════════════════
// SECTION 15: INITIALIZATION
// ═══════════════════════════════════════════════════════════════
(async function init() {
  try {
    initTheme();
    initTabs();
    loadAlertThresholds();
    await loadRoads();
    await refreshAll(false);
  } catch (error) {
    showToast(`Initialization error: ${error.message}`, 'error');
  }
})();
