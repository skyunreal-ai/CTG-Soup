<template>
  <main
    class="home-page min-h-screen text-slate-900 dark:bg-black dark:text-white"
    :class="seasonClass"
  >
    <!-- ==================== HERO BANNER ==================== -->
    <section
      ref="bannerRef"
      class="home-banner relative isolate overflow-hidden"
      :class="[sceneClass, seasonClass]"
      data-testid="home-banner"
      :style="bannerStyle"
    >
      <!-- Canvas scene + 景深分层 -->
      <div class="banner-scene absolute" :style="sceneStyle">
        <SeasonScene
          :season="effectiveSeason"
          :period="effectivePeriod"
        />
        <div class="scene-grading pointer-events-none" aria-hidden="true"></div>
        <div class="scene-shafts pointer-events-none" :class="periodClass" aria-hidden="true"></div>
        <div class="scene-bokeh pointer-events-none" aria-hidden="true">
          <i class="orb o1"></i><i class="orb o2"></i><i class="orb o3"></i>
          <i class="orb o4"></i><i class="orb o5"></i><i class="orb o6"></i>
        </div>
        <div class="scene-grain pointer-events-none" aria-hidden="true"></div>
      </div>

      <!-- Vignette -->
      <div class="banner-vignette absolute inset-0 pointer-events-none z-[2]"></div>

      <!-- Content -->
      <div class="banner-content pointer-events-none absolute inset-0 z-10 mx-auto flex max-w-7xl items-center justify-center px-5 sm:px-8 lg:px-10" :style="copyStyle">
        <div class="banner-copy max-w-2xl text-center">
          <p v-if="accountStatus" class="mb-4 w-fit rounded-full border px-3 py-1 text-xs font-bold" :class="accountStatus.className">{{ accountStatus.label }}</p>
          <p class="banner-kicker mb-4 inline-flex items-center gap-2 text-xs font-black uppercase tracking-[0.25em] text-white/90 drop-shadow-lg justify-center">
            <SparklesIcon class="h-4 w-4" aria-hidden="true" />
            {{ seasonTermLabel }}
          </p>
          <h1 class="banner-title text-5xl font-black leading-tight text-white drop-shadow-2xl sm:text-6xl lg:text-7xl xl:text-8xl">
            汤吧社区
          </h1>
          <Transition name="copy-swap" mode="out-in">
            <p :key="hitokotoText" class="banner-line mt-5 line-clamp-2 max-w-xl text-base font-semibold leading-7 text-white/95 drop-shadow-lg sm:text-lg lg:text-xl">
              {{ hitokotoText }}
            </p>
          </Transition>
          <div class="pointer-events-auto mt-10 flex flex-wrap gap-4 justify-center">
            <router-link to="/soups" class="liquid-primary inline-flex min-h-12 items-center gap-2 px-7 py-3 text-sm font-bold shadow-2xl">
              去解一碗汤
              <ArrowRightIcon class="h-4 w-4" aria-hidden="true" />
            </router-link>
            <router-link to="/soups/create" class="banner-ghost glass-button inline-flex min-h-12 items-center gap-2 px-7 py-3 text-sm font-bold text-white shadow-2xl">
              发布谜面
              <PencilSquareIcon class="h-4 w-4" aria-hidden="true" />
            </router-link>
          </div>
          <p class="mt-8 text-xs font-semibold text-white/80 drop-shadow text-center">
            <span class="solar-term-badge">{{ currentTermLabel }}</span>
          </p>
        </div>
      </div>


      <!-- Star tooltip -->
      <Transition name="star-tip">
        <div
          v-if="starTip"
          class="star-tooltip glass-card absolute z-20 w-72 -translate-x-1/2 p-4 text-left"
          :style="starTipStyle"
          role="dialog"
          aria-live="polite"
        >
          <div class="flex items-start justify-between gap-2">
            <p class="text-sm font-black text-slate-900 dark:text-white">{{ starTip.name }}</p>
            <button type="button" class="star-tip-close" aria-label="关闭" @click="starTip = null">✕</button>
          </div>
          <p class="mt-2 text-xs leading-5 text-slate-600 dark:text-slate-300">{{ starTip.desc }}</p>
        </div>
      </Transition>

      <!-- Scroll cue -->
      <button type="button" class="scroll-cue absolute bottom-8 left-1/2 z-10 -translate-x-1/2 text-white/70" aria-label="向下浏览内容" @click="scrollToContent">
        <span class="flex flex-col items-center gap-2">
          <span class="text-xs font-semibold tracking-widest">向下探索</span>
          <span class="cue-line" aria-hidden="true"></span>
        </span>
      </button>
    </section>

    <!-- ==================== CONTENT ==================== -->
    <section class="px-5 py-10 sm:px-8 sm:py-12 lg:px-10 lg:py-14" aria-labelledby="discovery-heading">
      <div class="mx-auto max-w-7xl">
        <div class="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p class="text-xs font-black uppercase tracking-[0.18em] text-sky-600">社区正在发生</p>
            <h2 id="discovery-heading" class="mt-2 text-3xl font-black text-slate-950 sm:text-4xl dark:text-white">比赛与随机好汤</h2>
          </div>
          <div class="flex gap-5 text-sm font-bold">
            <router-link to="/competitions" class="text-sky-700 hover:text-sky-500 dark:text-sky-300">全部比赛</router-link>
            <router-link to="/soups" class="text-sky-700 hover:text-sky-500 dark:text-sky-300">浏览汤库</router-link>
          </div>
        </div>

        <div v-if="loading" class="grid gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(20rem,5fr)]" aria-busy="true" aria-label="首页内容加载中">
          <div class="glass-card h-[28rem] max-h-[28rem] p-5">
            <div class="skeleton-block aspect-[16/7] w-full"></div>
            <div class="skeleton-block mt-5 h-7 w-2/3"></div>
            <div class="skeleton-block mt-4 h-20 w-full"></div>
          </div>
          <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
            <div v-for="index in 4" :key="index" class="glass-card min-h-48 p-4">
              <div class="skeleton-block h-5 w-2/3"></div>
              <div class="skeleton-block mt-4 h-16 w-full"></div>
              <div class="skeleton-block mt-5 h-4 w-1/2"></div>
            </div>
          </div>
        </div>

        <div v-else-if="error" class="glass-panel p-8 text-center">
          <p class="text-sm text-red-600 dark:text-red-400">{{ error }}</p>
          <button class="btn-secondary mt-4" type="button" @click="loadDiscovery()">重新加载</button>
        </div>

        <div v-else class="grid items-stretch gap-6 lg:grid-cols-[minmax(0,7fr)_minmax(20rem,5fr)]">
          <router-link
            v-if="latestCompetition"
            :to="'/competitions/' + latestCompetition.id"
            class="latest-competition glass-card glass-card-interactive group flex h-[28rem] max-h-[28rem] flex-col overflow-hidden"
          >
            <div class="relative min-h-52 flex-1 overflow-hidden bg-slate-200 dark:bg-neutral-900">
              <img v-if="latestCompetition.cover_url" :src="latestCompetition.cover_url" :alt="latestCompetition.name + ' 比赛封面'" class="absolute inset-0 h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]" loading="eager" fetchpriority="high">
              <div v-else class="absolute inset-0" :style="competitionFallback(latestCompetition.competition_color)" aria-hidden="true"></div>
              <div class="absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-transparent" aria-hidden="true"></div>
              <div class="absolute inset-x-0 bottom-0 p-5 text-white sm:p-6">
                <div class="flex flex-wrap items-center gap-2 text-xs font-bold">
                  <span class="rounded-full bg-white/20 px-2.5 py-1 backdrop-blur-md">{{ statusText(latestCompetition.status) }}</span>
                  <span>{{ latestCompetition.score_type === 'independent' ? '比赛方独评' : '社区平均分' }}</span>
                  <span>· 前 {{ latestCompetition.top_n }} 名</span>
                </div>
                <h3 class="mt-3 line-clamp-2 text-2xl font-black sm:text-3xl">{{ latestCompetition.name }}</h3>
              </div>
            </div>
            <div class="bg-white/90 p-5 backdrop-blur-xl sm:p-6 dark:bg-neutral-950/90">
              <p class="line-clamp-3 min-h-[4.5rem] text-sm leading-6 text-slate-600 dark:text-slate-300">{{ latestCompetition.description_excerpt || '查看比赛详情与参赛规则。' }}</p>
              <div v-if="latestCompetition.required_tags.length" class="mt-4 flex flex-wrap gap-2">
                <span v-for="tag in latestCompetition.required_tags.slice(0, 4)" :key="tag" class="rounded-md bg-sky-50 px-2 py-1 text-xs font-semibold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300">#{{ tag }}</span>
              </div>
              <div class="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4 text-xs font-semibold text-slate-500 dark:border-neutral-800">
                <span>{{ formatChinaDateTime(latestCompetition.start_time) }} 开始</span>
                <span>{{ latestCompetition.entry_count }} 部作品</span>
              </div>
            </div>
          </router-link>

          <div v-else class="glass-card flex h-[28rem] max-h-[28rem] flex-col items-center justify-center p-8 text-center">
            <FlagIcon class="h-10 w-10 text-slate-300" aria-hidden="true" />
            <h3 class="mt-4 text-xl font-bold">暂时没有比赛</h3>
            <p class="mt-2 text-sm text-slate-500">新比赛发布后会优先出现在这里。</p>
          </div>

          <aside aria-labelledby="random-soups-heading">
            <div class="mb-4 flex items-center justify-between gap-3">
              <h3 id="random-soups-heading" class="text-lg font-black">随机推荐 <span class="text-sm font-semibold text-slate-400">· {{ randomSoups.length }} 碗</span></h3>
              <button class="inline-flex items-center gap-1 text-xs font-bold text-sky-700 disabled:opacity-50 dark:text-sky-300" type="button" :disabled="refreshing" @click="loadDiscovery(true)">
                <ArrowPathIcon class="h-4 w-4" :class="refreshing ? 'animate-spin' : ''" aria-hidden="true" />
                换一批
              </button>
            </div>
            <div v-if="randomSoups.length" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
              <router-link
                v-for="soup in randomSoups"
                :key="soup.id"
                :to="'/soups/' + soup.id"
                class="competition-border-surface glass-card glass-card-interactive flex min-h-52 flex-col p-4"
                :style="competitionBorderStyle(soup.competition_colors)"
              >
                <div class="flex items-start justify-between gap-3">
                  <span class="inline-flex items-center gap-1 text-sm font-black text-amber-500"><StarIcon class="h-4 w-4" aria-hidden="true" />{{ soup.average_score.toFixed(1) }}</span>
                  <span class="text-xs text-slate-400">{{ soup.rating_count }} 人</span>
                </div>
                <h4 class="mt-3 line-clamp-2 break-words text-base font-black" :class="soup.is_hall_of_fame ? 'hall-title' : 'text-slate-900 dark:text-white'">{{ soup.title }}</h4>
                <p class="mt-2 line-clamp-3 flex-1 break-words text-sm leading-5 text-slate-500 dark:text-slate-400">{{ soup.puzzle_excerpt }}</p>
                <div class="mt-4 flex flex-wrap gap-1.5">
                  <span :class="genreBadgeClass(soup.genre)">{{ soup.genre }}</span>
                  <span :class="soupColorBadgeClass(soup.soup_color)">{{ soup.soup_color }}</span>
                </div>
                <p class="mt-3 truncate border-t border-slate-100 pt-3 text-xs text-slate-400 dark:border-neutral-800">{{ soup.author_name }}</p>
              </router-link>
            </div>
            <div v-else class="glass-card flex min-h-52 items-center justify-center p-6 text-center text-sm text-slate-500">汤库还在等待第一碗汤。</div>
          </aside>
        </div>
      </div>
    </section>

    <DevMode
      :forced-season="forcedSeason"
      :forced-period="forcedPeriod"
      :current-term="currentTerm"
      :current-season="effectiveSeason"
      :current-period="effectivePeriod"
      :banner-height="bannerHeight"
      @update:forced-season="forcedSeason = $event"
      @update:forced-period="forcedPeriod = $event"
      @update:banner-height="bannerHeight = $event"
      @reload="loadSolarTerms"
    />
  </main>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ArrowPathIcon, ArrowRightIcon, FlagIcon, PencilSquareIcon, SparklesIcon } from '@heroicons/vue/24/outline'
