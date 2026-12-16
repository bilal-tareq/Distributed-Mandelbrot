<script setup>
import { computed, onMounted, ref } from "vue";

const PRESETS = [
  { name: "Classic Full", x_min: -2.0, x_max: 1.0, y_min: -1.2, y_max: 1.2, max_iter: 500 },
  { name: "Seahorse Valley", x_min: -0.77, x_max: -0.72, y_min: 0.0812, y_max: 0.1187, max_iter: 1000 },
  { name: "Elephant Valley", x_min: 0.26, x_max: 0.3, y_min: -0.015, y_max: 0.015, max_iter: 1000 },
  { name: "Double Spirals", x_min: -0.098, x_max: -0.078, y_min: 0.6465, y_max: 0.6615, max_iter: 1000 },
  { name: "Mini-Mandelbrot", x_min: -1.8, x_max: -1.71, y_min: -0.03375, y_max: 0.03375, max_iter: 1000 },
];

const activeTab = ref("runner");
const selectedPreset = ref("Classic Full");
const form = ref({
  variant: "dynamic",
  processes: 6,
  chunk_size: 5,
  width: 400,
  height: 300,
  max_iter: 500,
  x_min: -2.0,
  x_max: 1.0,
  y_min: -1.2,
  y_max: 1.2,
  compare: true,
});

const running = ref(false);
const errorMsg = ref("");
const runResult = ref(null);
const benchmarks = ref(null);
const loadingBenchmarks = ref(false);

const maxRankTime = computed(() => {
  if (!runResult.value?.ranks?.length) return 1;
  return Math.max(...runResult.value.ranks.map((r) => r.compute_time_s), 0.0001);
});

function applyPreset(preset) {
  selectedPreset.value = preset.name;
  form.value.x_min = preset.x_min;
  form.value.x_max = preset.x_max;
  form.value.y_min = preset.y_min;
  form.value.y_max = preset.y_max;
  form.value.max_iter = preset.max_iter;
}

async function fetchBenchmarks() {
  loadingBenchmarks.value = true;
  try {
    const res = await fetch("/api/benchmarks/");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    benchmarks.value = await res.json();
  } catch (err) {
    errorMsg.value = `Failed to load benchmarks: ${err.message}`;
  } finally {
    loadingBenchmarks.value = false;
  }
}

async function runMandelbrot() {
  running.value = true;
  errorMsg.value = "";
  try {
    const res = await fetch("/api/run/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(form.value),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || data.stderr || `HTTP ${res.status}`);
    }
    runResult.value = data;
  } catch (err) {
    errorMsg.value = err.message;
  } finally {
    running.value = false;
  }
}

onMounted(fetchBenchmarks);
</script>

