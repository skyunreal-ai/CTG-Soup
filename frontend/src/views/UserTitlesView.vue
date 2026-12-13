<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import http from '@/api/http'
import { profileApi } from '@/api/profile'
import TitleBadge from '@/components/TitleBadge.vue'
import { extractApiError } from '@/utils/auth'
import type { PublicProfile, TitleInfo } from '@/types'

const route = useRoute()
const uid = computed(() => Number(route.params.uid))
const profile = ref<PublicProfile | null>(null)
const awarded = ref<TitleInfo[]>([])
const catalog = ref<TitleInfo[]>([])
const loading = ref(true)
const error = ref('')
type TitleFilter = 'all' | 'level' | 'creation' | 'interaction' | 'community' | 'persistence' | 'secret' | 'medal' | 'unlocked'
const filter = ref<TitleFilter>('all')

const awardedIds = computed(() => new Set(awarded.value.map(item => item.id)))
const equippedId = computed(() => profile.value?.user.title?.id ?? '')
const displayName = computed(() => profile.value?.user.nickname || profile.value?.user.username || `用户 ${uid.value}`)

const visibleTitles = computed(() => {
  const list = catalog.value
  if (filter.value === 'all') return list
  if (filter.value === 'unlocked') return list.filter(item => awardedIds.value.has(item.id))
  return list.filter(item => item.category === filter.value)
})

const filters = computed<Array<{ value: TitleFilter; label: string; count: number }>>(() => {
  const list = catalog.value
  const countOf = (category: string) => list.filter(item => item.category === category).length
  return [
    { value: 'all', label: '全部', count: list.length },
    { value: 'level', label: '等级', count: countOf('level') },
    { value: 'creation', label: '创作', count: countOf('creation') },
    { value: 'interaction', label: '互动', count: countOf('interaction') },
    { value: 'community', label: '社区', count: countOf('community') },
    { value: 'persistence', label: '坚持', count: countOf('persistence') },
    { value: 'secret', label: '隐藏', count: countOf('secret') },
    { value: 'medal', label: '纪念章', count: countOf('medal') },
    { value: 'unlocked', label: '已获得', count: awarded.value.length },
  ]
})

function percent(item: TitleInfo) {
  const target = Math.max(item.target || 1, 1)
  return Math.min(100, Math.round(((item.progress || 0) / target) * 100))
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [profileRes, titlesRes] = await Promise.all([
      profileApi.get(uid.value, 1, 1),
      http.get(`/users/${uid.value}/titles`),
    ])
    profile.value = profileRes.data
    awarded.value = titlesRes.data.awarded || []
    catalog.value = titlesRes.data.catalog || []
  } catch (reason) {
    error.value = extractApiError(reason, '称号加载失败')
  } finally {
    loading.value = false
  }
}

watch(uid, () => { void load() }, { immediate: true })
</script>

<template>
  <main class="page-shell">
    <div class="page-container max-w-5xl py-8">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <router-link :to="`/profile/${uid}`" class="text-xs font-bold text-blue-600 hover:underline dark:text-blue-400">← 返回个人主页</router-link>
          <h1 class="mt-2 text-2xl font-black text-slate-900 dark:text-white">{{ displayName }} 的称号</h1>
          <p class="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
            已获得 <b class="text-slate-900 dark:text-white">{{ awarded.length }}</b> / {{ catalog.length }}
            <TitleBadge v-if="profile?.user.title" :title="profile.user.title" />
          </p>
        </div>
      </header>

      <p v-if="error" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">{{ error }}</p>
      <div v-if="loading" class="py-16 text-center text-sm text-slate-500">称号加载中…</div>

      <template v-else>
        <div class="mt-6 flex flex-wrap gap-2">
          <button
            v-for="item in filters"
            :key="item.value"
            class="rounded-full border px-3.5 py-1.5 text-xs font-bold transition"
            :class="filter === item.value ? 'border-blue-500 bg-blue-600 text-white' : 'border-slate-200 text-slate-600 hover:border-blue-300 dark:border-neutral-700 dark:text-slate-300'"
            type="button"
            @click="filter = item.value"
          >{{ item.label }} <span class="ml-0.5 opacity-70">{{ item.count }}</span></button>
        </div>

        <div class="mt-5 grid gap-3 sm:grid-cols-2">
          <article
            v-for="item in visibleTitles"
            :key="item.id"
            class="rounded-2xl border p-4"
            :class="[
              equippedId === item.id ? 'border-blue-500 bg-blue-50/60 dark:bg-blue-950/20' : 'border-slate-200 dark:border-neutral-800',
              awardedIds.has(item.id) ? '' : 'opacity-75',
            ]"
          >
            <div class="flex items-start justify-between gap-3">
              <TitleBadge :title="item" />
              <span class="text-[11px] font-semibold" :class="awardedIds.has(item.id) ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'">
                {{ equippedId === item.id ? '佩戴中' : awardedIds.has(item.id) ? '已获得' : item.target ? `${item.progress}/${item.target}` : '未解锁' }}
              </span>
            </div>
            <p class="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">{{ item.description }}</p>
            <p v-if="item.hidden && item.hidden !== 'none' && !awardedIds.has(item.id)" class="mt-1.5 inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-500 dark:bg-neutral-800 dark:text-slate-400">
              {{ item.hidden === 'full' ? '隐藏成就 · 条件保密' : '隐藏成就 · 仅提供线索' }}
            </p>
            <p v-else-if="item.requirement" class="mt-1.5 text-[11px] font-semibold text-blue-600/80 dark:text-blue-300/80">解锁条件：{{ item.requirement }}</p>
            <div v-if="!awardedIds.has(item.id) && item.target" class="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-neutral-800">
              <div class="h-full rounded-full bg-blue-500" :style="{ width: `${percent(item)}%` }"></div>
            </div>
          </article>
        </div>
        <p v-if="!visibleTitles.length" class="py-12 text-center text-sm text-slate-500">这个分类下还没有称号。</p>
      </template>
    </div>
  </main>
</template>
