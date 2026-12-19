<template>
  <el-dialog v-model="visible" title="底板预览" width="90%" top="5vh" destroy-on-close @close="clear">
    <div v-loading="loading" element-loading-text="正在生成预览，首次转换可能需要一分钟…" class="preview">
      <iframe v-if="url" :src="url" class="preview" title="演示文稿 PDF 预览" />
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { projectApi } from '../api/projects'

const props = defineProps<{ projectId: number }>()
const visible = ref(false)
const loading = ref(false)
const url = ref('')
let requestId = 0

function clear() {
  requestId++
  if (url.value) URL.revokeObjectURL(url.value)
  url.value = ''
  loading.value = false
}

async function open() {
  clear()
  const id = requestId
  visible.value = true
  loading.value = true
  try {
    const response = await projectApi.preview(props.projectId)
    if (id === requestId) url.value = URL.createObjectURL(response.data)
  } catch {
    if (id === requestId) visible.value = false
  } finally {
    if (id === requestId) loading.value = false
  }
}

onBeforeUnmount(clear)
defineExpose({ open })
</script>

<style scoped>
.preview {
  width: 100%;
  height: 75vh;
  border: none;
}
</style>