<template>
  <div class="page">
    <header class="topbar">
      <div>
        <h1>Distributed Mandelbrot</h1>
        <p class="subtitle">Vue 3 + Django REST Dashboard for Serial, MPI Fixed &amp; MPI Dynamic</p>
      </div>
      <nav class="tabs">
        <button :class="{ active: activeTab === 'runner' }" @click="activeTab = 'runner'">
          Interactive Runner
        </button>
        <button :class="{ active: activeTab === 'benchmarks' }" @click="activeTab = 'benchmarks'">
          Cluster Benchmarks
        </button>
      </nav>
    </header>

    <div v-if="errorMsg" class="alert">{{ errorMsg }}</div>

    <main v-if="activeTab === 'runner'" class="grid">
      <section class="card controls">
        <h2>Parameters</h2>

        <label class="field">
          <span>Execution Mode</span>
          <div class="pill-group">
            <button
              v-for="v in ['serial', 'fixed', 'dynamic']"
              :key="v"
              type="button"
              :class="{ selected: form.variant === v }"
              @click="form.variant = v"
            >
              {{ v === 'serial' ? 'Serial' : v === 'fixed' ? 'MPI Fixed' : 'MPI Dynamic' }}
            </button>
          </div>
        </label>

        <div class="row2" v-if="form.variant !== 'serial'">
          <label class="field">
            <span>Processes: {{ form.processes }}</span>
            <input type="range" min="1" max="6" v-model.number="form.processes" />
          </label>
          <label class="field" v-if="form.variant === 'dynamic'">
            <span>Chunk Size (rows)</span>
            <select v-model.number="form.chunk_size">
              <option v-for="c in [1, 2, 5, 10, 25, 50]" :key="c" :value="c">{{ c }}</option>
            </select>
          </label>
        </div>

        <div class="row3">
          <label class="field">
            <span>Width</span>
            <input type="number" min="32" max="1600" v-model.number="form.width" />
          </label>
          <label class="field">
            <span>Height</span>
            <input type="number" min="32" max="1200" v-model.number="form.height" />
          </label>
          <label class="field">
            <span>Max Iter</span>
            <input type="number" min="10" max="5000" v-model.number="form.max_iter" />
          </label>
        </div>

        <label class="field">
          <span>Shape / Zoom Presets</span>
          <div class="presets">
            <button
              v-for="p in PRESETS"
              :key="p.name"
              type="button"
              class="preset-btn"
              :class="{ selected: selectedPreset === p.name }"
              @click="applyPreset(p)"
            >
              {{ p.name }}
            </button>
          </div>
        </label>

        <div class="row2">
          <label class="field">
            <span>x_min</span>
            <input type="number" step="0.001" v-model.number="form.x_min" />
          </label>
          <label class="field">
            <span>x_max</span>
            <input type="number" step="0.001" v-model.number="form.x_max" />
          </label>
          <label class="field">
            <span>y_min</span>
            <input type="number" step="0.001" v-model.number="form.y_min" />
          </label>
          <label class="field">
            <span>y_max</span>
            <input type="number" step="0.001" v-model.number="form.y_max" />
          </label>
        </div>

        <button class="run-btn" :disabled="running" @click="runMandelbrot">
          {{ running ? "Running..." : "Run Mandelbrot" }}
        </button>
      </section>

      <section class="card output">
        <h2>Result</h2>
        <div v-if="!runResult && !running" class="empty">
          Configure parameters on the left and click <strong>Run Mandelbrot</strong>, or switch to
          <strong>Cluster Benchmarks</strong> to inspect saved 3-node cluster results.
        </div>

        <div v-if="runResult" class="result-body">
          <div class="metrics">
            <div class="metric">
              <span class="label">Total Time</span>
              <strong>{{ runResult.total_time_s?.toFixed(4) }} s</strong>
            </div>
            <div class="metric">
              <span class="label">Processes</span>
              <strong>{{ runResult.processes }}</strong>
            </div>
            <div class="metric" v-if="runResult.imbalance">
              <span class="label">Imbalance (max/min)</span>
              <strong>{{ runResult.imbalance.ratio }}x</strong>
            </div>
            <div class="metric" v-if="runResult.compare_result">
              <span class="label">Correctness</span>
              <strong class="ok">{{ runResult.compare_result.split(' ')[0] }}</strong>
            </div>
          </div>

          <div class="img-wrap">
            <img :src="runResult.image_url" alt="Generated Mandelbrot" />
          </div>

          <div v-if="runResult.ranks?.length" class="ranks">
            <h3>Per-Rank Compute Time</h3>
            <div v-for="r in runResult.ranks" :key="r.rank" class="bar-row">
              <span class="bar-label">Rank {{ r.rank }} ({{ r.meta }})</span>
              <div class="bar-track">
                <div
                  class="bar-fill"
                  :style="{ width: `${(r.compute_time_s / maxRankTime) * 100}%` }"
                ></div>
              </div>
              <span class="bar-val">{{ r.compute_time_s.toFixed(4) }}s</span>
            </div>
          </div>

          <details class="log-box">
            <summary>Raw Output Log</summary>
            <pre>{{ runResult.raw_log }}</pre>
          </details>
        </div>
      </section>
    </main>

    <main v-else class="bench-view">
      <div v-if="loadingBenchmarks" class="card">Loading cluster benchmarks...</div>
      <template v-else-if="benchmarks">
        <section class="card">
          <h2>3-Node Open MPI Cluster Summary (Serial Median = {{ benchmarks.summary.serial_median_s }}s)</h2>
          <table>
            <thead>
              <tr>
                <th>Processes</th>
                <th>Fixed Time (s)</th>
                <th>Fixed Speedup</th>
                <th>Fixed Imbalance</th>
                <th>Dynamic Time (s)</th>
                <th>Dynamic Speedup</th>
                <th>Dynamic Imbalance</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in benchmarks.summary.rows" :key="row.processes">
                <td>{{ row.processes }}</td>
                <td>{{ row.fixed_time_s }}</td>
                <td>{{ row.fixed_speedup }}x</td>
                <td>{{ row.fixed_imbalance }}x</td>
                <td>{{ row.dynamic_time_s }}</td>
                <td>{{ row.dynamic_speedup }}x</td>
                <td>{{ row.dynamic_imbalance }}x</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="card" v-if="benchmarks.chunk_sweep.length">
          <h2>Extension: Chunk-Size Sweep (n=6)</h2>
          <table>
            <thead>
              <tr>
                <th>Variant</th>
                <th>Chunk (rows)</th>
                <th>Chunks Handed Out</th>
                <th>Time (s)</th>
                <th>Imbalance</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in benchmarks.chunk_sweep" :key="`${row.variant}-${row.chunk}`">
                <td>{{ row.variant }}</td>
                <td>{{ row.chunk }}</td>
                <td>{{ row.chunks_handed ?? "-" }}</td>
                <td>{{ row.time_s }}</td>
                <td>{{ row.imbalance }}x</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="card" v-if="benchmarks.images.length">
          <h2>Saved Cluster Output Images</h2>
          <div class="gallery">
            <figure v-for="img in benchmarks.images" :key="img.url">
              <img :src="img.url" :alt="img.name" />
              <figcaption>{{ img.name }}</figcaption>
            </figure>
          </div>
        </section>

        <section class="card" v-if="benchmarks.cluster_info">
          <h2>Cluster Environment</h2>
          <pre>{{ benchmarks.cluster_info }}</pre>
        </section>
      </template>
    </main>
  </div>
