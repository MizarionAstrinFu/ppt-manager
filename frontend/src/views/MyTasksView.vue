<template>
  <div class="my-tasks">
    <div class="page-header">
      <el-button text @click="$router.push('/')">← 返回</el-button>
      <h2>我的任务</h2>
    </div>

    <el-empty v-if="tasks.length === 0" description="暂无分配给你的任务" />

    <el-card v-for="task in tasks" :key="task.id" shadow="hover" class="task-card">
      <router-link :to="`/project/${task.project_id}`" class="project-link">
        {{ projectNames[task.project_id] || '查看所属项目' }} ↗
      </router-link>
      <div class="task-header">
        <h3>
          {{ task.title }}
          <el-tag v-if="task.is_public" size="small" type="warning" style="margin-left: 8px">公开任务</el-tag>
        </h3>
        <el-tag :type="statusType(task.status)">{{ statusLabel(task.status) }}</el-tag>
      </div>
      <el-descriptions :column="2" size="small" border style="margin: 12px 0">
        <el-descriptions-item label="类型">
          {{ task.edit_type === 'edit' ? '编辑' : '插入' }}
        </el-descriptions-item>
        <el-descriptions-item label="页码">
          <span v-if="task.edit_type === 'edit'">{{ task.page_numbers }}</span>
          <span v-else>{{ task.insert_position === 0 ? '开头' : `第${task.insert_position}页后` }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="说明" :span="2">{{ task.instructions || '—' }}</el-descriptions-item>
      </el-descriptions>

      <div class="task-actions" v-if="task.status !== 'merged'">
        <!-- ===== 下载区 ===== -->
        <div class="action-section">
          <div class="section-title">下载</div>
          <div class="section-body">
            <!-- 编辑任务：下载分配页 / 完整PPT -->
            <el-dropdown v-if="task.edit_type === 'edit'" split-button type="primary" @click="handleDownloadPage(task)">
              仅下载分配页
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item @click="handleDownloadFull(task)">下载完整PPT（较慢）</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>

            <!-- 插入任务：下载前后参考页 / 完整PPT -->
            <el-dropdown v-if="task.edit_type === 'insert'" split-button type="primary" @click="handleDownloadContext(task)">
              下载前后参考页
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item @click="handleDownloadFull(task)">下载完整PPT（较慢）</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>

            <!-- 已提交：下载提交（二次修改） -->
            <el-button v-if="task.status === 'submitted'" @click="handleDownloadSubmission(task)">
              {{ task.is_public ? '下载最新提交' : '下载我的提交' }}
            </el-button>
          </div>
          <el-progress v-if="downloadProgress[task.id] !== undefined" :percentage="downloadProgress[task.id]" style="width: 100%" />
        </div>

        <!-- ===== 提交区 ===== -->
        <div v-if="task.status === 'pending' || task.status === 'in_progress' || task.status === 'submitted'" class="action-section">
          <div class="section-title">提交</div>
          <div class="section-body">
            <el-upload
              :auto-upload="false"
              :limit="1"
              accept=".pptx"
              v-model:file-list="fileLists[task.id]"
              :on-change="(file: UploadFile) => handleFileSelect(task.id, file)"
              :on-remove="() => clearFile(task.id)"
              :on-exceed="() => ElMessage.warning('请先移除已选文件')"
            >
              <el-button>选择 PPTX 文件</el-button>
            </el-upload>
            <el-button
              type="success"
              :loading="submittingId === task.id"
              :disabled="!selectedFiles[task.id]"
              @click="handleSubmit(task)"
            >
              {{ task.status === 'submitted' ? '重新提交' : '提交' }}
            </el-button>
          </div>
          <div class="upload-tip">{{ task.edit_type === 'edit' ? '请按原始页码顺序上传分配给你的所有页面，保留一份 .pptx 文件。' : '请上传只包含待插入新页的 .pptx 文件。' }}</div>
          <el-progress v-if="submitProgress[task.id] !== undefined" :percentage="submitProgress[task.id]" style="width: 100%" />
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { taskApi, type Task } from '../api/tasks'
import { projectApi } from '../api/projects'
import type { UploadFile, UploadUserFile } from 'element-plus'

const MAX_PAGE_SIZE_MB = 20 // 与队员约定的单页（不含视频）大小上限

const tasks = ref<Task[]>([])
const projectNames = ref<Record<number, string>>({})
const submittingId = ref<number | null>(null)
const fileLists = reactive<Record<number, UploadUserFile[]>>({})

function clearFile(taskId: number) {
  fileLists[taskId] = []
  delete selectedFiles[taskId]
}

const selectedFiles = reactive<Record<number, File>>({})
const submitProgress = reactive<Record<number, number>>({}) // 每个任务的提交进度
const downloadProgress = reactive<Record<number, number>>({}) // 每个任务的下载进度

onMounted(loadData)

async function loadData() {
  try {
    const [res, projects] = await Promise.all([taskApi.myTasks(), projectApi.list()])
    tasks.value = res.data
    projectNames.value = Object.fromEntries(projects.data.map(project => [project.id, project.name]))
  } catch { /* handled */ }
}

function statusType(s: string) {
  const map: Record<string, string> = { pending: 'info', in_progress: 'warning', submitted: 'success', merged: '' }
  return map[s] || 'info'
}
function statusLabel(s: string) {
  const map: Record<string, string> = { pending: '待处理', in_progress: '进行中', submitted: '已提交', merged: '已合并' }
  return map[s] || s
}

function handleFileSelect(taskId: number, file: UploadFile) {
  if (!file.raw) return
  const sizeMB = file.raw.size / 1024 / 1024

  // 超过约定阈值时警告，但允许继续（含视频的页可能较大）
  if (sizeMB > MAX_PAGE_SIZE_MB) {
    ElMessageBox.confirm(
      `该文件约 ${sizeMB.toFixed(1)}MB，超过了约定的 ${MAX_PAGE_SIZE_MB}MB 上限。\n\n如果这一页含视频，可以继续上传；否则建议只导出你修改的那一页再上传。`,
      '文件较大',
      { confirmButtonText: '仍然上传', cancelButtonText: '取消', type: 'warning' },
    )
      .then(() => {
        selectedFiles[taskId] = file.raw!
      })
      .catch(() => clearFile(taskId))
    return
  }

  selectedFiles[taskId] = file.raw
}

async function handleDownloadFull(task: Task) {
  downloadProgress[task.id] = 0
  try {
    const res = await projectApi.downloadBase(task.project_id, (p) => { downloadProgress[task.id] = p })
    downloadBlob(res, '底板.pptx')
  } catch { /* handled */ } finally {
    delete downloadProgress[task.id]
  }
}

async function handleDownloadPage(task: Task) {
  downloadProgress[task.id] = 0
  try {
    const res = await taskApi.downloadAssignedPage(task.id, (p) => { downloadProgress[task.id] = p })
    downloadBlob(res, `第${task.page_numbers}页.pptx`)
  } catch { /* handled */ } finally {
    delete downloadProgress[task.id]
  }
}

async function handleDownloadContext(task: Task) {
  downloadProgress[task.id] = 0
  try {
    const res = await taskApi.downloadContext(task.id, (p) => { downloadProgress[task.id] = p })
    downloadBlob(res, '插入位置前后参考页.pptx')
  } catch { /* handled */ } finally {
    delete downloadProgress[task.id]
  }
}

async function handleDownloadSubmission(task: Task) {
  downloadProgress[task.id] = 0
  try {
    const res = await taskApi.downloadSubmission(task.id, 0, (p) => { downloadProgress[task.id] = p })
    downloadBlob(res, `任务${task.id}_我的提交.pptx`)
  } catch { /* handled */ } finally {
    delete downloadProgress[task.id]
  }
}

async function handleSubmit(task: Task) {
  const file = selectedFiles[task.id]
  if (!file) return ElMessage.warning('请先选择文件')

  submittingId.value = task.id
  submitProgress[task.id] = 0
  try {
    await taskApi.submit(task.id, file, (p) => { submitProgress[task.id] = p })
    ElMessage.success('提交成功')
    clearFile(task.id)
    await loadData()
  } catch { /* handled */ } finally {
    submittingId.value = null
    delete submitProgress[task.id]
  }
}

// 从响应头解析后端返回的文件名（保留原始文件名）
function parseFilename(headers: any): string | null {
  const cd = headers?.['content-disposition']
  if (!cd) return null
  const utf8Match = cd.match(/filename\*=utf-8''([^;]+)/i)
  if (utf8Match) return decodeURIComponent(utf8Match[1])
  const simpleMatch = cd.match(/filename="?([^";]+)"?/i)
  if (simpleMatch) return simpleMatch[1]
  return null
}

function downloadBlob(res: any, fallbackName: string) {
  const filename = parseFilename(res.headers) || fallbackName
  const url = URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}
</script>

<style scoped>
.my-tasks {
  max-width: 900px;
  margin: 0 auto;
  padding: 24px;
}
.page-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 24px;
}
.task-card {
  margin-bottom: 16px;
}
.task-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.project-link {
  display: inline-block;
  margin-bottom: 9px;
  font-size: 13px;
  overflow-wrap: anywhere;
}
.task-header h3 {
  overflow-wrap: anywhere;
  margin: 0;
}
.task-actions {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.action-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.section-title {
  font-size: 13px;
  font-weight: 600;
  color: #909399;
  border-bottom: 1px solid #ebeef5;
  padding-bottom: 6px;
}
.section-body {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.upload-tip {
  width: 100%;
  font-size: 12px;
  color: #626f68;
  margin-top: 2px;
}
</style>
