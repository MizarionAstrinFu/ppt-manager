<template>
  <div class="workspace">
    <header class="topbar">
      <router-link class="brand" to="/" aria-label="页序协作台首页">
        <span class="brand-mark" aria-hidden="true">
          <span></span><span></span><span></span>
        </span>
        <span class="brand-name">页序 <span>协作台</span></span>
      </router-link>

      <router-link class="tasks-link" to="/my-tasks">
        我的任务 <span v-if="pendingTaskCount">{{ pendingTaskCount }}</span>
      </router-link>
      <el-dropdown trigger="click" @command="handleAccountCommand">
        <button class="account-trigger" type="button" :aria-label="`账号菜单：${displayName}`">
          <span class="account-avatar" aria-hidden="true">{{ userInitial }}</span>
          <span class="account-name">{{ displayName }}</span>
          <span class="account-caret" aria-hidden="true">⌄</span>
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            <el-dropdown-item command="delete" divided>注销账号</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </header>

    <main class="main-content">
      <section class="intro-panel" aria-labelledby="welcome-heading">
        <div class="intro-copy">
          <p class="overline"><span class="status-dot"></span> 团队演示文稿工作区</p>
          <h1 id="welcome-heading">把每一页，<br /><span>交给对的人。</span></h1>
          <p class="intro-description">
            从分配页面开始，到合并新版本结束。<br class="desktop-break" />
            每个人都能专注完成自己负责的部分。
          </p>
          <div class="intro-actions">
            <el-button class="primary-action" @click="showCreateDialog = true">
              <span class="action-plus" aria-hidden="true">＋</span> 创建项目
            </el-button>
            <el-button class="secondary-action" @click="showJoinDialog = true">使用项目码加入</el-button>
          </div>
        </div>

        <div class="workflow" aria-label="协作流程：底稿、页面修改、合并归档">
          <p class="workflow-label">从一份底稿，到一个新版本</p>
          <div class="workflow-steps">
            <div class="workflow-step">
              <span class="step-icon deck-icon" aria-hidden="true"><i></i><i></i><i></i></span>
              <span class="step-name">底稿</span>
            </div>
            <span class="step-connector" aria-hidden="true"></span>
            <div class="workflow-step">
              <span class="step-icon page-icon" aria-hidden="true"><i></i><i></i></span>
              <span class="step-name">页面修改</span>
            </div>
            <span class="step-connector" aria-hidden="true"></span>
            <div class="workflow-step">
              <span class="step-icon archive-icon" aria-hidden="true"><i></i><i></i></span>
              <span class="step-name">合并归档</span>
            </div>
          </div>
          <p class="workflow-note"><span aria-hidden="true">↗</span> 每个版本都可以查看和回退</p>
          <span class="workflow-watermark" aria-hidden="true">P.</span>
        </div>
      </section>

      <section class="stats-grid" aria-label="我的协作进度">
        <article class="stat-card">
          <span class="stat-label">参与项目</span>
          <span class="stat-number">{{ projects.length }}</span>
          <span class="stat-note">我加入的团队项目</span>
        </article>
        <article class="stat-card">
          <span class="stat-label">待处理</span>
          <span class="stat-number">{{ pendingTaskCount }}</span>
          <span class="stat-note">等待完成或提交的任务</span>
        </article>
        <article class="stat-card stat-card-accent">
          <span class="stat-label">已提交</span>
          <span class="stat-number">{{ submittedTaskCount }}</span>
          <span class="stat-note">等待负责人合并</span>
        </article>
      </section>

      <section class="projects-section" aria-labelledby="projects-heading">
        <div class="section-heading">
          <div>
            <p class="section-kicker">协作空间</p>
            <h2 id="projects-heading">我的项目 <span class="project-count">{{ projects.length }}</span></h2>
            <p class="section-description">打开项目，继续处理页面与版本。</p>
          </div>
          <div class="section-actions">
            <el-button class="secondary-action" @click="showJoinDialog = true">＋ 加入项目</el-button>
            <el-button class="primary-action" @click="showCreateDialog = true">＋ 创建项目</el-button>
          </div>
        </div>

        <div v-if="projects.length === 0" class="empty-state">
          <span class="empty-mark" aria-hidden="true"><i></i><i></i><i></i></span>
          <div>
            <h3>从一份演示文稿开始</h3>
            <p>上传 PPTX 底稿创建项目，或使用负责人提供的项目码加入。</p>
          </div>
          <div class="empty-actions">
            <el-button class="primary-action" @click="showCreateDialog = true">创建第一个项目</el-button>
            <el-button text class="join-link" @click="showJoinDialog = true">输入项目码加入</el-button>
          </div>
        </div>

        <div v-else class="projects-grid">
          <article
            v-for="(project, index) in projects"
            :key="project.id"
            class="project-card"
            @click="openProject(project.id)"
          >
            <div class="project-card-top">
              <span class="project-icon" :class="`project-tone-${index % 3}`" aria-hidden="true">
                <span></span><span></span><span></span>
              </span>
              <el-tag size="small" effect="plain" :type="project.owner_id === currentUserId ? 'success' : 'info'">
                {{ project.owner_id === currentUserId ? '负责人' : '协作成员' }}
              </el-tag>
            </div>
            <h3 class="project-name">{{ project.name }}</h3>
            <p class="project-description">{{ project.description || '在同一份底稿上，分工完成每一页。' }}</p>
            <div class="project-card-footer">
              <span class="project-owner">
                <span class="owner-mark" aria-hidden="true">{{ (project.owner_name || '团').slice(0, 1) }}</span>
                {{ project.owner_id === currentUserId ? '我创建的项目' : `${project.owner_name || '团队成员'} 负责` }}
              </span>
              <div class="project-actions" @click.stop>
                <button class="open-project" type="button" @click="openProject(project.id)">打开 <span aria-hidden="true">↗</span></button>
                <button
                  v-if="project.owner_id === currentUserId"
                  class="delete-project"
                  type="button"
                  :aria-label="`删除项目：${project.name}`"
                  @click="handleDeleteProject(project)"
                >删除</button>
              </div>
            </div>
          </article>
        </div>
      </section>
    </main>

    <el-dialog
      v-model="showCreateDialog" title="创建项目" width="min(500px, calc(100vw - 32px))"
      destroy-on-close :close-on-click-modal="false" :show-close="!creating"
      :close-on-press-escape="!creating" @closed="resetCreateForm"
    >
      <p class="dialog-hint">上传完整 PPTX 底稿。成员将围绕这份演示文稿领取页面修改任务。</p>
      <el-form :model="createForm" label-position="top">
        <el-form-item label="项目名称">
          <el-input v-model="createForm.name" placeholder="例如：季度产品发布会" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="项目描述">
          <el-input v-model="createForm.description" type="textarea" :rows="3" placeholder="说明项目目标或协作分工（可选）" />
        </el-form-item>
        <el-form-item label="PowerPoint 底稿">
          <el-upload :auto-upload="false" :limit="1" accept=".pptx" :disabled="creating"
            :on-change="handleFileChange" :on-remove="clearFile"
            :on-exceed="() => ElMessage.warning('请先移除已选文件')">
            <el-button class="secondary-action">选择 PPTX 文件</el-button>
            <template #tip>
              <div class="el-upload__tip">选择完整演示文稿，系统会保留原有页面的背景和媒体资源。</div>
            </template>
          </el-upload>
        </el-form-item>
        <el-form-item v-if="uploadProgress >= 0" label="上传进度">
          <el-progress :percentage="uploadProgress" :stroke-width="10" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button class="secondary-action" :disabled="creating" @click="showCreateDialog = false">取消</el-button>
        <el-button class="primary-action" :loading="creating" @click="handleCreate">创建项目</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showJoinDialog" title="加入项目" width="min(420px, calc(100vw - 32px))">
      <p class="dialog-hint">输入项目负责人分享的六位项目码。</p>
      <el-input
        v-model="joinCode"
        class="invite-input"
        placeholder="输入项目码"
        maxlength="6"
        @keyup.enter="handleJoin"
      />
      <template #footer>
        <el-button class="secondary-action" @click="showJoinDialog = false">取消</el-button>
        <el-button class="primary-action" :loading="joining" @click="handleJoin">加入项目</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile } from 'element-plus'
