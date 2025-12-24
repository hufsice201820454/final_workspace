<template>
  <div class="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 text-white p-6">
    <header class="mb-8">
      <h1 class="text-4xl font-bold mb-2 bg-gradient-to-r from-emerald-400 to-cyan-400 bg-clip-text text-transparent">
        센서 데이터 시각화 대시보드
      </h1>
      <p class="text-slate-400">CSV 파일을 업로드하면 로컬 차트 + 서버 예측 이미지가 한 번에 생성됩니다.</p>
    </header>

    <!-- 업로드 카드 -->
    <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700 mb-8">
      <div class="flex items-center gap-3 mb-4">
        <div class="w-12 h-12 rounded-lg bg-cyan-500/10 flex items-center justify-center">
          <svg xmlns="http://www.w3.org/2000/svg" class="text-cyan-400" width="24" height="24" viewBox="0 0 24 24" fill="none"
               stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
            <polyline points="17 8 12 3 7 8"></polyline>
            <line x1="12" y1="3" x2="12" y2="15"></line>
          </svg>
        </div>
        <div>
          <h2 class="text-xl font-semibold">CSV 파일 업로드</h2>
          <p class="text-sm text-slate-400">로컬 시각화 & 서버 예측을 동시에 수행합니다</p>
        </div>
      </div>

      <div class="flex flex-col sm:flex-row gap-3">
        <label class="flex-1 cursor-pointer">
          <input
            type="file"
            accept=".csv"
            @change="handleFileUpload"
            class="hidden"
            ref="fileInput"
          />
          <div class="flex items-center justify-center gap-2 px-6 py-3 bg-cyan-500 hover:bg-cyan-600 text-white rounded-lg transition-colors font-medium">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"
                 viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
              <polyline points="14 2 14 8 20 8"></polyline>
              <line x1="12" y1="18" x2="12" y2="12"></line>
              <line x1="9" y1="15" x2="15" y2="15"></line>
            </svg>
            파일 선택
          </div>
        </label>

        <button
          @click="loadSampleData"
          class="px-6 py-3 bg-slate-700 hover:bg-slate-600 text-white rounded-lg transition-colors font-medium"
        >
          샘플 데이터 로드
        </button>
      </div>

      <p v-if="fileName" class="mt-3 text-sm text-emerald-400 flex items-center gap-2">
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"
             viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="20 6 9 17 4 12"></polyline>
        </svg>
        {{ fileName }} 업로드 준비 완료
      </p>

      <!-- 상태 메시지 -->
      <div class="mt-4">
        <div v-if="loading" class="text-sky-300">서버로 업로드 및 예측 중… 잠시만요.</div>
        <div v-if="serverError" class="text-red-400">오류: {{ serverError }}</div>
      </div>
    </div>

    <!-- 로컬 차트 -->
    <div v-if="csvData" class="mb-8">
      <Chart :csv-data="csvData" />
    </div>
    <div v-else class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-12 border border-slate-700 text-center">
      <div class="inline-flex items-center justify-center w-20 h-20 rounded-full bg-slate-700/50 mb-4">
        <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"
             viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-slate-400">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
          <polyline points="14 2 14 8 20 8"></polyline>
        </svg>
      </div>
      <h3 class="text-xl font-semibold mb-2 text-slate-300">데이터가 없습니다</h3>
      <p class="text-slate-400">CSV를 업로드하거나 샘플 데이터를 로드하세요.</p>
    </div>

    <!-- 서버 예측 결과(이미지 & 다운로드) -->
    <div v-if="serverImages.ready" class="mt-8 bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <h2 class="text-xl font-semibold mb-4 flex items-center gap-2">
        <svg xmlns="http://www.w3.org/2000/svg" class="text-emerald-400" width="20" height="20"
             viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10"></circle>
          <path d="M12 6v6l4 2"></path>
        </svg>
        모델 예측 이미지 / 다운로드
      </h2>

      <div class="grid grid-cols-1 gap-6 max-w-[768px] mx-auto justify-items-center">

        <!-- 최신 학습 모델 -->
        <div class="w-full">
          <h3 class="font-semibold mb-3 text-slate-200">최신 학습 모델</h3>
          <img :src="serverImages.latest" alt="Latest LSTM" class="w-full rounded-lg border border-slate-700 mb-3" />
          <div class="flex flex-wrap gap-3">
            <a
              :href="serverImages.latest"
              download="latest_model.png"
              class="px-4 py-2 bg-cyan-600 hover:bg-cyan-700 rounded-lg text-white text-sm"
              >이미지 다운로드</a>
          </div>
          <p v-if="metrics.latestMsg" class="mt-3 text-slate-400 text-sm">
            {{ metrics.latestMsg }}
          </p>
          <p v-if="metrics.retrained" class="mt-2 text-amber-300 text-sm">
            ※ 기준 초과(RMSE {{ metrics.rmseThreshold }})로 재학습이 수행되었습니다.
          </p>
        </div>
      </div>
    </div>

    <!-- 간단한 통계 -->
    <div v-if="csvData" class="mt-8 bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
      <h2 class="text-xl font-semibold mb-4 flex items-center gap-2">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"
             viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-cyan-400">
          <circle cx="12" cy="12" r="10"></circle>
          <line x1="12" y1="16" x2="12" y2="12"></line>
          <line x1="12" y1="8" x2="12.01" y2="8"></line>
        </svg>
        데이터 분석 정보
      </h2>
      <div class="bg-slate-900/50 rounded-lg p-5">
        <p class="text-slate-300 leading-relaxed">
          총 <strong class="text-emerald-400">{{ csvData.data.length }}</strong>개의 데이터 포인트가 로드되었습니다.
          평균 CO 농도는 <strong class="text-cyan-400">{{ avgCO.toFixed(2) }} ppm</strong>,
          평균 온도는 <strong class="text-amber-400">{{ avgTemp.toFixed(2) }}°C</strong>,
          평균 유량은 <strong class="text-blue-400">{{ avgFlow.toFixed(2) }} mL/min</strong> 입니다.
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import Chart from './chart.vue'

