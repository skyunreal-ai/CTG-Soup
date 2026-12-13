<template>
  <main class="page-shell">
    <div class="page-container py-8">
      <header class="glass-panel relative overflow-hidden px-5 py-8 sm:px-8">
        <div class="pointer-events-none absolute -right-16 -top-20 h-56 w-56 rounded-full bg-blue-400/15 blur-3xl" aria-hidden="true"></div>
        <div class="relative z-10">
          <p class="flex flex-wrap items-center gap-2 text-xs font-bold tracking-wide text-slate-500 dark:text-slate-400">
            <span class="rounded-md bg-slate-900 px-1.5 py-0.5 text-[10px] font-black tracking-widest text-white dark:bg-white dark:text-slate-900">LTDA</span>
            小乌龟侦探社 · 若有侵权请联系 QQ 3775359187，我们将会积极配合
          </p>
          <h1 class="section-title mt-3 text-3xl sm:text-4xl">海龟汤鉴赏</h1>
          <p class="mt-2 max-w-2xl text-sm leading-6 text-slate-600 dark:text-slate-300">
            内容来自 <a class="font-semibold text-blue-600 hover:underline dark:text-blue-400" href="https://ltda.wikidot.com/" target="_blank" rel="noopener">ltda.wikidot.com</a>，由本站抓取重排，作者与原文链接均保留。评分为本站换算分：<b>1 星 = 2 分</b>。
          </p>
        </div>
      </header>

      <div class="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center">
        <form class="relative flex-1" @submit.prevent="search">
          <MagnifyingGlassIcon class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
          <input v-model="keyword" class="glass-control w-full rounded-xl py-2.5 pl-9 pr-3 text-sm" type="search" placeholder="搜标题 / 标签，如 变格、红汤、2026妄想杯">
        </form>
        <div class="text-sm text-slate-500 dark:text-slate-400">共 {{ total }} 篇</div>
      </div>

      <div v-if="disabled" class="mt-10 rounded-xl border border-dashed border-slate-300 p-10 text-center dark:border-slate-700">
        <p class="text-lg font-bold">LTDA 海龟汤映射已临时关闭</p>
        <p class="mt-2 text-sm text-slate-500">稍后再来看看吧。</p>
      </div>
      <div v-else-if="loading" class="mt-5 grid gap-4" style="grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr));">
        <div v-for="n in 6" :key="n" class="h-44 animate-pulse rounded-xl bg-slate-200/50 dark:bg-slate-800/50"></div>
      </div>
      <div v-else-if="!items.length" class="mt-10 rounded-xl border border-dashed border-slate-300 p-10 text-center dark:border-slate-700">
        <p class="text-lg font-bold">没有找到相关汤</p>
        <p class="mt-2 text-sm text-slate-500">换个关键词试试。</p>
      </div>
      <div v-else class="mt-5 grid gap-4" style="grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr));">
        <router-link v-for="item in items" :key="item.slug" :to="`/ltda/${item.slug}`" class="surface-card group flex min-h-44 flex-col p-4 transition hover:-translate-y-1">
          <div class="flex items-center justify-between gap-2">
            <span class="rounded-md bg-slate-900 px-1.5 py-0.5 text-[10px] font-black tracking-widest text-white dark:bg-white dark:text-slate-900">LTDA</span>
            <span class="text-xs font-bold text-amber-600 dark:text-amber-400">{{ ratingText(item) }}</span>
          </div>
          <h2 class="mt-3 text-base font-bold leading-snug text-slate-900 group-hover:text-blue-600 dark:text-white dark:group-hover:text-blue-400">{{ item.title }}</h2>
          <p class="mt-2 line-clamp-3 text-xs leading-5 text-slate-500 dark:text-slate-400">{{ item.excerpt }}</p>
          <div class="mt-auto flex items-center justify-between pt-3 text-[11px] text-slate-400">
            <span class="truncate">{{ item.author || '佚名' }}</span>
            <span>{{ item.slug }}</span>
          </div>
        </router-link>
      </div>

      <nav v-if="totalPages > 1" class="mt-8 flex items-center justify-center gap-3">
        <button class="btn-secondary px-4 py-2 text-sm" :disabled="page <= 1" @click="go(page - 1)">上一页</button>
        <span class="text-sm text-slate-500">{{ page }} / {{ totalPages }}</span>
        <button class="btn-secondary px-4 py-2 text-sm" :disabled="page >= totalPages" @click="go(page + 1)">下一页</button>
      </nav>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { MagnifyingGlassIcon } from '@heroicons/vue/24/outline'
import { ltdaApi, type LtdaPageSummary } from '@/api/ltda'

const items = ref<LtdaPageSummary[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 24
const keyword = ref('')
const loading = ref(true)
const disabled = ref(false)

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))

function ratingText(item: LtdaPageSummary) {
  if (item.rating_stars !== null) return `${(item.rating_stars * 2).toFixed(1)} 分`
  if (item.rating_votes) return `${item.rating_votes} 人评分`
  return '暂无评分'
}

async function load() {
  loading.value = true
  try {
    const data = await ltdaApi.pages({ section: 'soup', q: keyword.value.trim(), page: page.value, page_size: pageSize })
    items.value = data.items
    total.value = data.total
    disabled.value = Boolean(data.disabled)
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  void load()
}

function go(target: number) {
  page.value = target
  void load()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(load)
</script>