import { useRouter } from 'vue-router'
import { authApi } from '../api/auth'
import { projectApi, type Project } from '../api/projects'
import { taskApi, type Task } from '../api/tasks'
import { useUserStore } from '../stores/user'

const router = useRouter()
const userStore = useUserStore()
const projects = ref<Project[]>([])
const myTasks = ref<Task[]>([])
const showCreateDialog = ref(false)
const showJoinDialog = ref(false)
const creating = ref(false)
const joining = ref(false)
const selectedFile = ref<File | null>(null)
const uploadProgress = ref(-1)
const joinCode = ref('')
const createForm = reactive({ name: '', description: '' })

const currentUserId = computed(() => userStore.user?.id)
const displayName = computed(() => userStore.user?.username || '团队成员')
const userInitial = computed(() => Array.from(displayName.value)[0] || '页')
const pendingTaskCount = computed(
  () => myTasks.value.filter(task => task.status === 'pending' || task.status === 'in_progress').length,
)
const submittedTaskCount = computed(() => myTasks.value.filter(task => task.status === 'submitted').length)

onMounted(loadData)

async function loadData() {
  try {
    const [projectResponse, taskResponse] = await Promise.all([projectApi.list(), taskApi.myTasks()])
    projects.value = projectResponse.data
    myTasks.value = taskResponse.data
  } catch {
    // The API interceptor displays the connection error.
  }
}

