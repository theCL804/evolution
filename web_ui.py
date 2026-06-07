import json
import sqlite3
import datetime
import config
from flask import Flask, jsonify, request

app = Flask(__name__)

# columns exposed to the frontend for axis selection
VORAK_SNAPSHOT_COLS = {
    "generation":        "Generation",
    "population":        "Population",
    "mean_speed":        "Mean Speed",
    "mean_size":         "Mean Size",
    "mean_aggression":   "Mean Aggression",
    "mean_vision":       "Mean Vision",
    "mean_age_at_death": "Mean Age at Death",
    "deaths_starvation": "Deaths: Starvation",
    "deaths_senescence": "Deaths: Senescence",
}

SNAPSHOT_COLS = {
    "generation":        "Generation",
    "population":        "Population",
    "food_count":        "Food Count",
    "mean_speed":        "Mean Speed",
    "mean_size":         "Mean Size",
    "mean_aggression":   "Mean Aggression",
    "mean_vision":       "Mean Vision",
    "mean_fat":          "Mean Fat",
    "mean_age_at_death": "Mean Age at Death",
    "deaths_starvation": "Deaths: Starvation",
    "deaths_combat":     "Deaths: Combat",
    "deaths_senescence": "Deaths: Senescence",
    "deaths_predation":  "Deaths: Predation",
}


def db():
    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


# ------------------------------------------------------------------ #
# API

@app.route("/api/runs")
def api_runs():
    with db() as conn:
        rows = conn.execute(
            "SELECT run_id, started_at FROM runs ORDER BY run_id DESC"
        ).fetchall()
    return jsonify([
        {
            "run_id": r["run_id"],
            "label": f"Run {r['run_id']} — {datetime.datetime.fromtimestamp(r['started_at']).strftime('%Y-%m-%d %H:%M')}",
        }
        for r in rows
    ])


@app.route("/api/run/<int:run_id>/snapshots")
def api_snapshots(run_id):
    # validate requested columns against whitelist
    requested = request.args.get("cols", ",".join(SNAPSHOT_COLS.keys()))
    cols = [c.strip() for c in requested.split(",") if c.strip() in SNAPSHOT_COLS]
    if not cols:
        return jsonify({"error": "no valid columns"}), 400

    with db() as conn:
        rows = conn.execute(
            f"SELECT {','.join(cols)} FROM generation_snapshots WHERE run_id=? ORDER BY generation",
            (run_id,),
        ).fetchall()

    return jsonify({
        "columns": cols,
        "labels":  {c: SNAPSHOT_COLS[c] for c in cols},
        "rows":    [list(r) for r in rows],
    })


@app.route("/api/run/<int:run_id>/vorak_snapshots")
def api_vorak_snapshots(run_id):
    requested = request.args.get("cols", ",".join(VORAK_SNAPSHOT_COLS.keys()))
    cols = [c.strip() for c in requested.split(",") if c.strip() in VORAK_SNAPSHOT_COLS]
    if not cols:
        return jsonify({"error": "no valid columns"}), 400
    with db() as conn:
        rows = conn.execute(
            f"SELECT {','.join(cols)} FROM vorak_snapshots WHERE run_id=? ORDER BY generation",
            (run_id,),
        ).fetchall()
    return jsonify({
        "columns": cols,
        "labels":  {c: VORAK_SNAPSHOT_COLS[c] for c in cols},
        "rows":    [list(r) for r in rows],
    })


@app.route("/api/run/<int:run_id>/info")
def api_run_info(run_id):
    with db() as conn:
        run = conn.execute(
            "SELECT started_at, config FROM runs WHERE run_id=?", (run_id,)
        ).fetchone()
        snap_count = conn.execute(
            "SELECT COUNT(*), MAX(generation), MAX(population) FROM generation_snapshots WHERE run_id=?",
            (run_id,),
        ).fetchone()
    if not run:
        return jsonify({"error": "not found"}), 404

    cfg = json.loads(run["config"]) if run["config"] else {}
    return jsonify({
        "run_id":     run_id,
        "started_at": datetime.datetime.fromtimestamp(run["started_at"]).strftime("%Y-%m-%d %H:%M:%S"),
        "snapshots":  snap_count[0],
        "max_gen":    snap_count[1],
        "max_pop":    snap_count[2],
        "config":     cfg,
    })


# ------------------------------------------------------------------ #
# UI

@app.route("/")
def index():
    return _HTML