import { StarIcon } from '@heroicons/vue/20/solid'
import { homeApi } from '@/api/home'
import { useAuthStore } from '@/stores/auth'
import { competitionBorderStyle } from '@/utils/competitionBorder'
import { formatChinaDateTime } from '@/utils/datetime'
import { extractApiError } from '@/utils/auth'
import { genreBadgeClass, soupColorBadgeClass } from '@/utils/soupMetadata'
import { fetchSolarTerms, seasonFromDate, getTermLabel } from '@/utils/solarTerms'
import type { HomeCompetitionSummary, HomeDiscovery, SoupColor, SoupGenre } from '@/types'
import type { Season, SolarTermInfo } from '@/utils/solarTerms'
import DevMode from '@/components/DevMode.vue'
import SeasonScene from '@/components/SeasonScene.vue'

const authStore = useAuthStore()
const HITOKOTO_FALLBACK = '每一条线索都算数'
const discovery = ref<HomeDiscovery | null>(null)
const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const hitokotoText = ref(HITOKOTO_FALLBACK)
const starTip = ref<{ name: string; desc: string; x: number; y: number } | null>(null)

const starTipStyle = computed(() => {
  if (!starTip.value) return {}
  return {
    left: `${(starTip.value.x * 100).toFixed(2)}%`,
    top: `calc(${(starTip.value.y * 100).toFixed(2)}% + 28px)`,
  }
})