function openProject(projectId: number) {
  router.push(`/project/${projectId}`)
}

function handleFileChange(file: UploadFile) {
  selectedFile.value = file.raw ?? null
}

function clearFile() {
  selectedFile.value = null
}

function resetCreateForm() {
  createForm.name = ''
  createForm.description = ''
  clearFile()
  uploadProgress.value = -1
}

async function handleCreate() {
  if (creating.value) return
  if (!createForm.name.trim()) return ElMessage.warning('请填写项目名称')
  if (!selectedFile.value) return ElMessage.warning('请选择 PPTX 底稿文件')

  creating.value = true
  uploadProgress.value = 0
  try {
    const formData = new FormData()
    formData.append('name', createForm.name.trim())
    formData.append('description', createForm.description.trim())
    formData.append('file', selectedFile.value)
    await projectApi.create(formData, progress => { uploadProgress.value = progress })
    ElMessage.success('项目已创建')
    showCreateDialog.value = false
    await loadData()
  } catch {
    // The API interceptor displays the server error.
  } finally {
    creating.value = false
    uploadProgress.value = -1
  }
}

function handleLogout() {
  userStore.logout()
  router.push('/login')
}

function handleAccountCommand(command: string | number | object) {
  if (command === 'delete') {
    void handleDeleteAccount()
    return
  }
  handleLogout()
}

async function handleDeleteAccount() {
  try {
    await ElMessageBox.confirm(
      '注销后账号和关联数据将被永久删除。此操作无法撤销。',
      '注销账号',
      { type: 'warning', confirmButtonText: '确认注销', confirmButtonClass: 'el-button--danger' },
    )
  } catch {
    return
  }

  try {
    await authApi.deleteAccount()
    ElMessage.success('账号已注销')
    userStore.logout()
    router.push('/login')
  } catch {
    // The API interceptor displays the server error.
  }
}

async function handleJoin() {
  if (joining.value) return
  const code = joinCode.value.trim().toUpperCase()
  if (code.length !== 6) return ElMessage.warning('请输入完整的六位项目码')

  joining.value = true
  try {
    await projectApi.join(code)
    ElMessage.success('已加入项目')
    showJoinDialog.value = false
    joinCode.value = ''
    await loadData()
  } catch {
    // The API interceptor displays the server error.
  } finally {
    joining.value = false
  }
}

