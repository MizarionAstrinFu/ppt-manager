<template>
  <div class="task-assign">
    <div class="page-header">
      <div>
        <el-button text @click="$router.back()">← 返回</el-button>
        <h2 style="display: inline">分配任务</h2>
      </div>
      <el-button type="primary" plain @click="previewDialog?.open()">预览底板 PDF</el-button>
    </div>

    <el-form :model="form" :rules="rules" ref="formRef" label-width="100px" style="max-width: 600px">
      <el-form-item label="任务标题" prop="title">
        <el-input v-model="form.title" placeholder="如：修改第三页配色方案" />
      </el-form-item>
      <el-form-item label="分配给" prop="assigned_to">
        <el-select v-model="form.assigned_to" placeholder="选择成员或公开任务" style="width: 100%">
          <el-option label="公开任务（谁都可以做）" :value="0" />
          <el-option
            v-for="m in members"
            :key="m.user_id"
            :label="m.username"
            :value="m.user_id"
          />
        </el-select>
        <div class="form-tip" v-if="form.assigned_to === 0">公开任务会出现在所有成员的任务列表里，谁都可以做</div>
      </el-form-item>
      <el-form-item label="操作类型" prop="edit_type">
        <el-radio-group v-model="form.edit_type">
          <el-radio value="edit">编辑已有页</el-radio>
          <el-radio value="insert">插入新页</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="页码" prop="page_numbers" v-if="form.edit_type === 'edit'">
        <el-select
          v-model="selectedPages"
          multiple
          filterable
          placeholder="选择要编辑的页（可按标题搜索）"
          style="width: 100%"
          :loading="slidesLoading"
        >
          <el-option
            v-for="s in slides"
            :key="s.index"
            :label="`第${s.index}页${s.title ? '：' + s.title : '（图片页/无文字）'}`"
            :value="s.index"
          />
        </el-select>
        <div class="form-tip">可按标题搜索，支持多选（封面页也算第 1 页）</div>
      </el-form-item>
      <el-form-item label="插入位置" prop="insert_position" v-if="form.edit_type === 'insert'">
        <el-input-number v-model="form.insert_position!" :precision="0" :min="0" :max="slides.length" />
        <div class="form-tip">0=最前面，N=第N页之后，最大 {{ slides.length }}（末尾）</div>
      </el-form-item>
      <el-form-item label="修改说明">
        <el-input v-model="form.instructions" type="textarea" :rows="4" placeholder="详细描述需要修改的内容" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">创建任务</el-button>
      </el-form-item>
    </el-form>

    <PreviewDialog ref="previewDialog" :project-id="projectId" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PreviewDialog from '../components/PreviewDialog.vue'
import { ElMessage } from 'element-plus'
import type { FormInstance } from 'element-plus'
import { projectApi, type Member } from '../api/projects'
import { taskApi } from '../api/tasks'

const route = useRoute()
const router = useRouter()
const projectId = Number(route.params.id)
const formRef = ref<FormInstance>()
const submitting = ref(false)
const members = ref<Member[]>([])
const slides = ref<{ index: number; title: string }[]>([])
const slidesLoading = ref(false)
const selectedPages = ref<number[]>([])
const previewDialog = ref<InstanceType<typeof PreviewDialog>>()

const form = reactive({
  title: '',
  assigned_to: null as number | null,
  edit_type: 'edit',
  page_numbers: '',
  insert_position: 0 as number | null,
  instructions: '',
})

const rules = {
  title: [{ required: true, message: '请输入任务标题', trigger: 'blur' }],
  assigned_to: [{ required: true, message: '请选择成员', trigger: 'change' }],
  edit_type: [{ required: true, message: '请选择操作类型', trigger: 'change' }],
}

onMounted(async () => {
  slidesLoading.value = true
  try {
    const [memRes, slideRes] = await Promise.all([
      projectApi.getMembers(projectId),
      projectApi.getSlideTitles(projectId),
    ])
    members.value = memRes.data
    slides.value = slideRes.data.slides
  } catch { /* handled */ } finally {
    slidesLoading.value = false
  }
})

async function handleSubmit() {
  if (submitting.value || !(await formRef.value?.validate().catch(() => false))) return
  if (form.edit_type === 'insert' && !Number.isInteger(form.insert_position)) {
    return ElMessage.warning('请选择插入位置')
  }
  if (form.assigned_to === null) return
  if (form.edit_type === 'edit' && selectedPages.value.length === 0) {
    return ElMessage.warning('请选择要编辑的页码')
  }

  const isPublic = form.assigned_to === 0
  submitting.value = true
  try {
    const pageNumbers = selectedPages.value.sort((a, b) => a - b).join(',')
    await taskApi.create(projectId, {
      assigned_to: isPublic ? null : form.assigned_to,
      is_public: isPublic,
      title: form.title,
      page_numbers: form.edit_type === 'edit' ? pageNumbers : '1',
      edit_type: form.edit_type,
      insert_position: form.edit_type === 'insert' ? form.insert_position : null,
      instructions: form.instructions,
    })
    ElMessage.success('任务创建成功')
    router.push(`/project/${projectId}`)
  } catch { /* handled */ } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.task-assign {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px;
}
.page-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 24px;
}
.form-tip {
  font-size: 12px;
  color: #999;
  margin-top: 4px;
}
</style>