type ScenePeriod = 'sunrise' | 'morning' | 'noon' | 'evening' | 'sunset' | 'night'
const scenePeriod = ref<ScenePeriod>('noon')
const season = ref<Season>('summer')
const currentTerm = ref('')
const currentTermLabel = ref('')
const solarTerms = ref<SolarTermInfo[]>([])

// DEV mode overrides
const forcedSeason = ref<Season | null>(null)
const forcedPeriod = ref<string | null>(null)
const bannerHeight = ref(0) // 0 = auto (100svh)

// Banner refs & scroll physics
const bannerRef = ref<HTMLElement | null>(null)
const measuredHeight = ref(0)

let sceneClock = 0
let hitokotoTimeout = 0
let hitokotoController: AbortController | null = null
let resizeObserver: ResizeObserver | null = null
let scrollRaf = 0
let pointerRaf = 0

const effectiveSeason = computed(() => urlSeasonOverride ?? forcedSeason.value ?? season.value)
// URL 调试参数：?scene=night&season=summer 可直接预览某时段/季节（不进 DEV 面板）
const urlSceneOverride = (() => {
  if (typeof window === 'undefined') return null
  const q = new URLSearchParams(window.location.search)
  const sc = q.get('scene')
  return sc && ['sunrise', 'morning', 'noon', 'evening', 'sunset', 'night'].includes(sc) ? sc as ScenePeriod : null
})()
const urlSeasonOverride = (() => {
  if (typeof window === 'undefined') return null
  const q = new URLSearchParams(window.location.search)
  const s = q.get('season')
  return s && ['spring', 'summer', 'autumn', 'winter'].includes(s) ? s as Season : null
})()
const effectivePeriod = computed<ScenePeriod>(() => {
  if (urlSceneOverride) return urlSceneOverride
  const v = forcedPeriod.value
  if (v && ['sunrise', 'morning', 'noon', 'evening', 'sunset', 'night'].includes(v)) return v as ScenePeriod
  return scenePeriod.value
})