async function handleDeleteProject(project: Project) {
  try {
    await ElMessageBox.confirm(
      `确定要删除“${project.name}”吗？项目任务、版本和上传文件也会永久删除。`,
      '删除项目',
      { type: 'warning', confirmButtonText: '确认删除', confirmButtonClass: 'el-button--danger' },
    )
  } catch {
    return
  }

  try {
    await projectApi.remove(project.id)
    ElMessage.success('项目已删除')
    await loadData()
  } catch {
    // The API interceptor displays the server error.
  }
}
</script>

<style scoped>
.workspace {
  --ink: #26312c;
  --muted: #778078;
  --line: #e9ebe4;
  --green: #287763;
  --green-dark: #1c4739;
  --paper: #fbfcf8;
  min-height: 100vh;
  color: var(--ink);
  background: #f5f6f2;
}

.topbar {
  height: 76px;
  max-width: 1160px;
  margin: 0 auto;
  padding: 0 30px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #e6e9e1;
}

.brand {
  display: inline-flex;
  gap: 11px;
  align-items: center;
  text-decoration: none;
  color: var(--ink);
}

.brand-mark {
  position: relative;
  width: 29px;
  height: 29px;
  display: flex;
  align-items: flex-end;
  gap: 3px;
  padding: 6px;
  border-radius: 8px;
  background: var(--green-dark);
}

.brand-mark span {
  flex: 1;
  height: 70%;
  border: 1px solid #d7e6a3;
  border-radius: 2px;
  background: transparent;
}

.brand-mark span:first-child {
  height: 46%;
}

.brand-mark span:last-child {
  height: 91%;
  background: #d7e6a3;
}

.brand-name {
  font-size: 15px;
  font-weight: 760;
  letter-spacing: 0.01em;
}

.brand-name span {
  margin-left: 5px;
  font-size: 12px;
  font-weight: 500;
  color: var(--muted);
}

.tasks-link {
  display: inline-flex;
  align-items: center;
  margin: 0 22px 0 auto;
  gap: 6px;
  color: var(--green-dark);
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}

.tasks-link:hover {
  text-decoration: underline;
}

.tasks-link span {
  min-width: 20px;
  border-radius: 12px;
  padding: 1px 6px;
  background: #e0eaca;
  font-size: 12px;
  text-align: center;
}

.account-trigger {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 4px 2px;
  border: 0;
  background: transparent;
  color: var(--ink);
  font: inherit;
  cursor: pointer;
}

.account-avatar,
.owner-mark {
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: #e5eadf;
  color: #41654f;
  font-weight: 700;
}

.account-avatar {
  width: 30px;
  height: 30px;
  font-size: 13px;
}

.account-name {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
}

.account-caret {
  color: var(--muted);
  font-size: 15px;
}

.main-content {
  max-width: 1160px;
  margin: 0 auto;
  padding: 34px 30px 70px;
}

.intro-panel {
  position: relative;
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  min-height: 302px;
  overflow: hidden;
  border: 1px solid #e6eadf;
  border-radius: 16px;
  background: #edf1e6;
}

.intro-copy {
  position: relative;
  z-index: 1;
  padding: 37px 42px;
}

.overline,
.section-kicker {
  margin: 0;
  color: #658071;
  font-size: 12px;
  font-weight: 740;
  letter-spacing: 0.105em;
  text-transform: uppercase;
}

.overline {
  display: flex;
  align-items: center;
  gap: 8px;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #529875;
  box-shadow: 0 0 0 3px #dbe7d5;
}

h1 {
  margin: 18px 0 13px;
  font-size: clamp(34px, 4.2vw, 46px);
  line-height: 1.23;
  letter-spacing: -0.055em;
  font-weight: 720;
  color: #20362c;
}

h1 span {
  color: #307663;
}

.intro-description,
.section-description {
  color: #737e75;
  line-height: 1.8;
  font-size: 13px;
}

.intro-actions {
  display: flex;
  gap: 10px;
  margin-top: 22px;
}

.primary-action,
.secondary-action {
  min-height: 36px;
  padding: 0 15px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 620;
}

.primary-action {
  border-color: var(--green-dark);
  background: var(--green-dark);
  color: white;
}