/** ⚙️ 백엔드 FastAPI 주소 */
const API_BASE = 'http://localhost:8001'

const fileInput = ref(null)
const fileName = ref('')
const csvData = ref(null)
// Server-provided y-axis bounds (from /upload response) to merge into charts
const pendingChartBounds = ref(null)

const loading = ref(false)
const serverError = ref('')

const serverImages = ref({
  weight: '',  // base64 (result_visualizing_LSTM)
  latest: '',  // base64 (result_visualizing_LSTM_v2)
  ready: false
})

const metrics = ref({
  latestMsg: '',
  weightMsg: '',
  retrained: false,
  rmseThreshold: null
})

/* ---------- CSV 파서 (로컬 차트용) ---------- */
const parseCSV = (text) => {
  const lines = text.trim().split('\n')
  const headers = lines[0].split(',').map(h => h.trim())
  const data = []

  for (let i = 1; i < lines.length; i++) {
    const values = lines[i].split(',')
    const row = {}
    headers.forEach((header, index) => {
      const value = values[index]?.trim()
      row[header] = value !== undefined && value !== '' && !isNaN(value) ? parseFloat(value) : value
    })
    data.push(row)
  }
  return { headers, data }
}

/* ---------- 업로드 핸들러: 로컬 파싱 + 서버 업로드 ---------- */
const handleFileUpload = async (event) => {
  const file = event.target.files?.[0]
  if (!file) return

  fileName.value = file.name
  serverError.value = ''
  loading.value = true
  serverImages.value.ready = false

  // 1) 로컬 파싱 → Chart 표시에 사용
  const reader = new FileReader()
  reader.onload = (e) => {
    const parsed = parseCSV(e.target.result)
    csvData.value = pendingChartBounds.value
      ? { ...parsed, chart_bounds: pendingChartBounds.value }
      : parsed
  }
  reader.readAsText(file)

  // 2) 서버 업로드 → 예측 이미지(베이스64) 수신
  try {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${API_BASE}/upload`, {
      method: 'POST',
      body: form
    })

    if (!res.ok) {
      const txt = await res.text()
      throw new Error(`서버 업로드 실패 (${res.status}) ${txt}`)
    }

    const json = await res.json()
    // 백엔드 응답 키를 그대로 사용
    serverImages.value.weight = json.result_visualizing_LSTM
    serverImages.value.latest = json.result_visualizing_LSTM_v2
    serverImages.value.ready = true

    metrics.value.latestMsg = json.result_evaluating_LSTM_v2 ?? ''
    metrics.value.weightMsg = json.result_evaluating_LSTM ?? ''
    metrics.value.retrained = !!json.model_retrained
    metrics.value.rmseThreshold = json.rmse_threshold ?? null

    // Merge server-provided chart bounds into csvData for charts
    if (json.chart_bounds) {
      pendingChartBounds.value = json.chart_bounds
      if (csvData.value) {
        csvData.value = { ...csvData.value, chart_bounds: json.chart_bounds }
      }
    }
  } catch (err) {
    serverError.value = err?.message ?? String(err)
  } finally {
    loading.value = false
  }
}

/* ---------- 샘플 데이터 ---------- */
const loadSampleData = async () => {
  try {
    const response = await fetch('https://hebbkx1anhila5yf.public.blob.vercel-storage.com/new_data-RMOQlmxRgHyc8DubRV6NSrekAbzPGY.csv')
    const text = await response.text()
    const parsed = parseCSV(text)
    fileName.value = 'new_data.csv (샘플)'
    csvData.value = parsed
  } catch (error) {
    console.error('샘플 데이터 로드 실패:', error)
  }
}

/* ---------- 간단 통계 ---------- */
const avgCO = computed(() => {
  if (!csvData.value?.data?.length) return 0
  const sum = csvData.value.data.reduce((acc, row) => acc + (+row['CO (ppm)'] || 0), 0)
  return sum / csvData.value.data.length
})
const avgTemp = computed(() => {
  if (!csvData.value?.data?.length) return 0
  const sum = csvData.value.data.reduce((acc, row) => acc + (+row['Temperature (C)'] || 0), 0)
  return sum / csvData.value.data.length
})
const avgFlow = computed(() => {
  if (!csvData.value?.data?.length) return 0
  const sum = csvData.value.data.reduce((acc, row) => acc + (+row['Flow rate (mL/min)'] || 0), 0)
  return sum / csvData.value.data.length
})
</script>
