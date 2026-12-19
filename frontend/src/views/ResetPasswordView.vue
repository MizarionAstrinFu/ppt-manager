<template>
  <div class="auth-page">
    <!-- 左侧品牌区 -->
    <div class="brand-panel">
      <div class="brand-content">
        <div class="brand-logo">
          <div class="logo-box"><span class="brand-mark" aria-hidden="true">页</span></div>
          <div class="brand-name">
            <div class="brand-name-main">页序</div>
            <div class="brand-name-sub">PPT 协作管理器</div>
          </div>
        </div>
        <h1 class="brand-title">找回密码</h1>
        <p class="brand-subtitle">通过邮箱验证码重置你的登录密码</p>
      </div>
    </div>

    <!-- 右侧表单区 -->
    <div class="form-panel">
      <div class="form-card">
        <h2 class="form-title">重置密码</h2>
        <p class="form-hint">输入注册邮箱，获取验证码后设置新密码</p>

        <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="handleReset">
          <el-form-item prop="email">
            <el-input
              v-model="form.email"
              placeholder="注册邮箱"
              size="large"
              :prefix-icon="Message"
              clearable
            >
              <template #append>
                <el-button
                  :loading="sending"
                  :disabled="countdown > 0"
                  @click="handleSendCode"
                >
                  {{ countdown > 0 ? `${countdown}s` : '发送验证码' }}
                </el-button>
              </template>
            </el-input>
          </el-form-item>
          <el-form-item prop="code">
            <el-input
              v-model="form.code"
              placeholder="验证码"
              size="large"
              :prefix-icon="Key"
              maxlength="6"
            />
          </el-form-item>
          <el-form-item prop="new_password">
            <el-input
              v-model="form.new_password"
              type="password"
              placeholder="新密码（至少 6 位）"
              size="large"
              :prefix-icon="Lock"
              show-password
            />
          </el-form-item>
          <el-form-item prop="confirmPassword">
            <el-input
              v-model="form.confirmPassword"
              type="password"
              placeholder="确认新密码"
              size="large"
              :prefix-icon="Lock"
              show-password
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            class="submit-btn"
            :loading="loading"
            native-type="submit"
          >
            重 置 密 码
          </el-button>
        </el-form>

        <div class="form-footer">
          想起密码了？<router-link to="/login">返回登录</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Message, Lock, Key } from '@element-plus/icons-vue'
import type { FormInstance } from 'element-plus'
import { authApi } from '../api/auth'

const router = useRouter()
const formRef = ref<FormInstance>()
const loading = ref(false)
const sending = ref(false)
const countdown = ref(0)
let timer: ReturnType<typeof setInterval> | null = null

const form = reactive({ email: '', code: '', new_password: '', confirmPassword: '' })
const rules = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email' as const, message: '邮箱格式不正确', trigger: 'blur' },
  ],
  code: [{ required: true, message: '请输入验证码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    {
      validator: (_rule: any, value: string, callback: Function) => {
        if (value !== form.new_password) callback(new Error('两次密码不一致'))
        else callback()
      },
      trigger: 'blur',
    },
  ],
}

async function handleSendCode() {
  if (!form.email) return ElMessage.warning('请先输入邮箱')
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) return ElMessage.warning('邮箱格式不正确')

  sending.value = true
  try {
    await authApi.sendCode(form.email)
    ElMessage.success('验证码已发送，请查收邮件')
    countdown.value = 60
    timer = setInterval(() => {
      countdown.value--
      if (countdown.value <= 0 && timer) {
        clearInterval(timer)
        timer = null
      }
    }, 1000)
  } catch { /* handled */ } finally {
    sending.value = false
  }
}

async function handleReset() {
  if (loading.value || !(await formRef.value?.validate().catch(() => false))) return
  loading.value = true
  try {
    await authApi.resetPassword({
      email: form.email,
      code: form.code,
      new_password: form.new_password,
    })
    ElMessage.success('密码已重置，请用新密码登录')
    router.push('/login')
  } catch { /* handled */ } finally {
    loading.value = false
  }
}

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.auth-page {
  display: flex;
  min-height: 100vh;
}
.brand-panel {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  background:
    radial-gradient(ellipse at 88% 84%, rgba(198, 222, 155, 0.24), transparent 36%),
    linear-gradient(145deg, #173f34 0%, #285b49 63%, #43694e 100%);
  color: #fff;
}
.brand-content {
  max-width: 460px;
}
.brand-logo {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 40px;
}
.logo-box {
  width: 52px;
  height: 52px;
  background: #fff;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 6px;
  flex-shrink: 0;
}
.brand-name-main {
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.5px;
}
.brand-name-sub {
  font-size: 13px;
  opacity: 0.8;
  margin-top: 2px;
}
.brand-title {
  font-size: 40px;
  line-height: 1.25;
  font-weight: 700;
  margin: 0 0 16px;
}
.brand-subtitle {
  font-size: 16px;
  opacity: 0.85;
  margin: 0;
}
.form-panel {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px;
  background: #fff;
}
.form-card {
  width: 100%;
  max-width: 360px;
}
.form-title {
  font-size: 28px;
  font-weight: 700;
  margin: 0 0 8px;
  color: #1f2937;
}
.form-hint {
  font-size: 14px;
  color: #626c67;
  margin: 0 0 28px;
}
.submit-btn {
  width: 100%;
  margin-top: 4px;
  font-weight: 600;
  letter-spacing: 2px;
}
.form-footer {
  margin-top: 24px;
  text-align: center;
  font-size: 14px;
  color: #6b7280;
}
.form-footer a {
  color: #266550;
  text-decoration: none;
  font-weight: 600;
}

@media (max-width: 768px) {
  .brand-panel {
    display: none;
  }
  .form-card::before {
    content: "页序  ·  PPT 协作管理器";
    display: block;
    margin-bottom: 28px;
    color: #276b52;
    font-weight: 700;
  }
  .form-panel {
    padding: 24px;
  }
}
</style>