.primary-action:hover,
.primary-action:focus-visible {
  border-color: #28644f;
  background: #28644f;
  color: white;
}

.secondary-action {
  border-color: #d7ddd1;
  background: rgba(255, 255, 255, 0.74);
  color: #405349;
}

.secondary-action:hover,
.secondary-action:focus-visible {
  border-color: #a6b9aa;
  background: white;
  color: var(--green-dark);
}

.action-plus {
  margin-right: 5px;
  font-size: 15px;
}

.workflow {
  position: relative;
  align-self: stretch;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 26px 35px 22px 30px;
  overflow: hidden;
  background:
    radial-gradient(ellipse at 75% 8%, rgba(216, 230, 169, 0.56), transparent 41%),
    linear-gradient(150deg, rgba(241, 244, 234, 0), rgba(226, 235, 218, 0.74));
}

.workflow-label,
.workflow-note {
  position: relative;
  z-index: 1;
  margin: 0;
  color: #68786d;
  font-size: 12px;
}

.workflow-label {
  padding-left: 6px;
}

.workflow-steps {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin-top: 18px;
}

.workflow-step {
  display: grid;
  min-width: 67px;
  justify-items: center;
  gap: 9px;
  color: #52665b;
  font-size: 12px;
}

.step-icon {
  position: relative;
  width: 51px;
  height: 58px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  border: 1px solid #dce2d5;
  border-radius: 7px;
  background: #f9faf5;
  box-shadow: 0 7px 16px rgba(49, 71, 50, 0.08);
}

.deck-icon i {
  position: absolute;
  width: 24px;
  height: 33px;
  border: 1px solid #9cba9d;
  border-radius: 2px;
  background: #f9fbf5;
}

.deck-icon i:first-child {
  transform: translate(-5px, -4px) rotate(-8deg);
}

.deck-icon i:nth-child(2) {
  transform: translate(1px, -1px) rotate(4deg);
}

.deck-icon i:last-child {
  transform: translate(4px, 4px);
  background: #dfebc8;
}

.page-icon {
  flex-direction: column;
}

.page-icon i {
  width: 24px;
  height: 4px;
  border-radius: 3px;
  background: #b3c9a3;
}

.page-icon i:first-child {
  width: 32px;
  height: 28px;
  border: 1px solid #c9d7ba;
  background: linear-gradient(160deg, #e9f0dc 0 35%, #fafbf6 35% 100%);
}

.archive-icon {
  flex-direction: column;
}

.archive-icon i {
  width: 25px;
  height: 22px;
  border: 1px solid #b1c9a5;
  border-radius: 3px;
  background: #f7f9f3;
}

.archive-icon i:last-child {
  position: absolute;
  width: 18px;
  height: 17px;
  right: 7px;
  bottom: 8px;
  background: #dce9cb;
}

.step-connector {
  flex: 1;
  height: 1px;
  margin-top: 28px;
  background: #bdcbbb;
}

.workflow-note {
  margin: 21px 0 0 6px;
}

.workflow-note span {
  margin-right: 4px;
  color: #438067;
}

.workflow-watermark {
  position: absolute;
  right: 9px;
  bottom: -72px;
  color: rgba(102, 136, 111, 0.07);
  font-family: Georgia, 'Times New Roman', serif;
  font-size: 220px;
  line-height: 1;
  font-weight: 700;
  user-select: none;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 13px;
  margin-top: 17px;
}

.stat-card {
  position: relative;
  display: grid;
  min-height: 107px;
  align-content: center;
  grid-template-columns: 1fr auto;
  grid-template-rows: auto auto;
  padding: 17px 20px;
  border: 1px solid #e8eae4;
  border-radius: 12px;
  background: var(--paper);
}

.stat-label,
.stat-note {
  color: #778078;
  font-size: 12px;
}

.stat-number {
  grid-column: 2;
  grid-row: 1 / 3;
  align-self: center;
  padding-right: 5px;
  color: #2b4e3e;
  font-size: 31px;
  font-weight: 650;
  letter-spacing: -0.055em;
  font-variant-numeric: tabular-nums;
}

.stat-note {
  margin-top: 7px;
  color: #667069;
  font-size: 12px;
}

.stat-card-accent {
  border-color: #e2e8d8;
  background: #f0f3e9;
}

.projects-section {
  margin-top: 43px;
}

.section-heading {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 22px;
  margin-bottom: 20px;
}

.section-kicker {
  margin-bottom: 8px;
  color: #819087;
  font-size: 12px;
}

h2 {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 0;
  color: #28332d;
  font-size: 21px;
  font-weight: 690;
  letter-spacing: -0.035em;
}

.project-count {
  display: grid;
  min-width: 22px;
  height: 22px;
  place-items: center;
  border-radius: 7px;
  background: #e8ece3;
  color: #778277;
  font-size: 12px;
  font-weight: 640;
  letter-spacing: 0;
}

.section-description {
  margin-top: 6px;
  font-size: 12px;
}

.section-actions {
  display: flex;
  gap: 8px;
  padding-bottom: 3px;
}

.projects-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 13px;
}

