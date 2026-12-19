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
        <h1 class="brand-title">团队 PPT 协作，<br />从此不再混乱</h1>
        <p class="brand-subtitle">任务下发 · 按页提交 · 自动合并 · 版本归档</p>
        <ul class="brand-features">
          <li><span>✓</span> 精确到页的任务分配</li>
          <li><span>✓</span> 只需提交分配给你的页面</li>
          <li><span>✓</span> 每版归档，随时回滚</li>
          <li><span>✓</span> 在线预览底稿，核对页码</li>
        </ul>
      </div>
    </div>

    <!-- 右侧表单区 -->
    <div class="form-panel">
      <div class="form-card">
        <h2 class="form-title">登录</h2>
        <p class="form-hint">欢迎回来，请输入账号密码</p>

        <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="handleLogin">
          <el-form-item prop="email">
            <el-input
              v-model="form.email"
              placeholder="邮箱" autocomplete="username"
              size="large"
              :prefix-icon="Message"
              clearable
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="密码" autocomplete="current-password"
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
            登 录
          </el-button>
        </el-form>

        <div class="form-footer">
          <span>还没有账号？<router-link to="/register">立即注册</router-link></span>
          <span style="margin-left: 12px"><router-link to="/reset-password">忘记密码</router-link></span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Message, Lock } from '@element-plus/icons-vue'
import type { FormInstance } from 'element-plus'
import { authApi } from '../api/auth'
import { useUserStore } from '../stores/user'

const router = useRouter()
const userStore = useUserStore()
const formRef = ref<FormInstance>()
const loading = ref(false)

const form = reactive({ email: '', password: '' })
const rules = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email' as const, message: '邮箱格式不正确', trigger: 'blur' },
  ],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  if (loading.value || !(await formRef.value?.validate().catch(() => false))) return
  loading.value = true
  try {
    const tokenRes = await authApi.login({ email: form.email, password: form.password })
    const token = tokenRes.data.access_token
    localStorage.setItem('token', token)

    const userRes = await authApi.getMe()
    userStore.setLogin(userRes.data, token)
    ElMessage.success('登录成功')
    router.push('/')
  } catch {
    // 错误已在拦截器中处理
  } finally {
    loading.value = false
  }
}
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
  margin: 0 0 40px;
}
.brand-features {
  list-style: none;
  padding: 0;
  margin: 0;
}
.brand-features li {
  font-size: 15px;
  line-height: 2.2;
  opacity: 0.92;
}
.brand-features li span {
  display: inline-block;
  margin-right: 10px;
  color: #a7f3d0;
  font-weight: 700;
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
