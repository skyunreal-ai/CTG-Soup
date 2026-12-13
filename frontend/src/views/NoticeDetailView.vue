<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeftIcon, ArrowUturnLeftIcon, PencilSquareIcon, TrashIcon } from '@heroicons/vue/24/outline'
import { announcementsApi } from '@/api/announcements'
import { useAuthStore } from '@/stores/auth'
import { extractApiError } from '@/utils/auth'
import { formatChinaDateTime } from '@/utils/datetime'
import type { Announcement } from '@/types'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const notice = ref<Announcement | null>(null)
const loading = ref(true)
const error = ref('')
const busy = ref(false)

const isAdmin = computed(() => Boolean(auth.user && (auth.user.role === 'admin' || auth.user.role === 'root')))
const publishedLabel = computed(() => {
  if (!notice.value) return ''
  return formatChinaDateTime(notice.value.published_at || notice.value.created_at)
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    notice.value = (await announcementsApi.get(Number(route.params.id))).data
  } catch (reason) {
    error.value = extractApiError(reason, '公告不存在或暂时不可用')
  } finally {
    loading.value = false
  }
}

async function deleteNotice() {
  if (!notice.value || !isAdmin.value || !window.confirm(`确定删除公告“${notice.value.title}”吗？`)) return
  busy.value = true
  try {
    await announcementsApi.remove(notice.value.id)
    await router.push('/posts')
  } catch (reason) {
    error.value = extractApiError(reason, '公告删除失败')
  } finally {
    busy.value = false
  }
}

async function withdrawNotice() {
  if (!notice.value || !isAdmin.value || !window.confirm('确定撤回该公告吗？撤回后前台将不再展示。')) return
  busy.value = true
  try {
    await announcementsApi.withdraw(notice.value.id)
    await router.push('/posts')
  } catch (reason) {
    error.value = extractApiError(reason, '公告撤回失败')
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <main class="page-shell">
    <div class="page-container max-w-4xl">
      <div v-if="loading" class="py-20 text-center text-slate-500">正在加载公告…</div>
      <div v-else-if="error" class="py-20 text-center">
        <p class="text-red-600">{{ error }}</p>
        <button class="btn-secondary mt-4" type="button" @click="load">重新加载</button>
      </div>
      <template v-else-if="notice">
        <article class="glass-card p-7 sm:p-9">
          <button class="mb-5 inline-flex items-center gap-1 text-sm text-blue-600 hover:underline" type="button" @click="router.push('/posts')">
            <ArrowLeftIcon class="h-4 w-4" aria-hidden="true" />返回公告栏
          </button>

          <div class="flex flex-wrap items-center gap-2 text-sm text-slate-500">
            <span class="inline-flex items-center rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-700 dark:bg-sky-950 dark:text-sky-300">
              📢 官方公告
            </span>
            <span v-if="notice.priority > 0" class="inline-flex items-center rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-950 dark:text-amber-300">
              置顶
            </span>
            <span>·</span>
            <time>{{ publishedLabel }}</time>
          </div>

          <h1 class="mt-4 break-words text-2xl font-bold sm:text-3xl text-slate-900 dark:text-white">
            {{ notice.title }}
          </h1>

          <div class="notice-body mt-6 whitespace-pre-wrap break-words">{{ notice.content }}</div>

          <div v-if="isAdmin" class="mt-8 flex flex-wrap items-center justify-end gap-3 border-t border-slate-200 pt-4 dark:border-neutral-800">
            <router-link class="btn-secondary inline-flex items-center gap-1" :to="`/posts/${notice.id}/edit`">
              <PencilSquareIcon class="h-4 w-4" aria-hidden="true" />修改
            </router-link>
            <button class="btn-secondary inline-flex items-center gap-1" type="button" :disabled="busy" @click="withdrawNotice">
              <ArrowUturnLeftIcon class="h-4 w-4" aria-hidden="true" />撤回
            </button>
            <button class="btn-danger inline-flex items-center gap-1" type="button" :disabled="busy" @click="deleteNotice">
              <TrashIcon class="h-4 w-4" aria-hidden="true" />删除
            </button>
          </div>
        </article>
      </template>
    </div>
  </main>
</template>

<style scoped>
.notice-body {
  color: #334155;
  font-size: 1rem;
  line-height: 1.8;
}

.dark .notice-body {
  color: #cbd5e1;
}
</style>
