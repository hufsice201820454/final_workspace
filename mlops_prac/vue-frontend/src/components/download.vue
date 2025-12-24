<template>
  <div class="bg-slate-800/50 backdrop-blur-sm rounded-xl p-6 border border-slate-700">
    <div class="flex items-center gap-3 mb-4">
      <div class="w-12 h-12 rounded-lg bg-cyan-500/10 flex items-center justify-center">
        <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-cyan-400">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
          <polyline points="17 8 12 3 7 8"></polyline>
          <line x1="12" y1="3" x2="12" y2="15"></line>
        </svg>
      </div>
      <div>
        <h2 class="text-xl font-semibold text-white">CSV 파일 업로드</h2>
        <p class="text-sm text-slate-400">센서 데이터 CSV 파일을 업로드하여 시각화하세요</p>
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
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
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
      <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <polyline points="20 6 9 17 4 12"></polyline>
      </svg>
      {{ fileName }} 업로드 완료
    </p>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const emit = defineEmits(['data-loaded'])
const fileName = ref('')
const fileInput = ref(null)

const parseCSV = (text) => {
  const lines = text.trim().split('\n')
  const headers = lines[0].split(',').map(h => h.trim())
  
  const data = []
  for (let i = 1; i < lines.length; i++) {
    const values = lines[i].split(',')
    const row = {}
    headers.forEach((header, index) => {
      const value = values[index]?.trim()
      row[header] = isNaN(value) ? value : parseFloat(value)
    })
    data.push(row)
  }
  
  return { headers, data }
}

const handleFileUpload = (event) => {
  const file = event.target.files[0]
  if (!file) return

  fileName.value = file.name
  const reader = new FileReader()
  
  reader.onload = (e) => {
    const csvData = parseCSV(e.target.result)
    emit('data-loaded', csvData)
  }
  
  reader.readAsText(file)
}

const loadSampleData = async () => {
  try {
    const response = await fetch('https://hebbkx1anhila5yf.public.blob.vercel-storage.com/new_data-RMOQlmxRgHyc8DubRV6NSrekAbzPGY.csv')
    const text = await response.text()
    const csvData = parseCSV(text)
    fileName.value = 'new_data.csv (샘플)'
    emit('data-loaded', csvData)
  } catch (error) {
    console.error('샘플 데이터 로드 실패:', error)
  }
}
</script>
