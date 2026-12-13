<template>
  <main class="page-shell">
    <div class="page-container py-8">
      <header class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="section-title text-2xl">LTDA 镜像管理</h1>
          <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">抓取状态、映射开关、比赛页上下架、排行榜推荐开关。</p>
        </div>
        <div class="flex gap-2">
          <button class="btn-primary text-sm" :disabled="syncing" @click="runSync(false)">{{ syncing ? '同步中…' : '增量同步' }}</button>
          <button class="btn-secondary text-sm" :disabled="syncing" @click="runSync(true)">全量同步</button>
        </div>
      </header>

      <section class="mt-5 grid gap-4 sm:grid-cols-2">
        <label class="surface-card flex items-center justify-between gap-4 p-4">
          <div>
            <p class="font-bold">开启 /ltda 海龟汤映射</p>
            <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">关闭后前台 /ltda 与详情页立即 404，数据保留。</p>
          </div>
          <input class="h-5 w-5 accent-blue-600" type="checkbox" :checked="settings.soup_enabled" @change="toggle('soup_enabled', ($event.target as HTMLInputElement).checked)">
        </label>
        <label class="surface-card flex items-center justify-between gap-4 p-4">
          <div>
            <p class="font-bold">参与 CTG 排行推荐</p>
            <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">开启后总榜上方展示 LTDA 推荐区，并带 LTDA 角标。</p>
          </div>
          <input class="h-5 w-5 accent-blue-600" type="checkbox" :checked="settings.ranking_enabled" @change="toggle('ranking_enabled', ($event.target as HTMLInputElement).checked)">
        </label>
      </section>

      <section class="surface-card mt-4 p-4 text-sm">
        <p>抓取状态：<b>{{ statusLabel }}</b> · 进度 {{ status.done || 0 }}/{{ status.total || 0 }} · 新增 {{ status.added || 0 }} · 更新 {{ status.updated || 0 }} · 失败 {{ status.failed || 0 }}</p>
        <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">海龟汤 {{ counts.soup || 0 }} 篇 / 比赛页 {{ counts.competition || 0 }} 篇</p>
      </section>

      <div class="mt-5 flex flex-wrap items-center gap-3">
        <button class="rounded-full border px-4 py-1.5 text-sm" :class="tab === 'competition' ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-300 text-slate-600 dark:border-slate-600 dark:text-slate-300'" @click="switchTab('competition')">比赛页面</button>
        <button class="rounded-full border px-4 py-1.5 text-sm" :class="tab === 'soup' ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-300 text-slate-600 dark:border-slate-600 dark:text-slate-300'" @click="switchTab('soup')">海龟汤页面</button>
        <input v-model="keyword" class="glass-control ml-auto w-48 rounded-lg px-3 py-1.5 text-sm" placeholder="搜索标题" @keyup.enter="loadPages">
      </div>

      <div class="surface-card mt-3 overflow-x-auto p-0">
        <table class="w-full min-w-[560px] text-left text-sm">
          <thead class="bg-slate-50 text-xs text-slate-500 dark:bg-slate-800/70">
            <tr><th class="px-3 py-2">页面</th><th class="px-3 py-2">标题</th><th class="px-3 py-2">状态</th><th class="px-3 py-2 text-right">操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in pages" :key="row.slug" class="border-t border-slate-100 dark:border-slate-800">
              <td class="px-3 py-2 font-mono text-xs">{{ row.slug }}</td>
              <td class="px-3 py-2">{{ row.title }}</td>
              <td class="px-3 py-2">
                <span :class="row.published ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'">{{ row.published ? '已发布' : '已下架' }}</span>
              </td>
              <td class="px-3 py-2 text-right">
                <button class="btn-secondary px-3 py-1 text-xs" @click="togglePublish(row)">{{ row.published ? '下架' : '发布' }}</button>
              </td>
            </tr>
            <tr v-if="!pages.length"><td colspan="4" class="px-3 py-8 text-center text-slate-400">暂无数据</td></tr>
          </tbody>
        </table>
      </div>
      <p v-if="message" class="mt-3 text-sm text-blue-600 dark:text-blue-400">{{ message }}</p>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ltdaApi, type LtdaPageSummary } from '@/api/ltda'

const settings = ref<Record<string, boolean>>({ soup_enabled: true, ranking_enabled: false })
const status = ref<Record<string, any>>({})
const counts = ref<Record<string, number>>({})
const pages = ref<LtdaPageSummary[]>([])
const tab = ref<'competition' | 'soup'>('competition')
const keyword = ref('')
const syncing = ref(false)
const message = ref('')

const statusLabel = computed(() => ({ running: '同步中', success: '已完成', failed: '失败', idle: '空闲' } as Record<string, string>)[String(status.value.state || 'idle')] || '空闲')

async function loadOverview() {
  const data = await ltdaApi.adminOverview()
  settings.value = { ...settings.value, ...data.settings }
  status.value = data.status || {}
  counts.value = data.counts || {}
}

async function loadPages() {
  const data = await ltdaApi.adminPages({ section: tab.value, q: keyword.value.trim(), page_size: 100 })
  pages.value = data.items
}

async function toggle(key: string, value: boolean) {
  const data = await ltdaApi.setSettings({ [key]: value })
  settings.value = { ...settings.value, ...data.settings }
  message.value = '设置已保存'
}

async function togglePublish(row: LtdaPageSummary) {
  await ltdaApi.setPublish(row.slug, !row.published)
  row.published = !row.published
  message.value = `${row.slug} 已${row.published ? '发布' : '下架'}`
}

async function runSync(full: boolean) {
  syncing.value = true
  try {
    const res = await ltdaApi.sync(full)
    message.value = res.message
  } finally {
    syncing.value = false
    setTimeout(() => { void loadOverview().then(loadPages) }, 1500)
  }
}

function switchTab(next: 'competition' | 'soup') {
  tab.value = next
  void loadPages()
}

onMounted(() => { void loadOverview(); void loadPages() })
</script>