.project-card {
  min-width: 0;
  min-height: 174px;
  padding: 17px 17px 14px;
  border: 1px solid #e6e9e2;
  border-radius: 12px;
  outline: none;
  background: var(--paper);
  cursor: pointer;
  transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}

.project-card:hover,
.project-card:focus-visible {
  transform: translateY(-2px);
  border-color: #bed1c0;
  box-shadow: 0 9px 24px rgba(43, 63, 46, 0.07);
}

.project-card:focus-visible {
  box-shadow: 0 0 0 3px rgba(47, 112, 83, 0.19);
}

.project-card-top,
.project-card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.project-card-top {
  min-height: 30px;
}

.project-icon {
  display: flex;
  width: 32px;
  height: 32px;
  align-items: center;
  justify-content: center;
  gap: 2px;
  border-radius: 9px;
  background: #e8efe3;
}

.project-icon span {
  width: 5px;
  height: 15px;
  border-radius: 2px;
  background: #93b497;
}

.project-icon span:first-child {
  height: 10px;
  background: #bed29d;
}

.project-icon span:last-child {
  height: 19px;
  background: #487f69;
}

.project-tone-1 {
  background: #eeefe3;
}

.project-tone-1 span:first-child {
  background: #d6b968;
}

.project-tone-1 span:last-child {
  background: #698667;
}

.project-tone-2 {
  background: #e8eaf0;
}

.project-tone-2 span:first-child {
  background: #aebade;
}

.project-tone-2 span:last-child {
  background: #6f819e;
}

.project-card :deep(.el-tag) {
  border: none;
  border-radius: 5px;
  font-size: 12px;
}