const sceneClass = computed(() => 'scene-' + effectivePeriod.value)
const seasonClass = computed(() => 'banner-season-' + effectiveSeason.value)

// bannerStyle: DevMode override wins, otherwise 100svh
const bannerStyle = computed(() => {
  if (bannerHeight.value > 0) {
    return { height: bannerHeight.value + 'px' }
  }
  return {} // CSS min-height:100svh handles it
})

const effectiveBannerHeight = computed(() => {
  if (bannerHeight.value > 0) return bannerHeight.value
  return measuredHeight.value || (typeof window !== 'undefined' ? window.innerHeight : 800)
})

const seasonTermLabel = computed(() => {
  const labels: Record<Season, string> = {
    spring: '🌱 春 · 万物复苏',
    summer: '☀️ 夏 · 荷风送爽',
    autumn: '🍂 秋 · 金风玉露',
    winter: '❄️ 冬 · 瑞雪丰年',
  }
  return labels[effectiveSeason.value] || '情境推理社区'
})

const latestCompetition = computed(() => discovery.value?.latest_competition ?? null)
const randomSoups = computed(() => (discovery.value?.random_soups ?? []).map(soup => ({
  ...soup,
  genre: soup.genre as SoupGenre,
  soup_color: soup.soup_color as SoupColor,
})))
const accountStatus = computed(() => (authStore.user?.status || authStore.restrictionStatus) === 'banned'
  ? { label: '已封禁', className: 'border-red-300 bg-red-50/90 text-red-700' }
  : (authStore.user?.status || authStore.restrictionStatus) === 'silenced'
    ? { label: '已禁言', className: 'border-amber-300 bg-amber-50/90 text-amber-800' }
    : null)

function statusText(status: HomeCompetitionSummary['status']) {
  return status === 'ongoing' ? '进行中' : status === 'pending' ? '即将开始' : '已结束'
}

function competitionFallback(color: string) {
  return { background: 'linear-gradient(135deg, ' + color + ', color-mix(in srgb, ' + color + ' 35%, #0f172a))' }
}

/* ------------------- 原生滚动 + 视差（不接管滚轮/触摸） ------------------- */
function updateBannerHeight() {
  if (bannerRef.value) {
    measuredHeight.value = bannerRef.value.getBoundingClientRect().height
  }
}

const scrollRatio = ref(0)
const pointer = reactive({ x: 0, y: 0 })

function onScroll() {
  if (scrollRaf) return
  scrollRaf = requestAnimationFrame(() => {
    scrollRaf = 0
    const h = effectiveBannerHeight.value || 1
    scrollRatio.value = Math.min(1, Math.max(0, window.scrollY / h))
  })
}

function onPointerMove(e: PointerEvent) {
  if (e.pointerType !== 'mouse' || pointerRaf) return
  pointerRaf = requestAnimationFrame(() => {
    pointerRaf = 0
    const rect = bannerRef.value?.getBoundingClientRect()
    if (!rect) return
    pointer.x = ((e.clientX - rect.left) / rect.width - 0.5) * 2
    pointer.y = ((e.clientY - rect.top) / rect.height - 0.5) * 2
  })
}

function onPointerLeave() {
  pointer.x = 0
  pointer.y = 0
}

let snapping = false
let snapRaf = 0
let touchStartY = 0
let touchArmed = false

function easeOutQuint(t: number) { return 1 - Math.pow(1 - t, 5) }

