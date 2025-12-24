// C:\workspace\2025_MLOPS\model_serving_win\vue-frontend\vite.config.js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => ({
  // dev에서는 '/', FastAPI 배포용(fastapi 모드)에서는 '/static/' 사용
  base: mode === 'fastapi' ? '/static/' : '/',

  build: {
    outDir: 'dist',
    assetsDir: 'assets', // 정적 자산 폴더 (FastAPI에서 /assets 마운트와 매칭)
  },

  plugins: [vue()],

  // 개발 서버 설정
  server: {
    host: true,      // 외부 접속 허용(로컬만 쓰면 생략 가능)
    port: 5173,      // 기본 포트
    // 프론트 호출을 /api로 하고, Vite가 FastAPI(8001)로 프록시
    proxy: {
      '/api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''), // /api/upload -> /upload
      },
    },
  },

  // vite preview 시에도 동일한 베이스 경로
  preview: {
    port: 4173,
  },
}))