.project-name {
  overflow: hidden;
  margin: 16px 0 6px;
  color: #303a33;
  font-size: 14px;
  font-weight: 670;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-description {
  display: -webkit-box;
  min-height: 32px;
  overflow: hidden;
  margin: 0;
  color: #606d64;
  font-size: 12px;
  line-height: 1.65;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.project-card-footer {
  margin-top: 12px;
  padding-top: 11px;
  border-top: 1px solid #eef0ea;
}

.project-owner {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 6px;
  overflow: hidden;
  color: #777f77;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.owner-mark {
  flex: 0 0 auto;
  width: 19px;
  height: 19px;
  font-size: 12px;
}

.project-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 8px;
}

.open-project {
  padding: 3px 0;
  border: 0;
  background: transparent;
  color: #446c54;
  font: inherit;
  font-size: 12px;
  font-weight: 620;
  cursor: pointer;
}

.open-project:hover,
.open-project:focus-visible {
  color: #1c4739;
  text-decoration: underline;
}

.delete-project {
  padding: 3px 0 3px 4px;
  border: 0;
  background: transparent;
  color: #a17c76;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}

.delete-project:hover,
.delete-project:focus-visible {
  color: #99483b;
  text-decoration: underline;
}

.empty-state {
  display: grid;
  min-height: 173px;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 19px;
  padding: 23px 25px;
  border: 1px dashed #d6ddd2;
  border-radius: 12px;
  background: #f9faf6;
}

.empty-mark {
  display: flex;
  width: 44px;
  height: 44px;
  align-items: center;
  justify-content: center;
  gap: 3px;
  border-radius: 11px;
  background: #edf1e7;
}

.empty-mark i {
  width: 6px;
  height: 17px;
  border: 1px solid #96af94;
  border-radius: 2px;
}

.empty-mark i:first-child {
  height: 12px;
}

.empty-mark i:last-child {
  height: 21px;
  background: #dce8d2;
}

.empty-state h3 {
  margin: 0;
  color: #39483d;
  font-size: 13px;
  font-weight: 660;
}

.empty-state p,
.dialog-hint {
  margin: 6px 0 0;
  color: #818a81;
  font-size: 12px;
  line-height: 1.7;
}

.empty-actions {
  display: grid;
  gap: 5px;
  justify-items: center;
}

.join-link {
  color: #698271;
  font-size: 12px;
}

.dialog-hint {
  margin: -9px 0 18px;
}

.invite-input {
  letter-spacing: 0.2em;
}

.invite-input :deep(input) {
  font-size: 17px;
  font-weight: 650;
  letter-spacing: 0.28em;
}

@media (max-width: 860px) {
  .main-content {
    padding-inline: 22px;
  }

  .topbar {
    padding-inline: 22px;
  }

  .intro-panel {
    grid-template-columns: 1fr 0.8fr;
  }

  .intro-copy {
    padding-inline: 29px;
  }

  .workflow {
    padding-inline: 18px;
  }

  .workflow-steps {
    gap: 4px;
  }

  .workflow-step {
    min-width: 59px;
    font-size: 12px;
  }

  .projects-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 620px) {
  .topbar {
    height: 64px;
    padding-inline: 17px;
  }

  .tasks-link {
    margin-right: 12px;
    font-size: 13px;
  }

  .account-name, .account-caret {
    display: none;
  }

  .main-content {
    padding: 18px 16px 44px;
  }

  .intro-panel {
    grid-template-columns: 1fr;
    border-radius: 13px;
  }

  .intro-copy {
    padding: 28px 23px 24px;
  }

  h1 {
    margin: 15px 0 11px;
    font-size: 35px;
  }

  .intro-description {
    font-size: 12px;
  }

  .desktop-break {
    display: none;
  }

  .intro-actions {
    margin-top: 18px;
  }

  .workflow {
    min-height: 162px;
    padding: 17px 20px;
    border-top: 1px solid #e0e6d9;
  }

  .workflow-steps {
    max-width: 340px;
    margin-top: 13px;
  }

  .workflow-note {
    margin-top: 12px;
  }

  .step-icon {
    width: 41px;
    height: 46px;
  }

  .step-connector {
    margin-top: 23px;
  }

  .stats-grid {
    gap: 7px;
    margin-top: 10px;
  }

  .stat-card {
    min-height: 88px;
    padding: 11px 10px;
    border-radius: 9px;
  }

  .stat-label {
    font-size: 12px;
  }

  .stat-number {
    padding-right: 1px;
    font-size: 25px;
  }

  .stat-note {
    max-width: 96px;
    font-size: 12px;
    line-height: 1.5;
  }

  .projects-section {
    margin-top: 32px;
  }

  .section-heading {
    align-items: flex-start;
    flex-direction: column;
    gap: 13px;
    margin-bottom: 14px;
  }

  .section-actions {
    width: 100%;
  }

  .section-actions .el-button {
    flex: 1;
    margin: 0;
  }

  .projects-grid {
    grid-template-columns: 1fr;
    gap: 9px;
  }

  .project-card {
    min-height: 163px;
  }

  .empty-state {
    grid-template-columns: auto 1fr;
    gap: 12px;
    padding: 20px 17px;
  }

  .empty-state p {
    font-size: 12px;
  }

  .empty-actions {
    grid-column: 1 / -1;
    width: 100%;
    justify-items: stretch;
  }

  .empty-actions .el-button {
    margin: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .project-card {
    transition: none;
  }
}
</style>
