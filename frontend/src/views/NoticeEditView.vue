<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { announcementsApi } from '@/api/announcements'
import { useAuthStore } from '@/stores/auth'
import { extractApiError } from '@/utils/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const loading = ref(true)
const submitting = ref('')
const error = ref('')
const successMessage = ref('')
const announcementId = ref<number | null>(null)
const status = ref<'draft' | 'published' | 'expired'>('draft')

const isNew = computed(() => !route.params.id)
const isAdmin = computed(() => Boolean(auth.user && (auth.user.role === 'admin' || auth.user.role === 'root')))
const form = ref({
  title: '',
  content: '',
  priority: 0,
})

const canSubmit = computed(() => Boolean(form.value.title.trim() && form.value.content.trim()))

async function loadAnnouncement() {
  if (!isNew.value && isAdmin.value) {
    try {
      const data = (await announcementsApi.adminGet(Number(route.params.id))).data
      announcementId.value = data.id
      status.value = data.status
      form.value.title = data.title
      form.value.content = data.content
      form.value.priority = data.priority
    } catch (cause) {
      error.value = extractApiError(cause, '公告加载失败')
    }
  }
  loading.value = false
}

function payload() {
  return {
    title: form.value.title.trim(),
    content: form.value.content.trim(),
    priority: Number(form.value.priority) || 0,
  }
}

async function persist() {
  if (announcementId.value) {
    await announcementsApi.update(announcementId.value, payload())
    return announcementId.value
  }
  const created = (await announcementsApi.create(payload())).data
  announcementId.value = created.id
  status.value = created.status
  return created.id
}

async function saveDraft() {
  if (!canSubmit.value) return
  submitting.value = 'save'
  error.value = ''
  successMessage.value = ''
  try {
    await persist()
    successMessage.value = '公告已保存为草稿'
  } catch (cause) {
    error.value = extractApiError(cause, '公告保存失败')
  } finally {
    submitting.value = ''
  }
}

async function saveAndPublish() {
  if (!canSubmit.value) return
  submitting.value = 'publish'
  error.value = ''
  successMessage.value = ''
  try {
    const id = await persist()
    await announcementsApi.publish(id)
    await router.push(`/posts/${id}`)
  } catch (cause) {
    error.value = extractApiError(cause, '公告发布失败')
  } finally {
    submitting.value = ''
  }
}

async function withdraw() {
  if (!announcementId.value) return
  submitting.value = 'withdraw'
  error.value = ''
  try {
    await announcementsApi.withdraw(announcementId.value)
    status.value = 'draft'
    successMessage.value = '公告已撤回为草稿'
  } catch (cause) {
    error.value = extractApiError(cause, '撤回失败')
  } finally {
    submitting.value = ''
  }
}

onMounted(loadAnnouncement)
</script>

<template>
  <main class="page-shell">
    <div class="page-container max-w-3xl">
      <div v-if="!isAdmin" class="glass-card p-12 text-center">
        <p class="text-xl font-semibold text-slate-600">仅管理员可以发布/编辑公告</p>
        <button class="btn-secondary mt-4" type="button" @click="router.push('/posts')">返回公告栏</button>
      </div>

      <div v-else-if="loading" class="glass-card p-12 text-center text-slate-500">加载中…</div>

      <template v-else>
        <div class="mb-6 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 class="section-title text-3xl">{{ isNew ? '发布公告' : '修改公告' }}</h1>
            <p class="mt-1 text-sm text-slate-500">
              公告正文按纯文本保存与展示，不支持 HTML
              <span v-if="!isNew"> · 当前状态：{{ status === 'published' ? '已发布' : status === 'expired' ? '已过期' : '草稿' }}</span>
            </p>
          </div>
          <button class="btn-secondary" type="button" @click="router.push('/posts')">取消</button>
        </div>

        <form class="glass-card p-6 space-y-5" @submit.prevent="saveAndPublish">
          <div>
            <label class="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-300">标题 <span class="text-red-500">*</span></label>
            <input v-model="form.title" class="form-control" required maxlength="200" placeholder="公告标题" />
            <p class="mt-1 text-xs text-slate-400">{{ form.title.length }} / 200</p>
          </div>

          <div>
            <label class="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-300">内容 <span class="text-red-500">*</span></label>
            <textarea
              v-model="form.content"
              class="form-control min-h-64 text-sm leading-6"
              required
              maxlength="10000"
              placeholder="在这里写公告内容，支持换行，纯文本展示"
            ></textarea>
            <p class="mt-1 text-xs text-slate-400">{{ form.content.length }} / 10000 · 纯文本</p>
          </div>

          <div>
            <label class="mb-2 block text-sm font-semibold text-slate-700 dark:text-slate-300">优先级</label>
            <input v-model.number="form.priority" class="form-control max-w-40" type="number" min="0" max="100" placeholder="0" />
            <p class="mt-1 text-xs text-slate-400">0–100，数值越大越靠前；大于 0 会在公告栏显示“置顶”标记</p>
          </div>

          <div v-if="error" class="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/60 dark:text-red-400">{{ error }}</div>
          <div v-if="successMessage" class="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-400">{{ successMessage }}</div>

          <div class="flex flex-wrap items-center gap-3 pt-2">
            <button class="btn-primary" type="submit" :disabled="!canSubmit || Boolean(submitting)">
              {{ submitting === 'publish' ? '发布中…' : '发布公告' }}
            </button>
            <button class="btn-secondary" type="button" :disabled="!canSubmit || Boolean(submitting)" @click="saveDraft">
              {{ submitting === 'save' ? '保存中…' : '保存草稿' }}
            </button>
            <button
              v-if="!isNew && status === 'published'"
              class="btn-secondary"
              type="button"
              :disabled="Boolean(submitting)"
              @click="withdraw"
            >
              撤回
            </button>
          </div>
        </form>
      </template>
    </div>
  </main>
</template>
