<template>
  <div class="space-y-6">
     Temperature Chart 
    <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-semibold text-white flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-amber-400">
            <path d="M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0Z"></path>
          </svg>
          Temperature (°C)
        </h3>
        <button @click="downloadChart('tempChart')" class="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-white text-sm rounded-lg transition-colors">
          다운로드
        </button>
      </div>
      <canvas ref="tempChart"></canvas>
    </div>

     Flow Rate Chart 
    <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-semibold text-white flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-blue-400">
            <path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7z"></path>
          </svg>
          Flow Rate (mL/min)
        </h3>
        <button @click="downloadChart('flowChart')" class="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-white text-sm rounded-lg transition-colors">
          다운로드
        </button>
      </div>
      <canvas ref="flowChart"></canvas>
    </div>

     R13 Chart 
    <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-semibold text-white flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-purple-400">
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>
          </svg>
          R13 (MΩ)
        </h3>
        <button @click="downloadChart('r13Chart')" class="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-white text-sm rounded-lg transition-colors">
          다운로드
        </button>
      </div>
      <canvas ref="r13Chart"></canvas>
    </div>

     CO Chart 
    <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-semibold text-white flex items-center gap-2">
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-emerald-400">
            <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path>
            <polyline points="3.27 6.96 12 12.01 20.73 6.96"></polyline>
            <line x1="12" y1="22.08" x2="12" y2="12"></line>
          </svg>
          CO (ppm)
        </h3>
        <button @click="downloadChart('coChart')" class="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-white text-sm rounded-lg transition-colors">
          다운로드
        </button>
      </div>
      <canvas ref="coChart"></canvas>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'
import { Chart, registerables } from 'chart.js'

Chart.register(...registerables)

const props = defineProps({
  csvData: {
    type: Object,
    required: true
  }
})

const tempChart = ref(null)
const flowChart = ref(null)
const r13Chart = ref(null)
const coChart = ref(null)

let tempChartInstance = null
let flowChartInstance = null
let r13ChartInstance = null
let coChartInstance = null

