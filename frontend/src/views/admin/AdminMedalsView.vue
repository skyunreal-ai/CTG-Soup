<script setup lang="ts">
import { onMounted, ref } from 'vue'
import http from '@/api/http'
import { extractApiError } from '@/utils/auth'
import type { SearchUser } from '@/types'

interface MedalTitle {
  id: string
  name: string
  icon: string
  color: string
  condition: string
  awarded_count: number
}

const items = ref<MedalTitle[]>([])
const loading = ref(true)
const uid = ref<number | null>(null)
const selected = ref('')
const busy = ref(false)
const message = ref('')
const error = ref('')
const userQuery = ref('')
const results = ref<SearchUser[]>([])
const searching = ref(false)
const picked = ref<SearchUser | null>(null)
let timer: number | undefined

function scheduleSearch() {
  picked.value = null
  uid.value = null
  window.clearTimeout(timer)
  const value = userQuery.value.trim()
  if (!value) {
    results.value = []
    return
  }
  timer = window.setTimeout(() => { void searchUsers(value) }, 300)
}

async function searchUsers(value: string) {
  searching.value = true
  try {
    const { data } = await http.get('/search/users', { params: { q: value, page: 1, page_size: 8 } })
    results.value = data.items || []
  } catch {
    results.value = []
  } finally {
    searching.value = false
  }
}

function pickUser(user: SearchUser) {
  picked.value = user
  uid.value = user.uid
  userQuery.value = `${user.nickname}（UID ${user.uid}）`
  results.value = []
  error.value = ''
}

function onUidInput() {
  picked.value = null
  userQuery.value = ''
  results.value = []
}

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/admin/titles')
    items.value = data.items || []
  } catch (reason) {
    error.value = extractApiError(reason, '纪念章加载失败')
  } finally {
    loading.value = false
  }
}

async function grant() {
  if (!uid.value || !selected.value) {
    error.value = '请填写用户 UID 并选择一枚纪念章'
    return
  }
  busy.value = true
  error.value = ''
  message.value = ''
  try {
    const { data } = await http.post('/admin/titles/grant', { uid: uid.value, title_id: selected.value })
    message.value = `已向 UID ${data.uid} 发放「${data.name}」，站内信与邮件已发送`
    await load()
  } catch (reason) {
    error.value = extractApiError(reason, '发放失败')
  } finally {
    busy.value = false
  }
}

async function revoke(item: MedalTitle) {
  if (!uid.value) {
    error.value = '请先填写要收回称号的用户 UID'
    return
  }
  busy.value = true
  error.value = ''
  message.value = ''
  try {
    await http.post('/admin/titles/revoke', { uid: uid.value, title_id: item.id })
    message.value = `已收回 UID ${uid.value} 的「${item.name}」`
    await load()
  } catch (reason) {
    error.value = extractApiError(reason, '收回失败')
  } finally {
    busy.value = false
  }
}

onMounted(() => { void load() })
</script>

<template>
  <main class="page-shell">
    <div class="page-container max-w-5xl py-8">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <router-link to="/admin" class="text-xs font-bold text-blue-600 hover:underline dark:text-blue-400">← 返回管理后台</router-link>
          <h1 class="mt-2 text-2xl font-black text-slate-900 dark:text-white">纪念章发放</h1>
          <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">这些称号不由系统自动解锁，由管理员按条件评选后发放；发放时会同时发送站内信和邮件。</p>
        </div>
      </header>

      <section class="surface-card mt-6 p-5">
        <h2 class="text-lg font-bold text-slate-900 dark:text-white">发放 / 收回</h2>
        <div class="mt-4 flex flex-wrap items-end gap-3">
          <div class="relative text-sm text-slate-600 dark:text-slate-300">
            <span>查找用户（UID / 昵称）</span>
            <input
              v-model="userQuery"
              class="input mt-1 block w-60"
              type="text"
              placeholder="输入 UID 或昵称"
              @input="scheduleSearch"
            />
            <div v-if="searching" class="absolute left-0 top-full z-20 mt-1 w-72 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-500 shadow-lg dark:border-neutral-700 dark:bg-neutral-900 dark:text-slate-400">搜索中…</div>
            <div v-else-if="results.length" class="absolute left-0 top-full z-20 mt-1 w-72 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg dark:border-neutral-700 dark:bg-neutral-900">
              <button
                v-for="user in results"
                :key="user.uid"
                type="button"
                class="flex w-full items-center gap-2 px-3 py-2 text-left hover:bg-slate-50 dark:hover:bg-neutral-800"
                @click="pickUser(user)"
              >
                <img v-if="user.avatar_url" :src="user.avatar_url" alt="" class="h-7 w-7 rounded-full object-cover" />
                <span v-else class="flex h-7 w-7 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">{{ user.nickname.slice(0, 1) || 'U' }}</span>
                <span class="min-w-0">
                  <strong class="block truncate text-xs text-slate-900 dark:text-white">{{ user.nickname }}</strong>
                  <small class="block truncate text-[11px] text-slate-500">@{{ user.username }} · UID {{ user.uid }}</small>
                </span>
              </button>
            </div>
          </div>
          <label class="text-sm text-slate-600 dark:text-slate-300">用户 UID
            <input v-model.number="uid" class="input mt-1 block w-32" type="number" min="1" placeholder="例如 1" @input="onUidInput" />
          </label>
          <label class="text-sm text-slate-600 dark:text-slate-300">纪念章
            <select v-model="selected" class="input mt-1 block w-56">
              <option value="">请选择</option>
              <option v-for="item in items" :key="item.id" :value="item.id">{{ item.icon }} {{ item.name }}</option>
            </select>
          </label>
          <button class="btn-primary" type="button" :disabled="busy" @click="grant">发放</button>
        </div>
        <p v-if="message" class="mt-3 text-sm text-emerald-600">{{ message }}</p>
        <p v-if="error" class="mt-3 text-sm text-red-600">{{ error }}</p>
      </section>

      <div v-if="loading" class="py-12 text-center text-sm text-slate-500">纪念章加载中…</div>
      <div v-else class="mt-5 grid gap-3 sm:grid-cols-2">
        <article v-for="item in items" :key="item.id" class="surface-card p-4">
          <div class="flex items-start justify-between gap-3">
            <p class="text-base font-bold text-slate-900 dark:text-white">{{ item.icon }} {{ item.name }}</p>
            <span class="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-500 dark:bg-neutral-800 dark:text-slate-400">{{ item.awarded_count }} 人</span>
          </div>
          <p class="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">{{ item.condition }}</p>
          <button class="btn-secondary mt-3 text-xs" type="button" :disabled="busy" @click="revoke(item)">收回该 UID 的这枚章</button>
        </article>
      </div>
    </div>
  </main>
</template>