// 单次手势整段吸附：全屏 banner ↔ 内容区，中间不停顿
function snapTo(target: number, duration = 620) {
  const from = window.scrollY
  const dist = target - from
  if (Math.abs(dist) < 2) return
  snapping = true
  cancelAnimationFrame(snapRaf)
  const t0 = performance.now()
  const step = (now: number) => {
    const p = Math.min(1, (now - t0) / duration)
    window.scrollTo(0, from + dist * easeOutQuint(p))
    if (p < 1) {
      snapRaf = requestAnimationFrame(step)
    } else {
      snapRaf = 0
      snapping = false
    }
  }
  snapRaf = requestAnimationFrame(step)
}

function scrollToContent() { snapTo(effectiveBannerHeight.value) }

function onWheel(e: WheelEvent) {
  const h = effectiveBannerHeight.value
  if (snapping) { e.preventDefault(); return }
  const dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY
  if (dy > 2 && window.scrollY <= 2) { e.preventDefault(); snapTo(h); return }
  if (dy < -2 && window.scrollY > 0 && window.scrollY < h - 2) { e.preventDefault(); snapTo(0) }
}

function onTouchStart(e: TouchEvent) {
  if (e.touches.length !== 1) return
  touchStartY = e.touches[0].clientY
  touchArmed = window.scrollY <= effectiveBannerHeight.value + 8
}

function onTouchMove(e: TouchEvent) {
  if (!touchArmed || e.touches.length !== 1) return
  if (snapping) { e.preventDefault(); return }
  const dy = touchStartY - e.touches[0].clientY
  const h = effectiveBannerHeight.value
  if (dy > 14 && window.scrollY <= 2) {
    e.preventDefault(); touchArmed = false; snapTo(h); return
  }
  if (dy < -14 && window.scrollY > 0 && window.scrollY < h - 2) {
    e.preventDefault(); touchArmed = false; snapTo(0)
  }
}

// 背景层：鼠标视差 + 滚动视差，只动合成层，不触发重排/重绘
const sceneStyle = computed(() => ({
  transform: `translate3d(${(-pointer.x * 16).toFixed(2)}px, ${(-pointer.y * 12 + scrollRatio.value * 52).toFixed(2)}px, 0)`,
}))
// 文案层：随滚动轻微上移并淡出
const copyStyle = computed(() => ({
  transform: `translate3d(0, ${(-scrollRatio.value * 34).toFixed(1)}px, 0)`,
  opacity: String(Math.max(0, 1 - scrollRatio.value * 1.3)),
}))
const periodClass = computed(() => 'period-' + effectivePeriod.value)

/* ------------------- Data loading ------------------- */
async function loadSolarTerms() {
  try {
    const data = await fetchSolarTerms()
    if (data?.data?.solar_term) {
      const st = data.data.solar_term
      currentTerm.value = st.current || st.prev || ''
      currentTermLabel.value = currentTerm.value ? getTermLabel(currentTerm.value) : ''
      solarTerms.value = st.all_terms || []
      if (st.all_terms?.length) {
        season.value = seasonFromDate(st.all_terms)
      }
    }
  } catch {
    const month = new Date().getMonth() + 1
    season.value = month >= 3 && month <= 5 ? 'spring'
      : month >= 6 && month <= 8 ? 'summer'
        : month >= 9 && month <= 11 ? 'autumn' : 'winter'
  }
}

async function loadHitokoto() {
  hitokotoController?.abort()
  const controller = new AbortController()
  hitokotoController = controller
  window.clearTimeout(hitokotoTimeout)
  hitokotoTimeout = window.setTimeout(() => controller.abort(), 6000)
  try {
    const response = await fetch('https://v1.hitokoto.cn/?encode=json', { signal: controller.signal })
    if (!response.ok) return
    const payload = await response.json() as { hitokoto?: unknown }
    if (typeof payload.hitokoto === 'string' && payload.hitokoto.trim()) {
      hitokotoText.value = payload.hitokoto.trim()
    }
  } catch {
    hitokotoText.value = HITOKOTO_FALLBACK
  } finally {
    window.clearTimeout(hitokotoTimeout)
    if (hitokotoController === controller) hitokotoController = null
  }
}

async function loadDiscovery(forceRefresh = false) {
  const firstLoad = discovery.value === null
  if (firstLoad) loading.value = true
  else refreshing.value = true
  error.value = ''
  try {
    discovery.value = (await homeApi.discovery(forceRefresh)).data
  } catch (cause) {
    if (firstLoad) error.value = extractApiError(cause, '首页内容暂时无法加载')
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function chinaMinutes(date = new Date()) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'Asia/Shanghai',
  }).formatToParts(date)
  const hour = Number(parts.find(part => part.type === 'hour')?.value || 0)
  const minute = Number(parts.find(part => part.type === 'minute')?.value || 0)
  return hour * 60 + minute
}

function updateScenePeriod() {
  const minutes = chinaMinutes()
  scenePeriod.value = minutes >= 390 && minutes < 420 ? 'sunrise'
    : minutes >= 420 && minutes < 540 ? 'morning'
      : minutes >= 540 && minutes < 1020 ? 'noon'
        : minutes >= 1020 && minutes < 1140 ? 'evening'
          : minutes >= 1140 && minutes < 1200 ? 'sunset' : 'night'
}

