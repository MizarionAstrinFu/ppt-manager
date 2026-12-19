<template>
  <div class="project-detail" v-loading="loading">
    <div class="page-header">
      <div>
        <el-button text @click="$router.push('/')">← 返回</el-button>
        <h1 style="display: inline; margin-left: 8px">{{ project?.name }}</h1>
      </div>
      <div>
        <el-button v-if="can('create_task')" type="primary" @click="$router.push(`/project/${projectId}/assign`)">分配任务</el-button>
        <el-button v-if="can('delete_project')" type="danger" plain @click="handleDeleteProject">删除项目</el-button>
      </div>
    </div>

    <el-descriptions :column="3" border v-if="project">
      <el-descriptions-item label="项目描述">{{ project.description || '—' }}</el-descriptions-item>
      <el-descriptions-item label="负责人">{{ project.owner_name }}</el-descriptions-item>
      <el-descriptions-item label="当前版本">
        v{{ currentVersion?.version_number || '—' }}
      </el-descriptions-item>
      <el-descriptions-item label="项目码">
        <span v-if="project.invite_code" style="font-weight: bold; letter-spacing: 2px">{{ project.invite_code }}</span>
        <el-button v-if="project.invite_code" size="small" text type="primary" @click="copyInviteCode">复制</el-button>
      </el-descriptions-item>
    </el-descriptions>

    <div class="tabs-row">
      <el-tabs v-model="activeTab" class="tabs-main">
      <!-- 任务列表 -->
      <el-tab-pane label="任务列表" name="tasks">
        <el-table :data="tasks" stripe>
          <el-table-column prop="title" label="任务" />
          <el-table-column prop="assignee_name" label="负责人" width="110">
            <template #default="{ row }">
              <el-tag v-if="row.is_public" size="small" type="warning">公开任务</el-tag>
              <span v-else>{{ row.assignee_name }}</span>
            </template>
          </el-table-column>
          <el-table-column label="页码" width="110">
            <template #default="{ row }">
              <span v-if="row.edit_type === 'edit'">{{ row.page_numbers }}</span>
              <span v-else>{{ row.insert_position === 0 ? '开头' : `第${row.insert_position}页后` }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="edit_type" label="类型" width="80">
            <template #default="{ row }">
              <el-tag :type="row.edit_type === 'edit' ? 'primary' : 'success'" size="small">
                {{ row.edit_type === 'edit' ? '编辑' : '插入' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="instructions" label="说明" show-overflow-tooltip />
          <el-table-column label="操作" width="410">
            <template #default="{ row }">
              <el-button v-if="row.status === 'submitted'" size="small"
                @click="handleDownloadSubmission(row)">下载文件</el-button>
              <el-button v-if="canResubmit(row)" type="warning" size="small"
                @click="openResubmit(row)">再次提交</el-button>
              <el-button v-if="row.is_public" size="small" text
                @click="openDownloaders(row)">下载记录</el-button>
              <el-button v-if="row.status === 'submitted' && can('merge')" type="primary" size="small"
                @click="handleMergeSingle(row)">合并</el-button>
              <el-button v-if="row.status !== 'merged' && (can('delete_task') || row.created_by === userStore.user?.id)" type="danger" size="small" text
                @click="handleDeleteTask(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 批量合并 -->
        <div style="margin-top: 16px" v-if="submittedTasks.length > 0 && can('merge')">
          <el-button type="success" @click="handleMergeAll">
            合并所有已提交任务 ({{ submittedTasks.length }})
          </el-button>
        </div>
      </el-tab-pane>

      <!-- 版本历史 -->
      <el-tab-pane label="版本历史" name="versions">
        <el-timeline>
          <el-timeline-item
            v-for="v in versions"
            :key="v.id"
            placement="top"
            :type="v.is_current ? 'primary' : 'info'"
          >
            <el-card shadow="never">
              <div style="display: flex; justify-content: space-between; align-items: center">
                <div>
                  <strong>v{{ v.version_number }}</strong>
                  <span style="margin-left: 10px; color: #999; font-size: 12px">{{ formatTime(v.created_at) }}</span>
                  <span v-if="v.is_current" style="margin-left: 8px">
                    <el-tag size="small" type="primary">当前</el-tag>
                  </span>
                  <p style="margin: 4px 0 0; color: #888; font-size: 13px">
                    {{ v.description }} — {{ v.merger_name || '系统' }}
                  </p>
                </div>
                <div>
                  <el-button size="small" :loading="downloadingVersionId === v.id" @click="handleDownloadVersion(v)">下载</el-button>
                  <el-button v-if="!v.is_current && can('rollback')" size="small" type="warning" @click="handleRollback(v)">回滚</el-button>
                </div>
              </div>
              <el-progress v-if="downloadingVersionId === v.id" :percentage="versionDownloadProgress" style="margin-top: 8px" />
            </el-card>
          </el-timeline-item>
        </el-timeline>
        <el-empty v-if="versions.length === 0" description="暂无版本" />
      </el-tab-pane>

      <!-- 成员管理 -->
      <el-tab-pane label="成员管理" name="members">
        <div v-if="can('add_member')" style="margin-bottom: 16px; display: flex; gap: 8px">
          <el-input v-model="inviteUsername" placeholder="输入用户名邀请成员" style="width: 200px" />
          <el-button type="primary" @click="handleInvite">邀请</el-button>
        </div>
        <el-table :data="members" stripe>
          <el-table-column prop="username" label="用户名" />
          <el-table-column prop="role" label="角色" width="100">
            <template #default="{ row }">
              <el-tag :type="row.role === 'owner' ? 'warning' : 'info'" size="small">
                {{ row.role === 'owner' ? '负责人' : '成员' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="joined_at" label="加入时间" width="180">
            <template #default="{ row }">{{ formatTime(row.joined_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="80">
            <template #default="{ row }">
              <el-button v-if="row.role !== 'owner' && can('remove_member')" type="danger" size="small" text
                @click="handleRemoveMember(row)">移除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <!-- 权限设置（仅负责人） -->
      <el-tab-pane v-if="isOwner" label="权限设置" name="permissions">
        <div v-loading="permissionsLoading" style="max-width: 600px">
          <el-alert
            type="info"
            :closable="false"
            show-icon
            title="勾选要开放给项目成员的操作权限，负责人始终拥有全部权限"
            style="margin-bottom: 16px"
          />
          <el-checkbox-group v-model="selectedPermissions" class="perm-group">
            <el-checkbox v-for="p in permissionList" :key="p.key" :value="p.key">
              {{ p.label }}
            </el-checkbox>
          </el-checkbox-group>
          <div style="margin-top: 20px">
            <el-button type="primary" :loading="savingPermissions" @click="handleSavePermissions">保存权限</el-button>
          </div>
        </div>
      </el-tab-pane>
      </el-tabs>
      <el-button type="primary" plain class="preview-btn" @click="previewDialog?.open()">预览底板</el-button>
    </div>

    <PreviewDialog ref="previewDialog" :project-id="projectId" />

    <!-- 任务提交详情弹窗（下载 / 选择合并版本 / 再次提交） -->
    <el-dialog
      v-model="submissionDialogVisible"
      :title="submissionDialogTitle"
      width="min(560px, calc(100vw - 28px))"
      destroy-on-close @closed="resubmitFile = null"
    >
      <!-- 再次提交上传区 -->
      <div v-if="submissionDialogMode === 'resubmit'" style="margin-bottom: 16px">
        <el-alert
          type="info"
          :closable="false"
          show-icon
          title="再次提交会保存为新版本，不会覆盖之前的提交"
          style="margin-bottom: 12px"
        />
        <div style="display: flex; align-items: center; flex-wrap: wrap; gap: 8px">
          <el-upload
            ref="resubmitUploadRef"
            :auto-upload="false"
            :limit="1"
            accept=".pptx"
            :on-change="handleResubmitFileSelect"
            :on-remove="() => { resubmitFile = null }"
          >
            <el-button>选择 .pptx 文件</el-button>
          </el-upload>
          <el-button
            type="success"
            :loading="resubmitting"
            :disabled="!resubmitFile"
            @click="handleResubmit"
          >
            再次提交
          </el-button>
        </div>
        <el-progress v-if="resubmitProgress >= 0" :percentage="resubmitProgress" style="margin-top: 8px" />
      </div>

      <el-timeline>
        <el-timeline-item v-for="s in submissionList" :key="s.id" :timestamp="formatTime(s.created_at)">
          <div style="display: flex; justify-content: space-between; align-items: center">
            <span>提交 #{{ s.id }} — {{ s.uploader_name || '未知' }}</span>
            <div>
              <el-button size="small" :loading="downloadingSubmissionId === s.id" @click="handleDownloadSubmissionFile(s)">下载</el-button>
              <el-button v-if="submissionDialogMode === 'merge'" size="small" type="primary" @click="handleMergeSubmission(s)">合并此版本</el-button>
            </div>
          </div>
          <el-progress v-if="downloadingSubmissionId === s.id" :percentage="submissionDownloadProgress" style="margin-top: 8px" />
        </el-timeline-item>
      </el-timeline>
      <el-empty v-if="submissionList.length === 0" description="暂无提交记录" />
    </el-dialog>

    <!-- 下载记录弹窗（公开任务：谁下载过这个任务的文件） -->
    <el-dialog
      v-model="downloaderDialogVisible"
      :title="`下载记录 — ${downloaderTask?.title || ''}`"
      width="min(480px, calc(100vw - 28px))"
    >
      <el-timeline v-if="downloaderList.length > 0">
        <el-timeline-item v-for="d in downloaderList" :key="d.user_id" :timestamp="formatTime(d.downloaded_at)">
          {{ d.username || '未知用户' }}
        </el-timeline-item>
      </el-timeline>
      <el-empty v-else description="还没有人下载过" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PreviewDialog from '../components/PreviewDialog.vue'
import { ElMessage, ElMessageBox, ElLoading } from 'element-plus'
import type { UploadFile, UploadInstance } from 'element-plus'
import { projectApi, type Project, type Member } from '../api/projects'
import { taskApi, type Task } from '../api/tasks'
import { versionApi, mergeApi, type Version } from '../api/versions'
import { useUserStore } from '../stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const projectId = Number(route.params.id)

const loading = ref(true)
const activeTab = ref('tasks')
const project = ref<Project | null>(null)
const tasks = ref<Task[]>([])
const versions = ref<Version[]>([])
const members = ref<Member[]>([])
const inviteUsername = ref('')
const downloadingVersionId = ref<number | null>(null)
const versionDownloadProgress = ref(-1)
const previewDialog = ref<InstanceType<typeof PreviewDialog>>()
const permissionsLoading = ref(false)
const savingPermissions = ref(false)
const permissionList = ref<{ key: string; label: string; enabled: boolean }[]>([])
const selectedPermissions = ref<string[]>([])
const submissionDialogVisible = ref(false)
const submissionDialogMode = ref<'download' | 'merge' | 'resubmit'>('download')
const submissionTask = ref<Task | null>(null)
const submissionList = ref<{ id: number; uploader_name: string | null; created_at: string }[]>([])
const resubmitUploadRef = ref<UploadInstance>()
const resubmitFile = ref<File | null>(null)
const resubmitting = ref(false)
const resubmitProgress = ref(-1)
const downloadingSubmissionId = ref<number | null>(null)
const submissionDownloadProgress = ref(-1)
const downloaderDialogVisible = ref(false)
const downloaderTask = ref<Task | null>(null)
const downloaderList = ref<{ user_id: number; username: string | null; downloaded_at: string }[]>([])

const isOwner = computed(() => project.value?.owner_id === userStore.user?.id)
function can(permission: string) {
  return isOwner.value || permissionList.value.some(p => p.key === permission && p.enabled)
}
const currentVersion = computed(() => versions.value.find(v => v.is_current))
const submittedTasks = computed(() => tasks.value.filter(t => t.status === 'submitted'))
const resubmitEnabled = computed(() => permissionList.value.some(p => p.key === 'resubmit' && p.enabled))
const submissionDialogTitle = computed(() => {
  if (submissionDialogMode.value === 'download') return '下载提交'
  if (submissionDialogMode.value === 'merge') return '选择要合并的提交版本'
  return '再次提交'
})

onMounted(loadData)

async function loadData() {
  loading.value = true
  try {
    const [projRes, taskRes, verRes, memRes] = await Promise.all([
      projectApi.get(projectId),
      taskApi.listByProject(projectId),
      versionApi.list(projectId),
      projectApi.getMembers(projectId),
    ])
    project.value = projRes.data
    tasks.value = taskRes.data
    versions.value = verRes.data
    members.value = memRes.data
  } catch { /* handled */ } finally {
    loading.value = false
  }

  // 负责人和成员都加载权限配置（成员据此判断是否开放了「再次提交」）
  if (project.value) {
    loadPermissions()
  }
}

async function loadPermissions() {
  permissionsLoading.value = true
  try {
    const res = await projectApi.getPermissions(projectId)
    permissionList.value = res.data.permissions
    selectedPermissions.value = res.data.permissions.filter(p => p.enabled).map(p => p.key)
  } catch { /* handled */ } finally {
    permissionsLoading.value = false
  }
}

async function handleSavePermissions() {
  savingPermissions.value = true
  try {
    await projectApi.updatePermissions(projectId, selectedPermissions.value)
    ElMessage.success('权限已保存')
  } catch { /* handled */ } finally {
    savingPermissions.value = false
  }
}

function statusType(s: string) {
  const map: Record<string, string> = { pending: 'info', in_progress: 'warning', submitted: 'success', merged: '' }
  return map[s] || 'info'
}
function statusLabel(s: string) {
  const map: Record<string, string> = { pending: '待处理', in_progress: '进行中', submitted: '已提交', merged: '已合并' }
  return map[s] || s
}
function formatTime(t: string) {
  const utc = /(?:Z|[+-]\d\d:\d\d)$/.test(t) ? t : t + 'Z'
  return new Date(utc).toLocaleString('zh-CN')
}

async function copyInviteCode() {
  if (!project.value?.invite_code) return
  try {
    await navigator.clipboard.writeText(project.value.invite_code)
    ElMessage.success('项目码已复制')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

async function handleDeleteProject() {
  if (!project.value) return
  try {
    await ElMessageBox.confirm(
      `确定要删除项目「${project.value.name}」吗？所有任务、版本和文件都将被永久删除，且无法恢复。`,
      '删除项目',
      { type: 'warning', confirmButtonText: '确认删除', confirmButtonClass: 'el-button--danger' },
    )
  } catch {
    return
  }

  try {
    await projectApi.remove(projectId)
    ElMessage.success('项目已删除')
    router.push('/')
  } catch { /* handled */ }
}

async function handleDeleteTask(task: Task) {
  try {
    await ElMessageBox.confirm(`确定删除任务「${task.title}」吗？`, '删除任务', { type: 'warning' })
  } catch {
    return
  }
  try {
    await taskApi.remove(task.id)
    ElMessage.success('任务已删除')
    await loadData()
  } catch { /* handled */ }
}

async function openSubmissionHistory(task: Task, mode: 'download' | 'merge' | 'resubmit') {
  submissionTask.value = task
  submissionDialogMode.value = mode
  try {
    const res = await taskApi.listSubmissions(task.id)
    submissionList.value = res.data
    submissionDialogVisible.value = true
  } catch { /* handled */ }
}

async function handleDownloadSubmission(task: Task) {
  await openSubmissionHistory(task, 'download')
}

function canResubmit(task: Task) {
  if (task.status !== 'submitted') return false
  // 公开任务：任何成员都可再次提交
  if (task.is_public) return true
  // 被分配人、负责人始终可再次提交；其余成员需负责人开通「再次提交」权限
  if (task.assigned_to === userStore.user?.id || isOwner.value) return true
  return resubmitEnabled.value
}

async function openResubmit(task: Task) {
  await openSubmissionHistory(task, 'resubmit')
}

async function openDownloaders(task: Task) {
  downloaderTask.value = task
  try {
    const res = await taskApi.downloaders(task.id)
    downloaderList.value = res.data
    downloaderDialogVisible.value = true
  } catch { /* handled */ }
}

function handleResubmitFileSelect(file: UploadFile) {
  resubmitFile.value = file.raw ?? null
}

async function handleResubmit() {
  const task = submissionTask.value
  const file = resubmitFile.value
  if (!task || !file) return ElMessage.warning('请先选择文件')

  resubmitting.value = true
  resubmitProgress.value = 0
  try {
    await taskApi.submit(task.id, file, (p) => { resubmitProgress.value = p })
    ElMessage.success('再次提交成功')
    resubmitFile.value = null
    resubmitUploadRef.value?.clearFiles()
    await openSubmissionHistory(task, 'resubmit') // 刷新提交历史
    await loadData()
  } catch { /* handled */ } finally {
    resubmitting.value = false
    resubmitProgress.value = -1
  }
}

async function handleDownloadSubmissionFile(s: { id: number }) {
  if (!submissionTask.value) return
  downloadingSubmissionId.value = s.id
  submissionDownloadProgress.value = 0
  try {
    const res = await taskApi.downloadSubmission(submissionTask.value.id, s.id, (p) => { submissionDownloadProgress.value = p })
    downloadBlob(res, `任务${submissionTask.value.id}_提交#${s.id}.pptx`)
  } catch { /* handled */ } finally {
    downloadingSubmissionId.value = null
    submissionDownloadProgress.value = -1
  }
}

async function handleMergeSingle(task: Task) {
  await openSubmissionHistory(task, 'merge')
}

async function handleMergeSubmission(s: { id: number }) {
  if (!submissionTask.value) return
  const task = submissionTask.value
  const loadingInstance = ElLoading.service({ lock: true, text: '正在合并 PPT，大文件可能需要较长时间，请耐心等待…', background: 'rgba(0,0,0,0.7)' })
  try {
    await mergeApi.merge(projectId, [task.id], { [task.id]: s.id })
    ElMessage.success('合并成功')
    submissionDialogVisible.value = false
    await loadData()
  } catch { /* handled */ } finally {
    loadingInstance.close()
  }
}

async function handleMergeAll() {
  if (!(await ElMessageBox.confirm(`确认合并 ${submittedTasks.value.length} 个已提交的任务（每个任务用最新提交）？`, '批量合并确认').catch(() => false))) return
  const loadingInstance = ElLoading.service({ lock: true, text: '正在合并 PPT，大文件可能需要较长时间，请耐心等待…', background: 'rgba(0,0,0,0.7)' })
  try {
    const ids = submittedTasks.value.map(t => t.id)
    await mergeApi.merge(projectId, ids)
    ElMessage.success('批量合并成功')
    await loadData()
  } catch { /* handled */ } finally {
    loadingInstance.close()
  }
}

async function handleDownloadVersion(v: Version) {
  downloadingVersionId.value = v.id
  versionDownloadProgress.value = 0
  try {
    const res = await versionApi.download(v.id, (p) => { versionDownloadProgress.value = p })
    downloadBlob(res, `v${v.version_number}.pptx`)
  } catch { /* handled */ } finally {
    downloadingVersionId.value = null
    versionDownloadProgress.value = -1
  }
}

async function handleRollback(v: Version) {
  if (!(await ElMessageBox.confirm(`确认回滚到 v${v.version_number}？当前版本之后的所有更改将不会被删除，但当前底板会变为 v${v.version_number} 的内容。`, '回滚确认', { type: 'warning' }).catch(() => false))) return
  const loadingInstance = ElLoading.service({ lock: true, text: '正在回滚版本…', background: 'rgba(0,0,0,0.7)' })
  try {
    await versionApi.rollback(projectId, v.id)
    ElMessage.success('回滚成功')
    await loadData()
  } catch { /* handled */ } finally {
    loadingInstance.close()
  }
}

async function handleInvite() {
  if (!inviteUsername.value) return
  try {
    await projectApi.addMember(projectId, inviteUsername.value)
    ElMessage.success('邀请成功')
    inviteUsername.value = ''
    await loadData()
  } catch { /* handled */ }
}

async function handleRemoveMember(m: Member) {
  if (!(await ElMessageBox.confirm(`确认移除成员 ${m.username}？项目码将自动更新。`, '移除确认', { type: 'warning' }).catch(() => false))) return
  try {
    await projectApi.removeMember(projectId, m.user_id)
    ElMessage.success('已移除')
    await loadData()
  } catch { /* handled */ }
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
.project-detail {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  overflow-wrap: anywhere;
  margin-bottom: 16px;
}
.tabs-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  margin-top: 20px;
}
.tabs-main {
  flex: 1;
  min-width: 0;
}
.preview-btn {
  flex-shrink: 0;
  margin-top: 4px;
}
.perm-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
@media (max-width: 720px) {
  .project-detail {
    padding: 16px;
  }
  .tabs-row {
    flex-direction: column-reverse;
  }
  .tabs-main {
    width: 100%;
  }
  .project-detail :deep(.el-descriptions__table) {
    table-layout: fixed;
    overflow-wrap: anywhere;
  }
  .project-detail :deep(.el-descriptions__cell) {
    padding: 6px;
  }
  .project-detail :deep(.el-descriptions__body tr) {
    display: grid;
    grid-template-columns: 90px 1fr;
  }
}
</style>
