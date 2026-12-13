<template>
  <main class="page-shell">
    <div class="page-container py-8">
      <router-link :to="isCompetition ? '/competitions' : '/ltda'" class="text-sm font-semibold text-blue-600 hover:underline dark:text-blue-400">← {{ isCompetition ? '返回比赛列表' : '返回 LTDA 汤库' }}</router-link>

      <div v-if="loading" class="mt-6 h-64 animate-pulse rounded-xl bg-slate-200/50 dark:bg-slate-800/50"></div>
      <div v-else-if="error" class="mt-6 rounded-xl border border-dashed border-slate-300 p-10 text-center dark:border-slate-700">
        <p class="text-lg font-bold">{{ error }}</p>
        <p class="mt-2 text-sm text-slate-500">可能已被下架，或映射已关闭。</p>
      </div>
      <article v-else-if="page" class="mt-5">
        <header class="glass-panel p-5 sm:p-6">
          <div class="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <span class="rounded-md bg-slate-900 px-1.5 py-0.5 text-[10px] font-black tracking-widest text-white dark:bg-white dark:text-slate-900">LTDA</span>
            <span v-if="isCompetition" class="rounded-md border border-blue-200 px-1.5 py-0.5 text-[10px] font-bold tracking-wider text-blue-600 dark:border-blue-500/40 dark:text-blue-300">镜像比赛</span>
            <span v-if="page.rating_stars !== null" class="rounded-full bg-amber-100 px-2 py-0.5 font-bold text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
              {{ (page.rating_stars * 2).toFixed(1) }} 分 · {{ page.rating_stars.toFixed(1) }}★
            </span>
            <span v-else-if="page.rating_votes" class="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">{{ page.rating_votes }} 人评分</span>
            <span class="font-mono">{{ page.slug }}</span>
          </div>
          <h1 class="section-title mt-3 text-2xl sm:text-3xl">{{ page.title }}</h1>
          <p class="mt-2 text-sm text-slate-600 dark:text-slate-300">
            作者：{{ page.author || '佚名' }}
            <span v-if="page.tags.length"> · {{ page.tags.slice(0, 5).join(' / ') }}</span>
          </p>
          <a :href="page.source_url" target="_blank" rel="noopener" class="mt-3 inline-flex text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400">查看原文（ltda.wikidot.com）↗</a>
        </header>

        <div class="ltda-content glass-panel mt-5 p-5 text-slate-700 sm:p-6 dark:text-slate-300" v-html="page.html_reading"></div>

        <p class="mt-5 text-center text-xs text-slate-400">本页由汤吧社区抓取重排，版权归原作者所有；评分按 1 星 = 2 分换算。</p>
      </article>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ltdaApi, type LtdaPageDetail } from '@/api/ltda'

const route = useRoute()
const page = ref<LtdaPageDetail | null>(null)
const loading = ref(true)
const error = ref('')
const isCompetition = computed(() => route.path.startsWith('/competitions/ltda'))

async function load() {
  loading.value = true
  error.value = ''
  page.value = null
  try {
    page.value = await ltdaApi.page(String(route.params.slug))
  } catch (e: any) {
    error.value = e?.response?.status === 404 ? '页面不存在' : '加载失败，请稍后再试'
  } finally {
    loading.value = false
  }
}

watch(() => route.params.slug, load)
onMounted(load)
</script>

<style scoped>
.ltda-content { font-size: .95rem; line-height: 1.85; color: #334155; overflow-wrap: anywhere; }
.ltda-content :deep(h2), .ltda-content :deep(h3) { margin: 1.2em 0 .5em; font-weight: 800; color: inherit; }
.ltda-content :deep(p) { margin: .7em 0; }
.ltda-content :deep(img) { max-width: 100%; height: auto; border-radius: .75rem; }
.ltda-content :deep(blockquote) { margin: .8em 0; border-left: 3px solid #3b82f6; padding-left: .9em; color: inherit; opacity: .85; }
.ltda-content :deep(hr) { margin: 1.4em 0; border-color: rgba(148,163,184,.4); }
.ltda-content :deep(a) { color: #2563eb; text-decoration: underline; }
.ltda-content :deep(pre) { overflow-x: auto; border-radius: .6rem; background: rgba(15,23,42,.06); padding: .8rem; }
:global(.dark) .ltda-content :deep(pre) { background: rgba(148,163,184,.12); }
</style>

<style>
/* 暗色模式下由全局规则兜底，避免 scoped + :global 失效 */
html.dark .ltda-content { color: #cbd5e1; }
html.dark .ltda-content h1, html.dark .ltda-content h2,
html.dark .ltda-content h3, html.dark .ltda-content h4 { color: #f1f5f9; }
html.dark .ltda-content a { color: #93c5fd; }
html.dark .ltda-content blockquote { color: #cbd5e1; }
html.dark .ltda-content pre { background: rgba(148, 163, 184, .14); }
</style>