onMounted(() => {
  // 首次进入或从其它页面返回时，复位到 Banner 顶部
  if (!window.location.hash) window.scrollTo(0, 0)
  updateScenePeriod()
  sceneClock = window.setInterval(updateScenePeriod, 60_000)
  void loadSolarTerms()
  void loadHitokoto()
  void loadDiscovery()

  updateBannerHeight()
  resizeObserver = new ResizeObserver(updateBannerHeight)
  if (bannerRef.value) resizeObserver.observe(bannerRef.value)
  window.addEventListener('resize', updateBannerHeight)
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener('wheel', onWheel, { passive: false })
  window.addEventListener('touchstart', onTouchStart, { passive: true })
  window.addEventListener('touchmove', onTouchMove, { passive: false })
  window.addEventListener('resize', onScroll)
  bannerRef.value?.addEventListener('pointermove', onPointerMove)
  bannerRef.value?.addEventListener('pointerleave', onPointerLeave)
  onScroll()
})

onBeforeUnmount(() => {
  window.clearInterval(sceneClock)
  window.clearTimeout(hitokotoTimeout)
  hitokotoController?.abort()
  resizeObserver?.disconnect()
  window.removeEventListener('resize', updateBannerHeight)
  window.removeEventListener('scroll', onScroll)
  window.removeEventListener('wheel', onWheel)
  window.removeEventListener('touchstart', onTouchStart)
  window.removeEventListener('touchmove', onTouchMove)
  if (snapRaf) cancelAnimationFrame(snapRaf)
  window.removeEventListener('resize', onScroll)
  bannerRef.value?.removeEventListener('pointermove', onPointerMove)
  bannerRef.value?.removeEventListener('pointerleave', onPointerLeave)
  if (scrollRaf) cancelAnimationFrame(scrollRaf)
  if (pointerRaf) cancelAnimationFrame(pointerRaf)
})
</script>

<style scoped>
/* ==================== BANNER BASE ==================== */
.home-banner {
  position: relative;
  margin-top: calc(-1 * var(--home-nav-h, 5.625rem));
  overflow: hidden;
  min-height: 100vh; /* Fallback */
  min-height: 100svh;
  transition: height 0.45s cubic-bezier(.22,.8,.25,1), min-height 0.45s cubic-bezier(.22,.8,.25,1);
}

.banner-vignette {
  background: radial-gradient(ellipse at center, transparent 40%, rgba(0,0,0,0.25) 100%);
  z-index: 2;
}

/* ==================== CONTENT ==================== */
.banner-copy {
  position: relative;
  z-index: 10;
  text-shadow: 0 2px 16px rgba(0,0,0,0.4);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 2rem;
}
.banner-title {
  letter-spacing: -0.03em;
  text-shadow: 0 4px 30px rgba(0,0,0,0.5), 0 2px 8px rgba(0,0,0,0.4), 0 0 80px rgba(0,0,0,0.25);
  text-align: center;
}
.banner-kicker {
  text-shadow: 0 2px 10px rgba(0,0,0,0.45);
}
.banner-line {
  text-shadow: 0 2px 10px rgba(0,0,0,0.4);
  text-align: center;
  margin-left: auto;
  margin-right: auto;
}

.solar-term-badge {
  display: inline-block;
  padding: 0.35rem 0.9rem;
  border-radius: 999px;
  background: rgba(255,255,255,0.22);
  backdrop-filter: blur(16px);
  font-size: 0.75rem;
  font-weight: 600;
  border: 1px solid rgba(255,255,255,0.28);
  box-shadow: 0 2px 12px rgba(0,0,0,0.1);
}

.banner-ghost {
  border: 1px solid rgba(255,255,255,0.4);
  background: rgba(255,255,255,0.18);
  backdrop-filter: blur(16px);
  transition: all 0.3s ease;
}
.banner-ghost:hover {
  background: rgba(255,255,255,0.32);
  border-color: rgba(255,255,255,0.55);
  transform: translateY(-2px);
}

.copy-swap-enter-active, .copy-swap-leave-active {
  transition: opacity 260ms ease, transform 260ms ease;
}
.copy-swap-enter-from { opacity: 0; transform: translateY(0.5rem); }
.copy-swap-leave-to { opacity: 0; transform: translateY(-0.4rem); }


