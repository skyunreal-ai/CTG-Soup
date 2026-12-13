<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { titlesApi, type TitleOverview } from '@/api/titles'
import TitleBadge from '@/components/TitleBadge.vue'
import CoinIcon from '@/components/CoinIcon.vue'
import { extractApiError } from '@/utils/auth'
import { useAuthStore } from '@/stores/auth'
import type { TitleInfo } from '@/types'

const router = useRouter()
const auth = useAuthStore()
const data = ref<TitleOverview | null>(null)
const loading = ref(true)
const error = ref('')
const needLogin = ref(false)
const busyId = ref<string | null>(null)
const claimingAll = ref(false)
type TitleFilter = 'all' | 'level' | 'creation' | 'interaction' | 'community' | 'persistence' | 'secret' | 'medal' | 'unlocked'
const filter = ref<TitleFilter>('all')

const titles = computed(() => data.value?.titles ?? [])
const equipped = computed(() => data.value?.equipped ?? null)
const unlockedCount = computed(() => titles.value.filter(item => item.unlocked).length)

const visibleTitles = computed(() => {
  const list = titles.value
  if (filter.value === 'all') return list
  if (filter.value === 'unlocked') return list.filter(item => item.unlocked)
  return list.filter(item => item.category === filter.value)
})

const filters = computed<Array<{ value: TitleFilter; label: string; count: number }>>(() => {
  const list = titles.value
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
    { value: 'unlocked', label: '已解锁', count: list.filter(item => item.unlocked).length },
  ]
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data: payload } = await titlesApi.list()
    data.value = payload
  } catch (reason) {
    const status = (reason as { response?: { status?: number } })?.response?.status
    if (status === 401) {
      needLogin.value = true
    } else {
      error.value = extractApiError(reason, '称号加载失败')
    }
  } finally {
    loading.value = false
  }
}

async function equip(item: TitleInfo | null) {
  const key = item?.id ?? 'none'
  if (busyId.value) return
  busyId.value = key
  try {
    await titlesApi.equip(item?.id ?? null)
    if (data.value) data.value.equipped = item
    await auth.fetchCurrentUser()
  } catch (reason) {
    error.value = extractApiError(reason, '佩戴失败')
  } finally {
    busyId.value = null
  }
}

const rarityLabel: Record<string, string> = {
  common: '普通',
  rare: '稀有',
  epic: '史诗',
  legendary: '传说',
}
const rarityClass: Record<string, string> = {
  common: 'bg-slate-100 text-slate-500 dark:bg-neutral-800 dark:text-slate-400',
  rare: 'bg-blue-100 text-blue-600 dark:bg-blue-950/40 dark:text-blue-300',
  epic: 'bg-violet-100 text-violet-600 dark:bg-violet-950/40 dark:text-violet-300',
  legendary: 'bg-amber-100 text-amber-600 dark:bg-amber-950/40 dark:text-amber-300',
}

async function claim(item: TitleInfo) {
  if (busyId.value) return
  busyId.value = item.id
  error.value = ''
  try {
    const { data: result } = await titlesApi.claim(item.id)
    item.claimed = true
    if (data.value) {
      data.value.coins = result.balance
      data.value.points = result.points
      data.value.unclaimed = Math.max(0, data.value.unclaimed - 1)
    }
  } catch (reason) {
    error.value = extractApiError(reason, '领取失败')
  } finally {
    busyId.value = null
  }
}

async function claimAll() {
  if (claimingAll.value) return
  claimingAll.value = true
  error.value = ''
  try {
    await titlesApi.claimAll()
    await load()
  } catch (reason) {
    error.value = extractApiError(reason, '领取失败')
  } finally {
    claimingAll.value = false
  }
}

function percent(item: TitleInfo) {
  const target = Math.max(item.target || 1, 1)
  return Math.min(100, Math.round(((item.progress || 0) / target) * 100))
}

onMounted(() => { void load() })
</script>

