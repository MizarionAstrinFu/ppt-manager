import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [vue()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              debugName: 'vendor',
              name: (moduleId) => {
                if (/[\\/]node_modules[\\/]element-plus[\\/]/.test(moduleId)) {
                  return 'element-plus'
                }
                if (/[\\/]node_modules[\\/]@element-plus[\\/]icons-vue[\\/]/.test(moduleId)) {
                  return 'icons'
                }
                if (
                  /[\\/]node_modules[\\/](?:vue|vue-router|pinia|@vue|@vueuse)[\\/]/.test(
                    moduleId,
                  )
                ) {
                  return 'vue'
                }
                if (/[\\/]node_modules[\\/]axios[\\/]/.test(moduleId)) {
                  return 'http'
                }
                return null
              },
              test: /[\\/]node_modules[\\/]/,
              priority: 10,
            },
          ],
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:9000',
        changeOrigin: true,
      },
    },
  },
})