/* ==================== STAR TOOLTIP ==================== */
.star-tooltip {
  backdrop-filter: blur(20px) saturate(140%);
  background: rgba(10, 14, 30, 0.72);
  border: 1px solid rgba(180, 200, 255, 0.25);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.5), 0 0 30px rgba(120, 160, 255, 0.15);
}
.star-tooltip p:first-child { color: #dfe8ff; }
.star-tooltip p:last-child { color: rgba(220, 228, 255, 0.85); }
.star-tip-close {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.4rem; height: 1.4rem;
  border-radius: 50%;
  background: rgba(255,255,255,0.1);
  color: rgba(255,255,255,0.7);
  font-size: 0.7rem;
  cursor: pointer;
  transition: background 0.2s;
}
.star-tip-close:hover { background: rgba(255,255,255,0.25); color: #fff; }

.star-tip-enter-active, .star-tip-leave-active {
  transition: opacity 0.3s ease, transform 0.3s cubic-bezier(.22,.8,.25,1);
}
.star-tip-enter-from, .star-tip-leave-to {
  opacity: 0;
  transform: translate(-50%, -10px) scale(0.95);
}
.star-tip-enter-to, .star-tip-leave-from {
  opacity: 1;
  transform: translate(-50%, 0) scale(1);
}

/* ==================== SCROLL CUE ==================== */
.scroll-cue { animation: cue-fade 2.2s ease-in-out infinite; background: none; border: 0; padding: 0; cursor: pointer; }
.scroll-cue:focus-visible { outline: 2px solid rgba(255,255,255,0.7); outline-offset: 6px; border-radius: 999px; }
.cue-line {
  width: 2px; height: 44px;
  background: linear-gradient(to bottom, rgba(255,255,255,0.9), transparent);
  border-radius: 999px;
  position: relative;
  overflow: hidden;
}
.cue-line::after {
  content: '';
  position: absolute;
  top: -50%; left: 0;
  width: 100%; height: 50%;
  background: linear-gradient(to bottom, transparent, #fff);
  animation: cue-drop 2s ease-in-out infinite;
}

@keyframes cue-fade {
  0%, 100% { opacity: 0.45; }
  50% { opacity: 1; }
}
@keyframes cue-drop {
  0% { top: -50%; }
  100% { top: 110%; }
}

/* ==================== 景深 / 光效 ==================== */
.banner-scene {
  inset: -8%;
  will-change: transform;
  transform-origin: 50% 62%;
}
.banner-content {
  will-change: transform, opacity;
}

/* 大气底色 + 明暗过渡，让远山“退”进去 */
.scene-grading {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(120% 78% at 50% 6%, var(--banner-sun-glow, rgba(255, 240, 200, 0.16)), transparent 62%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.05) 0%, transparent 32%, rgba(6, 10, 22, 0.30) 100%);
  mix-blend-mode: soft-light;
}

/* 体积光：斜向光带，夜晚几乎收掉 */
.scene-shafts {
  position: absolute;
  inset: -20%;
  pointer-events: none;
  opacity: 0.32;
  mix-blend-mode: screen;
  background: repeating-linear-gradient(
    102deg,
    rgba(255, 255, 255, 0) 0 58px,
    rgba(255, 255, 255, 0.10) 58px 88px,
    rgba(255, 255, 255, 0) 88px 176px
  );
  -webkit-mask-image: radial-gradient(68% 58% at 72% 8%, #000 0%, transparent 72%);
  mask-image: radial-gradient(68% 58% at 72% 8%, #000 0%, transparent 72%);
  animation: shaft-drift 20s ease-in-out infinite alternate;
}
.scene-shafts.period-night { opacity: 0.08; }
.scene-shafts.period-sunrise,
.scene-shafts.period-sunset { opacity: 0.52; }
@keyframes shaft-drift {
  from { transform: translate3d(-2%, 0, 0); }
  to { transform: translate3d(2%, 1.5%, 0); }
}

/* 前景散景：失焦光斑做出景深“前层” */
.scene-bokeh {
  position: absolute;
  inset: 0;
  overflow: hidden;
}
.orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(16px);
  opacity: 0.30;
  background: radial-gradient(circle at 34% 32%, rgba(255, 255, 255, 0.92), var(--banner-season-accent, #fff) 52%, transparent 72%);
  animation: orb-float 16s ease-in-out infinite alternate;
  will-change: transform;
}
.o1 { width: 130px; height: 130px; left: 6%;  top: 60%; animation-duration: 18s; }
.o2 { width: 72px;  height: 72px;  right: 11%; top: 32%; opacity: 0.24; animation-duration: 13s; }
.o3 { width: 190px; height: 190px; left: 66%; top: 68%; opacity: 0.14; filter: blur(30px); animation-duration: 23s; }
.o4 { width: 44px;  height: 44px;  left: 21%; top: 24%; opacity: 0.20; animation-duration: 11s; }
.o5 { width: 96px;  height: 96px;  right: 26%; top: 76%; opacity: 0.13; filter: blur(26px); animation-duration: 20s; }
.o6 { width: 32px;  height: 32px;  left: 45%; top: 16%; opacity: 0.26; animation-duration: 9s; }
@keyframes orb-float {
  from { transform: translate3d(0, 0, 0) scale(1); }
  to   { transform: translate3d(18px, -26px, 0) scale(1.12); }
}

/* 极轻颗粒，去掉数码感 */
.scene-grain {
  position: absolute;
  inset: 0;
  opacity: 0.05;
  mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/></filter><rect width='160' height='160' filter='url(%23n)' opacity='0.6'/></svg>");
  background-size: 160px 160px;
}

.scroll-cue {
  background: none;
  border: 0;
  padding: 0;
  cursor: pointer;
}

/* ==================== 景深 / 光效分层 ==================== */
.banner-scene {
  position: absolute;
  inset: -8%;
  will-change: transform;
}
.banner-content {
  will-change: transform, opacity;
}
.banner-canvas { filter: saturate(1.06) contrast(1.03); }

/* 大气色 grading：上方暖光 + 底部压暗，加强远近层次 */
.scene-grading {
  position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(120% 70% at 50% 6%, var(--banner-sun-glow, rgba(255, 240, 200, 0.18)), transparent 62%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.05) 0%, transparent 34%, rgba(0, 0, 0, 0.30) 100%);
  mix-blend-mode: soft-light;
}

/* 体积光：斜向光束，夜间隔弱、日出日落增强 */
.scene-shafts {
  position: absolute; inset: -25%; pointer-events: none; opacity: 0.34;
  background: repeating-linear-gradient(102deg,
    rgba(255,255,255,0) 0 62px,
    rgba(255,255,255,0.10) 62px 96px,
    rgba(255,255,255,0) 96px 190px);
  -webkit-mask-image: radial-gradient(72% 62% at 72% 6%, #000 0%, transparent 72%);
  mask-image: radial-gradient(72% 62% at 72% 6%, #000 0%, transparent 72%);
  mix-blend-mode: screen;
  animation: shaft-drift 20s ease-in-out infinite alternate;
}
.scene-shafts.period-night { opacity: 0.08; }
.scene-shafts.period-sunrise, .scene-shafts.period-sunset { opacity: 0.55; }
.scene-shafts.period-noon { opacity: 0.42; }
@keyframes shaft-drift {
  from { transform: translate3d(-2%, 0, 0); }
  to { transform: translate3d(2%, 1.5%, 0); }
}

/* 前景虚焦光斑：模拟大光圈景深 */
.scene-bokeh { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.orb {
  position: absolute; border-radius: 50%; opacity: 0.32;
  background: radial-gradient(circle at 34% 32%,
    rgba(255,255,255,0.95),
    var(--banner-season-accent, #fff) 52%,
    transparent 72%);
  filter: blur(16px);
  animation: orb-float 16s ease-in-out infinite alternate;
}
.o1 { width: 130px; height: 130px; left: 7%;  top: 60%; animation-duration: 18s; }
.o2 { width: 72px;  height: 72px;  right: 11%; top: 33%; opacity: 0.26; animation-duration: 13s; }
.o3 { width: 190px; height: 190px; left: 66%; top: 68%; opacity: 0.16; filter: blur(28px); animation-duration: 23s; }
.o4 { width: 44px;  height: 44px;  left: 23%; top: 25%; opacity: 0.22; animation-duration: 11s; }
.o5 { width: 96px;  height: 96px;  right: 23%; top: 74%; opacity: 0.14; filter: blur(24px); animation-duration: 19s; }
.o6 { width: 32px;  height: 32px;  left: 45%; top: 16%; opacity: 0.28; animation-duration: 9s; }
@keyframes orb-float {
  from { transform: translate3d(0, 0, 0) scale(1); }
  to { transform: translate3d(18px, -26px, 0) scale(1.12); }
}

/* 胶片颗粒：压掉渐变色带，增加质感 */
.scene-grain {
  position: absolute; inset: 0; pointer-events: none; opacity: 0.05; mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/></filter><rect width='160' height='160' filter='url(%23n)' opacity='0.55'/></svg>");
  background-size: 160px 160px;
}

/* ==================== RESPONSIVE ==================== */
@media (max-width: 768px) {
  .banner-title { font-size: 2.75rem; }
  .banner-copy { max-width: 100%; }
}

@media (max-width: 480px) {
  .banner-title { font-size: 2.25rem; }
}

@media (max-width: 640px) {
  .home-banner { --home-nav-h: 4.625rem; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
  .scroll-cue { display: none; }
  .orb, .scene-shafts { animation: none !important; }
}

/* 移动端：去掉高开销的滤镜/混合模式与动画，滚动优先流畅 */
@media (max-width: 768px) {
  .banner-canvas { filter: none; }
  .scene-grading { mix-blend-mode: normal; opacity: 0.9; }
  .scene-grain { display: none; }
  .scene-bokeh .o3, .scene-bokeh .o5 { display: none; }
  .orb { animation: none; filter: blur(12px); }
  .scene-shafts { animation: none; opacity: 0.2; }
  .banner-scene { will-change: auto; }
}
</style>