<template>
  <main class="page-shell">
    <div class="page-container max-w-5xl py-8">
      <header class="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p class="text-xs font-bold tracking-[0.2em] text-slate-400">MY TITLES</p>
          <h1 class="mt-1 text-2xl font-black text-slate-900 dark:text-white">称号中心</h1>
          <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">佩戴一个称号，它会出现在个人主页和评论区。等级称号自动解锁，成就称号达成条件后解锁。</p>
        </div>
        <button class="btn-secondary" type="button" @click="router.back()">返回</button>
      </header>

      <p v-if="error" class="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">{{ error }}</p>
      <div v-if="loading" class="py-16 text-center text-sm text-slate-500">称号加载中…</div>
      <section v-else-if="needLogin" class="mt-6 rounded-2xl border border-slate-200 p-10 text-center dark:border-neutral-800">
        <p class="text-lg font-bold text-slate-900 dark:text-white">登录后查看你的称号</p>
        <p class="mt-2 text-sm text-slate-500">称号会根据你的等级与社区行为自动解锁。</p>
        <router-link to="/login" class="btn-primary mt-5 inline-flex">去登录</router-link>
      </section>

      <template v-else>
        <section class="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-gradient-to-br from-slate-50 to-white p-5 dark:border-neutral-800 dark:from-neutral-900 dark:to-neutral-950">
          <div class="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p class="text-xs font-semibold text-slate-500">当前佩戴</p>
              <div class="mt-2 flex items-center gap-2">
                <TitleBadge v-if="equipped" :title="equipped" />
                <span v-else class="text-sm text-slate-400">还没有佩戴称号</span>
              </div>
            </div>
            <div class="flex items-center gap-4 text-center">
              <div><p class="text-xl font-black text-slate-900 dark:text-white">{{ unlockedCount }}</p><p class="text-[11px] text-slate-500">已解锁</p></div>
              <div><p class="text-xl font-black text-slate-900 dark:text-white">{{ titles.length }}</p><p class="text-[11px] text-slate-500">总称号</p></div>
              <div><p class="flex items-center justify-center gap-1 text-xl font-black text-amber-500"><CoinIcon :size="18" />{{ data?.coins ?? 0 }}</p><p class="text-[11px] text-slate-500">金币</p></div>
              <div><p class="text-xl font-black text-slate-900 dark:text-white">{{ data?.points ?? 0 }}</p><p class="text-[11px] text-slate-500">经验</p></div>
              <button v-if="data?.unclaimed" class="btn-primary" type="button" :disabled="claimingAll" @click="claimAll">一键领取 {{ data.unclaimed }}</button>
              <button v-if="equipped" class="btn-secondary" type="button" :disabled="!!busyId" @click="equip(null)">取消佩戴</button>
            </div>
          </div>
        </section>

        <div class="mt-5 flex flex-wrap gap-2">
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
            class="rounded-2xl border p-4 transition"
            :class="[
              data?.equipped?.id === item.id ? 'border-blue-500 bg-blue-50/60 dark:bg-blue-950/20' : 'border-slate-200 dark:border-neutral-800',
              item.unlocked ? '' : 'opacity-70',
            ]"
          >
            <div class="flex items-start justify-between gap-3">
              <TitleBadge :title="item" />
              <span class="text-[11px] font-semibold" :class="item.unlocked ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400'">
                {{ data?.equipped?.id === item.id ? '佩戴中' : item.unlocked ? '已解锁' : item.target ? `${item.progress}/${item.target}` : '未解锁' }}
              </span>
            </div>
            <div class="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
              <span class="rounded-full px-2 py-0.5 font-bold" :class="rarityClass[item.rarity || 'common']">{{ rarityLabel[item.rarity || 'common'] }}</span>
              <span v-if="item.kind === 'achievement'" class="inline-flex items-center gap-1 font-semibold text-amber-600 dark:text-amber-300">+{{ item.exp_reward }} EXP · +<CoinIcon :size="13" />{{ item.coin_reward }}</span>
            </div>
            <p class="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">{{ item.description }}</p>
            <p v-if="item.hidden && item.hidden !== 'none' && !item.unlocked" class="mt-1.5 inline-flex rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-500 dark:bg-neutral-800 dark:text-slate-400">
              {{ item.hidden === 'full' ? '隐藏成就 · 条件保密' : '隐藏成就 · 仅提供线索' }}
            </p>
            <p v-else-if="item.requirement" class="mt-1.5 text-[11px] font-semibold text-blue-600/80 dark:text-blue-300/80">解锁条件：{{ item.requirement }}</p>
            <div v-if="!item.unlocked && item.target" class="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-neutral-800">
              <div class="h-full rounded-full bg-blue-500 transition-all" :style="{ width: `${percent(item)}%` }"></div>
            </div>
            <div v-if="item.unlocked" class="mt-3 flex gap-2">
              <button
                class="flex-1 rounded-lg border px-3 py-1.5 text-xs font-bold transition disabled:opacity-50"
                :class="data?.equipped?.id === item.id ? 'border-blue-300 text-blue-600 dark:border-blue-500/40 dark:text-blue-300' : 'border-slate-200 text-slate-700 hover:border-blue-400 hover:text-blue-600 dark:border-neutral-700 dark:text-slate-200'"
                type="button"
                :disabled="!!busyId || data?.equipped?.id === item.id"
                @click="equip(item)"
              >{{ data?.equipped?.id === item.id ? '已佩戴' : '佩戴' }}</button>
              <button
                v-if="item.kind === 'achievement' && item.exp_reward"
                class="flex-1 rounded-lg px-3 py-1.5 text-xs font-bold transition disabled:opacity-50"
                :class="item.claimed ? 'border border-slate-200 text-slate-400 dark:border-neutral-700' : 'bg-amber-500 text-white hover:bg-amber-600'"
                type="button"
                :disabled="!!busyId || item.claimed"
                @click="claim(item)"
              >{{ item.claimed ? '奖励已领取' : '领取奖励' }}</button>
            </div>
          </article>
        </div>
        <p v-if="!visibleTitles.length" class="py-12 text-center text-sm text-slate-500">这里还没有称号，去发一碗汤或参与讨论吧。</p>
      </template>
    </div>
  </main>
</template>