</template>

<style>
:root {
  color-scheme: dark;
  --bg: #0f172a;
  --card: #1e293b;
  --border: #334155;
  --text: #f1f5f9;
  --muted: #94a3b8;
  --accent: #38bdf8;
  --accent2: #22c55e;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  background: var(--bg);
  color: var(--text);
}
.page { max-width: 1200px; margin: 0 auto; padding: 24px; }
.topbar {
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
  gap: 16px; margin-bottom: 24px;
}
h1 { margin: 0; font-size: 1.6rem; }
.subtitle { margin: 4px 0 0; color: var(--muted); font-size: 0.9rem; }
.tabs { display: flex; gap: 8px; }
.tabs button {
  background: var(--card); color: var(--text); border: 1px solid var(--border);
  padding: 8px 16px; border-radius: 8px; cursor: pointer;
}
.tabs button.active { background: var(--accent); color: #0f172a; font-weight: 600; border-color: var(--accent); }
.alert {
  background: #7f1d1d; border: 1px solid #ef4444; padding: 12px 16px;
  border-radius: 8px; margin-bottom: 16px;
}
.grid { display: grid; grid-template-columns: minmax(340px, 400px) minmax(0, 1fr); gap: 20px; align-items: start; }
@media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
.card {
  background: var(--card); border: 1px solid var(--border);
  border-radius: 12px; padding: 20px; margin-bottom: 20px;
  min-width: 0; overflow: hidden;
}
.card h2 { margin-top: 0; font-size: 1.15rem; }
.field { display: flex; flex-direction: column; gap: 6px; margin-bottom: 14px; font-size: 0.88rem; color: var(--muted); min-width: 0; }
.field input, .field select {
  width: 100%; min-width: 0;
  background: #0f172a; border: 1px solid var(--border); color: var(--text);
  padding: 8px 10px; border-radius: 6px; font-size: 0.92rem;
}
.field input:focus, .field select:focus { outline: none; border-color: var(--accent); }
.field input[type="range"] { padding: 0; accent-color: var(--accent); }
.row2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.row3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.pill-group { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
.pill-group button, .preset-btn {
  background: #0f172a; color: var(--text); border: 1px solid var(--border);
  padding: 7px 10px; border-radius: 6px; cursor: pointer; font-size: 0.84rem;
  transition: border-color 0.15s, background-color 0.15s;
}
.pill-group button.selected, .preset-btn.selected {
  background: var(--accent); color: #0f172a; font-weight: 600; border-color: var(--accent);
}
.presets { display: flex; flex-wrap: wrap; gap: 6px; }
.preset-btn:hover { border-color: var(--accent); }
.run-btn {
  width: 100%; padding: 11px; border: none; border-radius: 8px;
  background: var(--accent); color: #0f172a; font-weight: 700; font-size: 1rem; cursor: pointer;
  transition: opacity 0.15s, transform 0.1s;
}
.run-btn:hover:not(:disabled) { opacity: 0.92; }
.run-btn:disabled { opacity: 0.6; cursor: wait; }
.empty { color: var(--muted); padding: 40px 16px; text-align: center; }
.metrics { display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 16px; }
.metric {
  background: #0f172a; border: 1px solid var(--border); border-radius: 8px;
  padding: 10px 14px; min-width: 120px;
}
.metric .label { display: block; font-size: 0.78rem; color: var(--muted); }
.metric strong { font-size: 1.15rem; }
.metric strong.ok { color: var(--accent2); }
.img-wrap { text-align: center; background: #000; border-radius: 8px; padding: 8px; margin-bottom: 16px; }
.img-wrap img { max-width: 100%; height: auto; border-radius: 4px; }
.ranks h3 { font-size: 0.95rem; margin-bottom: 8px; }
.bar-row { display: grid; grid-template-columns: 180px 1fr 70px; align-items: center; gap: 10px; margin-bottom: 6px; font-size: 0.85rem; }
.bar-track { background: #0f172a; height: 14px; border-radius: 999px; overflow: hidden; }
.bar-fill { background: var(--accent); height: 100%; border-radius: 999px; }
.bar-val { text-align: right; font-variant-numeric: tabular-nums; }
.log-box pre, .card pre {
  background: #0f172a; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 0.82rem;
}
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { border-bottom: 1px solid var(--border); padding: 10px 8px; text-align: center; }
th { color: var(--muted); font-weight: 600; }
.gallery { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
.gallery figure { margin: 0; background: #0f172a; padding: 10px; border-radius: 8px; text-align: center; }
.gallery img { max-width: 100%; border-radius: 4px; }
.gallery figcaption { margin-top: 8px; font-size: 0.88rem; color: var(--muted); }
</style>