_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Evolution Sim — Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0f0f14; color: #ccc; font-family: monospace; font-size: 13px; }

  header {
    display: flex; align-items: center; gap: 12px;
    padding: 10px 16px;
    background: #17171f; border-bottom: 1px solid #2a2a3a;
  }
  header h1 { font-size: 15px; color: #eee; letter-spacing: 1px; }
  header .spacer { flex: 1; }

  select, button {
    background: #25253a; color: #ccc; border: 1px solid #3a3a55;
    border-radius: 4px; padding: 5px 10px; font-family: monospace; font-size: 12px;
    cursor: pointer;
  }
  select:focus, button:hover { outline: none; border-color: #6060aa; }
  button.primary { background: #2a4a2a; border-color: #4a7a4a; color: #9de89d; }
  button.primary:hover { background: #335533; }

  .label { color: #777; font-size: 11px; }

  #view-giblits, #view-voraks {
    height: calc(100vh - 48px);
    overflow: hidden;
  }
  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: 1fr 1fr;
    gap: 1px;
    background: #1e1e2a;
    padding: 1px;
    height: 100%;
  }
  .panel {
    background: #13131a;
    display: flex; flex-direction: column;
    min-height: 0; overflow: hidden;
  }
  .panel-header {
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
    padding: 8px 12px; border-bottom: 1px solid #1e1e2a;
    flex-shrink: 0;
  }
  .panel-header h2 { font-size: 12px; color: #aaa; letter-spacing: 0.5px; }
  .chart { flex: 1; min-height: 0; }

  .toggle-btn {
    padding: 2px 8px; font-size: 11px; border-radius: 3px;
    border: 1px solid #333; background: #1a1a28; color: #888;
  }
  .toggle-btn.active { color: #fff; }
  .toggle-btn[data-trait="speed"].active       { border-color: #4FC3F7; color: #4FC3F7; background: #0d2030; }
  .toggle-btn[data-trait="size"].active        { border-color: #81C784; color: #81C784; background: #0d2010; }
  .toggle-btn[data-trait="aggression"].active  { border-color: #E57373; color: #E57373; background: #2a0d0d; }
  .toggle-btn[data-trait="vision"].active      { border-color: #FFD54F; color: #FFD54F; background: #2a2000; }
  .toggle-btn[data-trait="fat"].active         { border-color: #CE93D8; color: #CE93D8; background: #1a0d20; }

  .tab-bar { display: flex; gap: 2px; margin-right: 12px; }
  .tab {
    background: #1a1a28; color: #555; border: 1px solid #2a2a3a;
    border-radius: 4px 4px 0 0; padding: 5px 16px;
    font-family: monospace; font-size: 12px; cursor: pointer; letter-spacing: 1px;
  }
  .tab.active { background: #25253a; color: #ccc; border-color: #6060aa; border-bottom-color: #0f0f14; }
  .tab:hover:not(.active) { color: #888; }

  #run-info {
    padding: 12px 16px; font-size: 11px; color: #666; line-height: 1.8;
    overflow-y: auto;
  }
  #run-info strong { color: #aaa; }
  #run-info table { width: 100%; border-collapse: collapse; margin-top: 8px; }
  #run-info td { padding: 2px 8px; border-bottom: 1px solid #1e1e2a; }
  #run-info td:first-child { color: #666; }
  #run-info td:last-child { color: #aaa; text-align: right; }

  .axis-row { display: flex; align-items: center; gap: 6px; font-size: 11px; color: #777; }
</style>
</head>
<body>

<header>
  <h1>EVOLUTION SIM</h1>
  <div class="tab-bar">
    <button class="tab active" id="tab-giblits" onclick="switchTab('giblits')">GIBLITS</button>
    <button class="tab"        id="tab-voraks"  onclick="switchTab('voraks')">VORAKS</button>
  </div>
  <span class="label">Run:</span>
  <select id="run-select" onchange="loadRun(this.value)"></select>
  <button class="primary" onclick="refresh()">⟳ Refresh</button>
  <label style="display:flex;align-items:center;gap:5px;color:#666;font-size:11px;">
    <input type="checkbox" id="auto-refresh" onchange="toggleAutoRefresh(this.checked)"> auto
    <select id="refresh-interval" onchange="toggleAutoRefresh(document.getElementById('auto-refresh').checked)" style="padding:2px 6px;">
      <option value="2000">2s</option>
      <option value="5000">5s</option>
      <option value="10000" selected>10s</option>
      <option value="30000">30s</option>
      <option value="60000">60s</option>
    </select>
  </label>
  <div class="spacer"></div>
  <span id="status" style="color:#555;font-size:11px;"></span>
</header>

<div id="view-giblits">
<div class="grid">

  <!-- Traits over time -->
  <div class="panel">
    <div class="panel-header">
      <h2>TRAIT TRENDS</h2>
      <button class="toggle-btn active" data-trait="speed"      onclick="toggleTrait(this)">speed</button>
      <button class="toggle-btn active" data-trait="size"       onclick="toggleTrait(this)">size</button>
      <button class="toggle-btn active" data-trait="aggression" onclick="toggleTrait(this)">aggression</button>
      <button class="toggle-btn active" data-trait="vision"     onclick="toggleTrait(this)">vision</button>
      <button class="toggle-btn active" data-trait="fat"        onclick="toggleTrait(this)">fat</button>
    </div>
    <div class="chart" id="chart-traits"></div>
  </div>

  <!-- Population -->
  <div class="panel">
    <div class="panel-header">
      <h2>POPULATION</h2>
    </div>
    <div class="chart" id="chart-pop"></div>
  </div>

  <!-- Custom plot -->
  <div class="panel">
    <div class="panel-header">
      <h2>CUSTOM PLOT</h2>
      <div class="axis-row">
        X: <select id="x-col" onchange="drawCustom()"></select>
        Y: <select id="y-col" onchange="drawCustom()"></select>
      </div>
    </div>
    <div class="chart" id="chart-custom"></div>
  </div>

  <!-- Cause of death -->
  <div class="panel">
    <div class="panel-header"><h2>CAUSE OF DEATH</h2></div>
    <div class="chart" id="chart-deaths"></div>
  </div>

</div>
</div>

<!-- ── Vorak view ─────────────────────────────────────────────────────── -->
<div id="view-voraks" style="display:none">
<div class="grid">

  <!-- Vorak trait trends -->
  <div class="panel">
    <div class="panel-header">
      <h2>VORAK TRAIT TRENDS</h2>
      <button class="toggle-btn active" data-vtrait="speed"      onclick="toggleVorakTrait(this)">speed</button>
      <button class="toggle-btn active" data-vtrait="size"       onclick="toggleVorakTrait(this)">size</button>
      <button class="toggle-btn active" data-vtrait="aggression" onclick="toggleVorakTrait(this)">aggression</button>
      <button class="toggle-btn active" data-vtrait="vision"     onclick="toggleVorakTrait(this)">vision</button>
    </div>
    <div class="chart" id="chart-vorak-traits"></div>
  </div>

  <!-- Vorak population -->
  <div class="panel">
    <div class="panel-header"><h2>VORAK POPULATION</h2></div>
    <div class="chart" id="chart-vorak-pop"></div>
  </div>

  <!-- Vorak age at death -->
  <div class="panel">
    <div class="panel-header"><h2>VORAK MEAN AGE AT DEATH</h2></div>
    <div class="chart" id="chart-vorak-age"></div>
  </div>

  <!-- Vorak cause of death -->
  <div class="panel">
    <div class="panel-header"><h2>VORAK CAUSE OF DEATH</h2></div>
    <div class="chart" id="chart-vorak-deaths"></div>
  </div>

</div>
</div>

<script>
const TRAIT_COLORS = {
  speed:      '#4FC3F7',
  size:       '#81C784',
  aggression: '#E57373',
  vision:     '#FFD54F',
  fat:        '#CE93D8',
};
const PLOTLY_BASE = {
  paper_bgcolor: '#13131a', plot_bgcolor: '#13131a',
  font: { color: '#888', family: 'monospace', size: 11 },
  margin: { l: 48, r: 16, t: 16, b: 36 },
  xaxis: { gridcolor: '#1e1e2a', zerolinecolor: '#2a2a3a' },
  yaxis: { gridcolor: '#1e1e2a', zerolinecolor: '#2a2a3a' },
  legend: { bgcolor: '#0d0d14', bordercolor: '#2a2a3a', borderwidth: 1 },
};

let currentRunId   = null;
let snapshotData   = null;
let vorakData      = null;
let autoRefreshTimer = null;
let activeTab      = 'giblits';
let activeTraits      = new Set(['speed','size','aggression','vision','fat']);
let activeVorakTraits = new Set(['speed','size','aggression','vision']);

const VORAK_COLS = {
  generation:        'Generation',
  population:        'Population',
  mean_speed:        'Mean Speed',
  mean_size:         'Mean Size',
  mean_aggression:   'Mean Aggression',
  mean_vision:       'Mean Vision',
  mean_age_at_death: 'Mean Age at Death',
  deaths_starvation: 'Deaths: Starvation',
  deaths_senescence: 'Deaths: Senescence',
};

const COLS = {
  generation:        'Generation',
  population:        'Population',
  food_count:        'Food Count',
  mean_speed:        'Mean Speed',
  mean_size:         'Mean Size',
  mean_aggression:   'Mean Aggression',
  mean_vision:       'Mean Vision',
  mean_fat:          'Mean Fat',
  mean_age_at_death: 'Mean Age at Death',
  deaths_starvation: 'Deaths: Starvation',
  deaths_combat:     'Deaths: Combat',
  deaths_senescence: 'Deaths: Senescence',
  deaths_predation:  'Deaths: Predation',
};

async function init() {
  // populate axis selectors
  const xSel = document.getElementById('x-col');
  const ySel = document.getElementById('y-col');
  Object.entries(COLS).forEach(([k, v]) => {
    xSel.insertAdjacentHTML('beforeend', `<option value="${k}">${v}</option>`);
    ySel.insertAdjacentHTML('beforeend', `<option value="${k}">${v}</option>`);
  });
  xSel.value = 'generation';
  ySel.value = 'population';

  await loadRuns();
}

async function loadRuns() {
  const res = await fetch('/api/runs');
  const runs = await res.json();
  const sel = document.getElementById('run-select');
  sel.innerHTML = '';
  runs.forEach((r, i) => {
    sel.insertAdjacentHTML('beforeend', `<option value="${r.run_id}">${r.label}</option>`);
  });
  if (runs.length) loadRun(runs[0].run_id);
}

async function loadRun(runId) {
  currentRunId = parseInt(runId);
  document.getElementById('run-select').value = runId;
  setStatus('loading…');
  await Promise.all([fetchSnapshots(), fetchVorakSnapshots()]);
  setStatus('');
}

async function fetchSnapshots() {
  const cols = 'generation,population,food_count,mean_speed,mean_size,mean_aggression,mean_vision,mean_fat,mean_age_at_death,deaths_starvation,deaths_combat,deaths_senescence,deaths_predation';
  const res = await fetch(`/api/run/${currentRunId}/snapshots?cols=${cols}`);
  snapshotData = await res.json();
  drawTraits(); drawPop(); drawCustom(); drawDeaths();
}

async function fetchVorakSnapshots() {
  const cols = 'generation,population,mean_speed,mean_size,mean_aggression,mean_vision,mean_age_at_death,deaths_starvation,deaths_senescence';
  const res = await fetch(`/api/run/${currentRunId}/vorak_snapshots?cols=${cols}`);
  vorakData = await res.json();
  drawVorakTraits(); drawVorakPop(); drawVorakAge(); drawVorakDeaths();
}

function drawDeaths() {
  if (!snapshotData) return;
  const sum = key => col(key).reduce((a, b) => a + b, 0);
  Plotly.react('chart-deaths', [{
    x: ['Starvation', 'Senescence', 'Predation'],
    y: [sum('deaths_starvation'), sum('deaths_senescence'), sum('deaths_predation')],
    type: 'bar',
    marker: { color: ['#FF8A65', '#90A4AE', '#EF5350'] },
  }], {
    ...PLOTLY_BASE,
    xaxis: { ...PLOTLY_BASE.xaxis, type: 'category' },
    yaxis: { ...PLOTLY_BASE.yaxis, title: { text: 'Total Deaths', font: { size: 10 } } },
  }, { responsive: true });
}

function vcol(name) {
  if (!vorakData) return [];
  const idx = vorakData.columns.indexOf(name);
  return idx >= 0 ? vorakData.rows.map(r => r[idx]) : [];
}

function drawVorakTraits() {
  if (!vorakData) return;
  const x = vcol('generation');
  const traces = ['speed','size','aggression','vision'].map(t => ({
    x, y: vcol('mean_' + t),
    name: t, type: 'scatter', mode: 'lines',
    line: { color: TRAIT_COLORS[t], width: 1.5 },
    visible: activeVorakTraits.has(t) ? true : 'legendonly',
  }));
  Plotly.react('chart-vorak-traits', traces, {
    ...PLOTLY_BASE,
    yaxis: { ...PLOTLY_BASE.yaxis, range: [0, 1] },
  }, { responsive: true });
}

function drawVorakPop() {
  if (!vorakData) return;
  Plotly.react('chart-vorak-pop', [{
    x: vcol('generation'), y: vcol('population'),
    type: 'scatter', mode: 'lines',
    line: { color: '#EF5350', width: 1.5 },
    fill: 'tozeroy', fillcolor: 'rgba(239,83,80,0.08)',
  }], { ...PLOTLY_BASE }, { responsive: true });
}

function drawVorakAge() {
  if (!vorakData) return;
  Plotly.react('chart-vorak-age', [{
    x: vcol('generation'), y: vcol('mean_age_at_death'),
    type: 'scatter', mode: 'lines',
    line: { color: '#90A4AE', width: 1.5 },
  }], {
    ...PLOTLY_BASE,
    yaxis: { ...PLOTLY_BASE.yaxis, title: { text: 'Ticks', font: { size: 10 } } },
  }, { responsive: true });
}

function drawVorakDeaths() {
  if (!vorakData) return;
  const vsum = key => vcol(key).reduce((a, b) => a + b, 0);
  Plotly.react('chart-vorak-deaths', [{
    x: ['Starvation', 'Senescence'],
    y: [vsum('deaths_starvation'), vsum('deaths_senescence')],
    type: 'bar',
    marker: { color: ['#FF8A65', '#90A4AE'] },
  }], {
    ...PLOTLY_BASE,
    xaxis: { ...PLOTLY_BASE.xaxis, type: 'category' },
    yaxis: { ...PLOTLY_BASE.yaxis, title: { text: 'Total Deaths', font: { size: 10 } } },
  }, { responsive: true });
}

function switchTab(tab) {
  activeTab = tab;
  document.getElementById('view-giblits').style.display = tab === 'giblits' ? 'block' : 'none';
  document.getElementById('view-voraks').style.display  = tab === 'voraks'  ? 'block' : 'none';
  document.getElementById('tab-giblits').classList.toggle('active', tab === 'giblits');
  document.getElementById('tab-voraks').classList.toggle('active',  tab === 'voraks');
}

function toggleVorakTrait(btn) {
  const t = btn.dataset.vtrait;
  if (activeVorakTraits.has(t)) { activeVorakTraits.delete(t); btn.classList.remove('active'); }
  else                           { activeVorakTraits.add(t);    btn.classList.add('active'); }
  drawVorakTraits();
}

function col(name) {
  if (!snapshotData) return [];
  const idx = snapshotData.columns.indexOf(name);
  return idx >= 0 ? snapshotData.rows.map(r => r[idx]) : [];
}

function drawTraits() {
  if (!snapshotData) return;
  const x = col('generation');
  const traces = ['speed','size','aggression','vision','fat'].map(t => ({
    x, y: col('mean_' + t),
    name: t, type: 'scatter', mode: 'lines',
    line: { color: TRAIT_COLORS[t], width: 1.5 },
    visible: activeTraits.has(t) ? true : 'legendonly',
  }));
  Plotly.react('chart-traits', traces, {
    ...PLOTLY_BASE,
    yaxis: { ...PLOTLY_BASE.yaxis, range: [0, 1] },
  }, { responsive: true });
}

function drawPop() {
  if (!snapshotData) return;
  Plotly.react('chart-pop', [{
    x: col('generation'), y: col('population'),
    type: 'scatter', mode: 'lines',
    line: { color: '#ffffff', width: 1.5 },
    fill: 'tozeroy', fillcolor: 'rgba(255,255,255,0.05)',
  }], { ...PLOTLY_BASE }, { responsive: true });
}

function drawCustom() {
  if (!snapshotData) return;
  const xKey = document.getElementById('x-col').value;
  const yKey = document.getElementById('y-col').value;
  Plotly.react('chart-custom', [{
    x: col(xKey), y: col(yKey),
    type: 'scatter', mode: 'lines+markers',
    marker: { color: '#9d7fff', size: 4 },
    line: { color: '#7755cc', width: 1 },
  }], {
    ...PLOTLY_BASE,
    xaxis: { ...PLOTLY_BASE.xaxis, title: { text: COLS[xKey], font: { size: 10 } } },
    yaxis: { ...PLOTLY_BASE.yaxis, title: { text: COLS[yKey], font: { size: 10 } } },
  }, { responsive: true });
}

function toggleTrait(btn) {
  const t = btn.dataset.trait;
  if (activeTraits.has(t)) { activeTraits.delete(t); btn.classList.remove('active'); }
  else                      { activeTraits.add(t);    btn.classList.add('active'); }
  drawTraits();
}

async function refresh() {
  if (!currentRunId) return;
  setStatus('refreshing…');
  await Promise.all([fetchSnapshots(), fetchVorakSnapshots()]);
  await loadRuns();
  setStatus('');
}

function toggleAutoRefresh(on) {
  clearInterval(autoRefreshTimer);
  if (on) {
    const ms = parseInt(document.getElementById('refresh-interval').value);
    autoRefreshTimer = setInterval(refresh, ms);
  }
}

function setStatus(msg) {
  document.getElementById('status').textContent = msg;
}

init();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    import sys
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    print(f"Dashboard → http://localhost:{port}")
    app.run(port=port, debug=False)