const createChart = (canvasRef, label, dataKey, color, extra = {}) => {
  if (!canvasRef || !props.csvData?.data) return null

  const ctx = canvasRef.getContext('2d')
  const timeData = props.csvData.data.map(row => row['Time (s)'])
  // Prepare values. By default, keep original values untouched for charts other than temp/flow.
  const originalValues = props.csvData.data.map(row => row[dataKey])
  let valuesRaw = originalValues
  let finiteValues = []
  if (extra && (extra.autoY === true || extra.forceNumeric === true)) {
    valuesRaw = props.csvData.data.map(row => {
      const v = Number(row[dataKey])
      return Number.isFinite(v) ? v : null
    })
    finiteValues = valuesRaw.filter(v => Number.isFinite(v))
  }

  // Compute dynamic y-axis bounds when requested (for temp/flow only)
  let yMin
  let yMax
  // 1) Explicit fixed range takes precedence
  if (extra && extra.fixedY && Number.isFinite(extra.fixedY.min) && Number.isFinite(extra.fixedY.max)) {
    yMin = extra.fixedY.min
    yMax = extra.fixedY.max
  }
  // 2) Otherwise compute dynamic bounds (optionally trimmed to ignore outliers)
  else if (extra && extra.autoY === true && finiteValues.length > 0) {
    let minVal
    let maxVal
    const trim = typeof extra.trimPercent === 'number' && extra.trimPercent > 0 && extra.trimPercent < 0.5 ? extra.trimPercent : 0
    if (trim > 0) {
      const sorted = [...finiteValues].sort((a, b) => a - b)
      const n = sorted.length
      const lowerIdx = Math.floor(n * trim)
      const upperIdx = Math.max(lowerIdx, Math.ceil(n * (1 - trim)) - 1)
      minVal = sorted[lowerIdx]
      
      maxVal = sorted[upperIdx]
    } else {
      minVal = Math.min(...finiteValues)
      maxVal = Math.max(...finiteValues)
    }
    const padFrac = typeof extra.padFrac === 'number' && extra.padFrac >= 0 ? extra.padFrac : 0.1
    const minPadAbs = typeof extra.minPad === 'number' && extra.minPad >= 0 ? extra.minPad : 0.02
    if (minVal === maxVal) {
      const pad = Math.max(minPadAbs, Math.abs(minVal) * 0.01)
      yMin = minVal - pad
      yMax = maxVal + pad
    } else {
      const range = maxVal - minVal
      const pad = Math.max(range * padFrac, minPadAbs)
      yMin = minVal - pad
      yMax = maxVal + pad
    }
  }

  // 3) If server provided bounds in props.csvData.chart_bounds, prefer them
  try {
    const serverBounds = props.csvData && props.csvData.chart_bounds && props.csvData.chart_bounds[dataKey]
    if (serverBounds && Number.isFinite(serverBounds.min) && Number.isFinite(serverBounds.max)) {
      yMin = serverBounds.min
      yMax = serverBounds.max
    }
  } catch (_) { /* ignore */ }

  return new Chart(ctx, {
    type: 'line',
    data: {
      labels: timeData,
      datasets: [{
        label: label,
        data: valuesRaw,
        borderColor: color,
        backgroundColor: color + '20',
        borderWidth: 2,
        fill: true,
        tension: (extra && typeof extra.tension === 'number') ? extra.tension : 0.4,
        ...(extra && extra.smooth ? { cubicInterpolationMode: 'monotone' } : {}),
        pointRadius: 0,
        pointHoverRadius: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: true,
      aspectRatio: 3,
      plugins: {
        legend: {
          display: true,
          labels: {
            color: '#e2e8f0',
            font: { size: 12 }
          }
        },
        tooltip: {
          mode: 'index',
          intersect: false,
          backgroundColor: 'rgba(15, 23, 42, 0.9)',
          titleColor: '#e2e8f0',
          bodyColor: '#cbd5e1',
          borderColor: color,
          borderWidth: 1
        }
      },
      scales: {
        x: {
          title: {
            display: true,
            text: 'Time (s)',
            color: '#94a3b8',
            font: { size: 12 }
          },
          ticks: {
            color: '#64748b',
            maxTicksLimit: 10
          },
          grid: {
            color: 'rgba(148, 163, 184, 0.1)'
          }
        },
        y: {
          title: {
            display: true,
            text: label,
            color: '#94a3b8',
            font: { size: 12 }
          },
          ticks: {
            color: '#64748b'
          },
          grid: {
            color: 'rgba(148, 163, 184, 0.1)'
          },
          ...(yMin !== undefined && yMax !== undefined ? { min: yMin, max: yMax, suggestedMin: yMin, suggestedMax: yMax, beginAtZero: false } : {})
        }
      },
      interaction: {
        mode: 'nearest',
        axis: 'x',
        intersect: false
      }
    }
  })
}

const initCharts = async () => {
  await nextTick()

  // Destroy existing charts
  if (tempChartInstance) tempChartInstance.destroy()
  if (flowChartInstance) flowChartInstance.destroy()
  if (r13ChartInstance) r13ChartInstance.destroy()
  if (coChartInstance) coChartInstance.destroy()

  // Create new charts
  // Temperature: trimmed auto-scale to avoid outliers, smoother curve
  tempChartInstance = createChart(
    tempChart.value,
    'Temperature (°C)',
    'Temperature (C)',
    '#f59e0b',
    { autoY: true, trimPercent: 0.2, padFrac: 0.08, minPad: 0.01, smooth: true, tension: 0.45, forceNumeric: true }
  )
  // Flow: fixed y-axis per request (235–245 mL/min)
  flowChartInstance = createChart(
    flowChart.value,
    'Flow Rate (mL/min)',
    'Flow rate (mL/min)',
    '#3b82f6',
    { fixedY: { min: 235, max: 245 }, forceNumeric: true }
  )
  r13ChartInstance = createChart(r13Chart.value, 'R13 (MΩ)', 'R13 (MOhm)', '#a855f7')
  coChartInstance = createChart(coChart.value, 'CO (ppm)', 'CO (ppm)', '#10b981')
}

const downloadChart = (chartRef) => {
  let canvas = null
  if (chartRef === 'tempChart') canvas = tempChart.value
  else if (chartRef === 'flowChart') canvas = flowChart.value
  else if (chartRef === 'r13Chart') canvas = r13Chart.value
  else if (chartRef === 'coChart') canvas = coChart.value

  if (!canvas) return

  const url = canvas.toDataURL('image/png')
  const link = document.createElement('a')
  link.download = `${chartRef}_${Date.now()}.png`
  link.href = url
  link.click()
}

watch(() => props.csvData, () => {
  if (props.csvData?.data) {
    initCharts()
  }
}, { deep: true })

onMounted(() => {
  if (props.csvData?.data) {
    initCharts()
  }
})
</script>
