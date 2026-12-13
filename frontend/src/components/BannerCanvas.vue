<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

type Season = 'spring' | 'summer' | 'autumn' | 'winter'
type Period = 'sunrise' | 'morning' | 'noon' | 'evening' | 'sunset' | 'night'

const props = withDefaults(defineProps<{
  season: Season
  period: Period
  forcedSeason?: Season | null
  forcedPeriod?: string | null
}>(), {
  forcedSeason: null,
  forcedPeriod: null,
})

const emit = defineEmits<{
  (e: 'star-click', star: { name: string; desc: string; x: number; y: number }): void
}>()

const canvasRef = ref<HTMLCanvasElement | null>(null)
const ctxRef = ref<CanvasRenderingContext2D | null>(null)
const width = ref(0)
const height = ref(0)

let rafId = 0
let lastTime = 0
let onScreen = true
let io: IntersectionObserver | null = null
let lastScrollAt = 0
let lastPaintAt = 0
let scrollTick = 0
function markScroll() {
  // 合并高频 scroll 事件，只记录时间戳
  if (scrollTick) return
  scrollTick = requestAnimationFrame(() => { scrollTick = 0; lastScrollAt = performance.now() })
}
let skyClock = 0
let resizeObserver: ResizeObserver | null = null

/* ==================== SCENE TRANSITION (crossfade) ==================== */
// 季节/时段切换时：旧场景整帧淡出、新场景淡入（双离屏 Canvas 交叉淡化），
// 同时星空/太阳/月亮位置在主帧内随时间插值平滑移动。
const TRANSITION_MS = 1500
let transitionT = 1            // 0=纯旧帧，1=纯新帧
let transitionStart = 0
let transitioning = false
// 两张离屏缓冲：front（当前/新场景）与 back（旧场景快照）
let frontBuf: HTMLCanvasElement | null = null
let backBuf: HTMLCanvasElement | null = null
let frontCtx: CanvasRenderingContext2D | null = null
let backCtx: CanvasRenderingContext2D | null = null
// 星空/天体插值：切换瞬间记录旧星位，在过渡期内向新星位插值
let starPosBlend = 1           // 0=旧星位，1=新星位
let starBlendStart = 0
const STAR_BLEND_MS = 2200     // 星星移动稍慢，更像天体缓行
const savedStarPos = new Map<string, { x: number; y: number; visible: boolean }>()

function dprCap() {
  // 移动端限制到 1.5x，减少整幅场景重绘的像素量（滚动更顺，观感几乎无差）
  return Math.min(window.devicePixelRatio || 1, window.innerWidth < 768 ? 1.25 : 2)
}

function easeInOut(t: number) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2 }

function ensureBuffers(w: number, h: number) {
  const dpr = dprCap()
  if (!frontBuf) {
    frontBuf = document.createElement('canvas'); frontCtx = frontBuf.getContext('2d')
    backBuf = document.createElement('canvas'); backCtx = backBuf.getContext('2d')
  }
  for (const b of [frontBuf, backBuf!]) {
    if (b.width !== Math.round(w * dpr) || b.height !== Math.round(h * dpr)) {
      b.width = Math.round(w * dpr); b.height = Math.round(h * dpr)
    }
  }
  frontCtx?.setTransform(dpr, 0, 0, dpr, 0, 0)
  backCtx?.setTransform(dpr, 0, 0, dpr, 0, 0)
}

// 记录当前星位快照（切换前调用），供插值
function snapshotStarPositions() {
  savedStarPos.clear()
  featureStars.forEach(s => savedStarPos.set(s.id, { x: s.x, y: s.y, visible: s.visible }))
}
let particles: Particle[] = []
let clouds: Cloud[] = []
let birds: Bird[] = []
let mistLayers: MistLayer[] = []
let mountains: MountainLayer[] = []
let bgStars: BgStar[] = []
let featureStars: FeatureStar[] = []
let hoverFeature: FeatureStar | null = null
// 每帧共享的恒星时缓存（computeStarPositions 更新，太阳/月亮/银河复用）
let currentLST = 0

interface Particle {
  x: number; y: number; z: number
  vx: number; vy: number
  size: number
  rotation: number; rotationSpeed: number
  opacity: number
  phase: number
  wobble: number; wobbleSpeed: number
  type: 'petal' | 'firefly' | 'leaf' | 'snow'
}

interface Cloud {
  x: number; y: number
  puffs: { dx: number; dy: number; r: number; alpha: number }[]
  speed: number
  baseOpacity: number
  layer: number
}

interface Bird {
  x: number; y: number
  speed: number
  phase: number
  size: number
}

interface MistLayer {
  y: number
  opacity: number
  speed: number
  offset: number
}

interface MountainLayer {
  points: { x: number; y: number }[]
  opacity: number
  haze: number      // 大气透视强度 0..1（越大越远越淡）
  baseY: number     // 该层基准高度
}

interface BgStar {
  ra: number   // 赤经（小时）
  dec: number  // 赤纬（度）
  mag: number  // 视星等
  size: number
  baseAlpha: number
  twinkleSpeed: number
  phase: number
  x: number
  y: number
  visible: boolean
  alt: number  // 当前高度角（度），用于大气消光
}

interface FeatureStar {
  name: string
  desc: string
  ra: number   // 赤经（小时）
  dec: number  // 赤纬（度）
  mag: number  // 视星等（越小越亮）
  size: number
  constellation: 'dipper' | 'single'
  color: string
  x: number
  y: number
  visible: boolean
  alt: number
  id: string
}

function seededRandom(seed: number) {
  return function() {
    seed = (seed * 9301 + 49297) % 233280
    return seed / 233280
  }
}

function createNoise(rand: () => number, size = 512) {
  const data = new Float32Array(size)
  for (let i = 0; i < size; i++) data[i] = rand()
  return (x: number) => {
    const xi = Math.floor(x) % size
    const xf = x - Math.floor(x)
    const a = data[xi]
    const b = data[(xi + 1) % size]
    const t = xf * xf * (3 - 2 * xf)
    return a * (1 - t) + b * t
  }
}

function fbm(noise: (x: number) => number, x: number, octaves: number) {
  let value = 0
  let amplitude = 1
  let frequency = 1
  let max = 0
  for (let i = 0; i < octaves; i++) {
    value += noise(x * frequency) * amplitude
    max += amplitude
    amplitude *= 0.5
    frequency *= 2
  }
  return value / max
}

/* ==================== POSITION HELPERS ==================== */
// 裁剪式响应：前景内容按固定"虚拟宽度"布局（VIRTUAL_WIDTH px），
// 屏幕通过 scale + 居中平移显示它。窄屏只显示虚拟场景的中间一段，
// 左右超出部分被自然裁掉，元素尺寸/间距不再随屏幕宽度压缩。
const REF_HEIGHT = 760       // 参考高度（虚拟坐标系的垂直基准）
const VIRTUAL_WIDTH = 1200   // 虚拟场景宽度（元素按此宽度布局）

// 返回把虚拟场景映射到屏幕的变换参数：scale 与水平居中偏移。
function sceneView(w: number, h: number): { scale: number; offsetX: number; offsetY: number } {
  // 以高度为基准缩放（保证垂直铺满且元素大小随高度走）；
  // 若屏幕过宽导致两侧露白，则改用宽度基准（此时垂直方向超高裁掉上下）。
  const scale = Math.max(h / REF_HEIGHT, w / VIRTUAL_WIDTH)
  const offsetX = (w - VIRTUAL_WIDTH * scale) / 2
  const offsetY = (h - REF_HEIGHT * scale) / 2
  return { scale, offsetX, offsetY }
}

// 应用裁剪式场景变换：之后用虚拟坐标（0..VIRTUAL_WIDTH, 0..REF_HEIGHT）绘制。
function applySceneView(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const { scale, offsetX, offsetY } = sceneView(w, h)
  ctx.translate(offsetX, offsetY)
  ctx.scale(scale, scale)
}
function groundY(h: number, x: number): number {
  const gy = h * 0.70
  return gy + Math.sin(x * 0.012) * 10 + Math.sin(x * 0.0035) * 22 + Math.sin(x * 0.028) * 4
}
function waterEdge(h: number, x: number): number {
  return h * 0.78 + Math.sin(x * 0.004) * 6
}
function shoreY(h: number, x: number): number {
  const g = groundY(h, x)
  const e = waterEdge(h, x)
  const t = 0.55 + Math.sin(x * 0.002) * 0.1
  return g + (e - g) * t
}

/* ==================== SUN / MOON EPHEMERIS ==================== */
// 简化太阳视位置（精度 ~1°，够横幅用）：平黄经 + 中心差 → 视黄经 → 黄赤交角转赤道坐标
function sunEquatorial(d: Date): { ra: number; dec: number } {
  const jd = d.getTime() / 86400000 + 2440587.5
  const T = (jd - 2451545.0) / 36525
  const L0 = (280.46646 + 36000.76983 * T) % 360          // 平黄经
  const M = (357.52911 + 35999.05029 * T) % 360           // 平近点角
  const Mrad = M * Math.PI / 180
  const C = (1.914602 - 0.004817 * T) * Math.sin(Mrad) + 0.019993 * Math.sin(2 * Mrad) + 0.000289 * Math.sin(3 * Mrad)
  const trueLong = (L0 + C) * Math.PI / 180               // 视黄经
  const eps = (23.439291 - 0.0130042 * T) * Math.PI / 180 // 黄赤交角
  const ra = Math.atan2(Math.cos(eps) * Math.sin(trueLong), Math.cos(trueLong))
  const dec = Math.asin(Math.sin(eps) * Math.sin(trueLong))
  return { ra: ((ra * 180 / Math.PI) / 15 + 24) % 24, dec: dec * 180 / Math.PI }
}

// 简化月亮视位置（精度 ~0.3°）：平黄经 + 主要周期项
function moonEquatorial(d: Date): { ra: number; dec: number } {
  const jd = d.getTime() / 86400000 + 2440587.5
  const T = (jd - 2451545.0) / 36525
  const Lm = (218.3164477 + 481267.88123421 * T) % 360     // 平黄经
  const Mm = (134.9633964 + 477198.8675055 * T) % 360      // 月平近点角
  const Ms = (357.5291092 + 35999.0502909 * T) % 360       // 日平近点角
  const D = (297.8501921 + 445267.1114034 * T) % 360       // 平距角
  const F = (93.272095 + 483202.0175233 * T) % 360         // 升交距角
  const toR = Math.PI / 180
  // 主摄动项（Chapront 简化前 6 项）
  const dLon = 6.289 * Math.sin(Mm * toR)
    + 1.274 * Math.sin((2 * D - Mm) * toR)
    + 0.658 * Math.sin(2 * D * toR)
    + 0.214 * Math.sin(2 * Mm * toR)
    - 0.186 * Math.sin(Ms * toR)
    - 0.114 * Math.sin(2 * F * toR)
  const dLat = 5.128 * Math.sin(F * toR)
    + 0.281 * Math.sin((Mm + F) * toR)
    + 0.278 * Math.sin((Mm - F) * toR)
    + 0.173 * Math.sin((2 * D - F) * toR)
  const lon = (Lm + dLon) * toR
  const lat = dLat * toR
  const eps = 23.439 * toR
  const ra = Math.atan2(Math.sin(lon) * Math.cos(eps) - Math.tan(lat) * Math.sin(eps), Math.cos(lon))
  const dec = Math.asin(Math.sin(lat) * Math.cos(eps) + Math.cos(lat) * Math.sin(eps) * Math.sin(lon))
  return { ra: ((ra * 180 / Math.PI) / 15 + 24) % 24, dec: dec * 180 / Math.PI }
}

// 将天体赤道坐标投影到画布；在地平下或视野外返回 null
function projectBody(raH: number, decDeg: number, w: number, h: number): { x: number; y: number; alt: number } | null {
  const { alt, az } = equatorialToHorizontal(raH, decDeg, currentLST)
  const appAlt = apparentAltitude(alt)
  const p = projectToCanvas(appAlt, az)
  if (!p) return null
  return { x: p.rx * w, y: p.ry * h, alt: appAlt }
}

function sunPos(w: number, h: number): { x: number; y: number; intensity: number } {
  const sun = sunEquatorial(currentObserverTime())
  const p = projectBody(sun.ra, sun.dec, w, h)
  // 太阳在地平下或出界 → 用时段兜底位置（强度 0）
  if (!p) return { x: w * 0.5, y: -100, intensity: 0 }
  const intensity = props.period === 'noon' ? 1
    : props.period === 'morning' || props.period === 'evening' ? 0.88
    : props.period === 'sunrise' || props.period === 'sunset' ? 0.95 : 0
  return { x: p.x, y: p.y, intensity }
}

function moonPos(w: number, h: number): { x: number; y: number } | null {
  const moon = moonEquatorial(currentObserverTime())
  const p = projectBody(moon.ra, moon.dec, w, h)
  if (!p || p.alt < 3) return null
  return { x: p.x, y: p.y }
}

/* ==================== PALETTES ==================== */
const skyPalettes: Record<Season, Record<Period, string[]>> = {
  spring: {
    sunrise: ['#5a6ab0', '#9a7ab8', '#d08aa8', '#f0a898', '#ffc898', '#ffe0b0'],
    morning: ['#a8d8f0', '#c0e4f4', '#d8f0e4', '#e8f4d8', '#d8ecc8', '#c8e4c0'],
    noon: ['#7ec8e8', '#9ad4ec', '#b8e0f0', '#d0ece4', '#e0f0dc', '#d0e8d0'],
    evening: ['#8a7ab8', '#c87a98', '#f09878', '#ffb888', '#ffd0a0', '#f0b890'],
    sunset: ['#6a4a88', '#a04a78', '#d05a68', '#f07a58', '#ff9868', '#ffb880'],
    night: ['#0a0f28', '#101638', '#161c48', '#101638', '#0a0f28', '#050818'],
  },
  summer: {
    sunrise: ['#5a6aa8', '#9a78b0', '#d08aa0', '#f0a890', '#ffc890', '#ffe0a8'],
    morning: ['#6ab8e8', '#88c8f0', '#a8d8f8', '#c8e8f8', '#e0f0f8', '#f0f8fc'],
    noon: ['#3a9bd5', '#5ab0e0', '#7ac4ea', '#9ad8f4', '#b8e8f8', '#d0f0fc'],
    evening: ['#8a78b0', '#c87890', '#f09870', '#ffb880', '#ffd098', '#f0b888'],
    sunset: ['#684880', '#a04870', '#d05860', '#f07850', '#ff9860', '#ffb878'],
    night: ['#0a0a20', '#12122a', '#1a1a34', '#12122a', '#0a0a20', '#060614'],
  },
  autumn: {
    sunrise: ['#6a5a90', '#a87898', '#d08888', '#f0a878', '#ffc088', '#ffd8a0'],
    morning: ['#e8d0a0', '#f0dcb0', '#f8e8c0', '#f0dcb0', '#e8d0a0', '#d8c090'],
    noon: ['#d4a850', '#e0b860', '#ecc878', '#f4d488', '#f0d080', '#e0c070'],
    evening: ['#8a6890', '#c07878', '#f09060', '#ffa878', '#ffc090', '#f0a880'],
    sunset: ['#684870', '#a05868', '#c85858', '#e87850', '#ff9868', '#ffb080'],
    night: ['#141020', '#1c1830', '#242040', '#1c1830', '#141020', '#0c0818'],
  },
  winter: {
    sunrise: ['#7a6a98', '#a888a8', '#c8a0a8', '#e0b8a0', '#f0d0b0', '#f8e0c8'],
    morning: ['#c8d8e8', '#d4e0ec', '#e0e8f0', '#ecf0f4', '#e0e8f0', '#d4e0ec'],
    noon: ['#b0c8dc', '#c0d4e4', '#d0e0ec', '#e0e8f0', '#e8eef4', '#e0e8f0'],
    evening: ['#9888a8', '#b098b0', '#c8a8a8', '#d8b898', '#e8c8a8', '#f0d8b8'],
    sunset: ['#887898', '#a888a0', '#c89898', '#e0a888', '#f0c098', '#f8d0a8'],
    night: ['#080c18', '#0e1424', '#141c30', '#0e1424', '#080c18', '#040610'],
  },
}

function lerpColor(a: string, b: string, t: number): string {
  const pa = parseInt(a.slice(1), 16)
  const pb = parseInt(b.slice(1), 16)
  const r = Math.round(((pa >> 16) & 255) * (1 - t) + ((pb >> 16) & 255) * t)
  const g = Math.round(((pa >> 8) & 255) * (1 - t) + ((pb >> 8) & 255) * t)
  const b2 = Math.round((pa & 255) * (1 - t) + (pb & 255) * t)
  return '#' + ((r << 16) | (g << 8) | b2).toString(16).padStart(6, '0')
}

function hexToRgb(hex: string): { r: number; g: number; b: number } {
  const c = parseInt(hex.slice(1), 16)
  return { r: (c >> 16) & 255, g: (c >> 8) & 255, b: c & 255 }
}

function hexToRgba(hex: string, a: number): string {
  const { r, g, b } = hexToRgb(hex)
  return `rgba(${r},${g},${b},${a})`
}

function adjustColorForPeriod(hex: string, period: Period): string {
  const { r, g, b } = hexToRgb(hex)
  if (period === 'night') {
    return '#' + ((Math.round(r * 0.18) << 16) | (Math.round(g * 0.2) << 8) | Math.round(b * 0.3)).toString(16).padStart(6, '0')
  }
  if (period === 'sunset' || period === 'evening') {
    return '#' + ((Math.min(255, Math.round(r * 1.1 + 30)) << 16) | (Math.round(g * 0.82) << 8) | Math.round(b * 0.68)).toString(16).padStart(6, '0')
  }
  if (period === 'sunrise') {
    return '#' + ((Math.min(255, Math.round(r * 1.1 + 25)) << 16) | (Math.round(g * 0.9 + 10) << 8) | Math.round(b * 0.85)).toString(16).padStart(6, '0')
  }
  return hex
}

/* ==================== STARS DATA ==================== */
// 观测点纬度（北纬，度）。中国大部地区约 20°~50°N，取中原 ~35°N。
const OBSERVER_LAT = 35
// 画布可见的天区：方位角范围（度，0=北 90=东 180=南 270=西），最亮星可达的最高高度（度）。
const VIEW_AZ_MIN = 100
const VIEW_AZ_SPAN = 160
const VIEW_ALT_TOP = 78

// 季节代表日期（DEV 季节覆盖时使用）：以当季中气为准
const SEASON_DATE: Record<Season, { month: number; day: number }> = {
  spring: { month: 2, day: 20 },   // 春分 3/20
  summer: { month: 5, day: 21 },   // 夏至 6/21
  autumn: { month: 8, day: 23 },   // 秋分 9/23
  winter: { month: 11, day: 21 },  // 冬至 12/21
}
// 时段代表时刻（DEV 时段覆盖时使用，本地小时）
const PERIOD_HOUR: Record<string, number> = {
  sunrise: 6.5, morning: 9, noon: 12, evening: 18, sunset: 19, night: 23,
}

function currentObserverTime(): Date {
  const t = new Date()
  // 季节：优先 DEV 强制，否则用当前展示季节 → 该季代表日期，保证星空与画面季节一致
  const seasonKey = props.forcedSeason ?? props.season
  const s = SEASON_DATE[seasonKey]
  if (s) t.setMonth(s.month, s.day)
  // 时刻：优先 DEV 强制，否则夜晚按 23:00、其余按各时段代表时刻 → 星空与画面明暗一致
  const periodKey = props.forcedPeriod ?? props.period
  const h = periodKey ? PERIOD_HOUR[periodKey] : null
  if (h !== null && h !== undefined) {
    const hh = Math.floor(h), mm = Math.round((h - hh) * 60)
    t.setHours(hh, mm, 0, 0)
  }
  return t
}

// 地方恒星时（小时角制）：由公转（日期）+ 自转（时刻）共同决定
function localSiderealHours(d: Date): number {
  const start = new Date(d.getFullYear(), 0, 0)
  const dayOfYear = (d.getTime() - start.getTime()) / 86400000
  const lstDeg = (100.46 + 0.985647 * dayOfYear + d.getHours() * 15 + d.getMinutes() * 0.25) % 360
  return ((lstDeg + 360) % 360) / 15
}

// 岁差：J2000 赤经/赤纬 → 当日。北天极绕黄极 ~25800 年一周，约 +50.3″/年沿赤经方向。
// 近似：对当前年份偏移做一阶修正，足够 50 年内精度（误差 <0.5°）。
function precessRaDec(raH: number, decDeg: number, year: number): { ra: number; dec: number } {
  const t = (year - 2000) / 100            // 世纪
  const raDeg = raH * 15
  // 岁差常数（IAU1976，秒/世纪）：m = 3.07496 + 1.33609e-3·sin ε·sin α ...
  // 简化一阶：Δα(″) = (4606.2·sin ε·cos δ + 3200.9·cos ε·sin δ·sin α ... ) 太繁，用近似线性：
  const dRaSec = (307.2 + 143.3 * Math.tan(decDeg * Math.PI / 180) * Math.sin(raDeg * Math.PI / 180)) * t // 角秒
  const dDecSec = (143.3 * Math.cos(raDeg * Math.PI / 180)) * t                                            // 角秒
  return { ra: raH + dRaSec / 3600 / 15, dec: decDeg + dDecSec / 3600 }
}

// 赤道坐标(赤经/赤纬) → 地平坐标(高度角 alt / 方位角 az)，单位为度
function equatorialToHorizontal(raH: number, decDeg: number, lstH: number): { alt: number; az: number } {
  const H = (lstH - raH) * 15 * Math.PI / 180          // 时角
  const dec = decDeg * Math.PI / 180
  const lat = OBSERVER_LAT * Math.PI / 180
  const sinAlt = Math.sin(dec) * Math.sin(lat) + Math.cos(dec) * Math.cos(lat) * Math.cos(H)
  const alt = Math.asin(sinAlt)
  const az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(lat) - Math.tan(dec) * Math.cos(lat))
  // atan2 结果：0=南，东负西正 → 换算为 0=北，顺时针（向东增大）
  let azDeg = az * 180 / Math.PI + 180
  azDeg = (azDeg + 360) % 360
  return { alt: alt * 180 / Math.PI, az: azDeg }
}

// 大气折射：低高度视星被抬高（Sæmundsson 公式），让贴地星也能露出
function apparentAltitude(trueAlt: number): number {
  if (trueAlt < -1) return trueAlt
  return trueAlt + 1.02 / Math.tan((trueAlt + 10.3 / (trueAlt + 5.11)) * Math.PI / 180) / 60
}

// 大气消光：星光穿过大气随高度衰减，k≈0.25 星等/大气质量（良好夜空）
function extinctMag(mag: number, alt: number): number {
  const zm = (90 - alt) * Math.PI / 180
  const airMass = 1 / Math.max(0.05, Math.cos(zm))       // 平面近似，天顶=1
  return mag + 0.25 * (airMass - 1)
}

// 视星等 → 画布半径（px）。亮星(mag≈0)≈3.4px，暗星保底 0.55px 保证可见
function magToSize(mag: number): number {
  return Math.max(0.55, 3.4 * Math.pow(10, -0.15 * mag))
}
// 视星等 → 基础亮度 0..1。暗星保底 0.09，保证小星不至于消失
function magToAlpha(mag: number): number {
  return Math.min(1, Math.max(0.09, Math.pow(10, -0.30 * mag)))
}

// 地平坐标 → 画布相对坐标（rx, ry ∈ 0..1）；不可见返回 null
function projectToCanvas(alt: number, az: number): { rx: number; ry: number } | null {
  if (alt < 4) return null                                   // 地平线以下/贴地不可见
  let azRel = az - VIEW_AZ_MIN
  if (azRel < 0 || azRel > VIEW_AZ_SPAN) return null         // 视野外（屋后背向的一侧）
  const rx = azRel / VIEW_AZ_SPAN
  const ry = Math.max(0.02, 0.62 - (alt / VIEW_ALT_TOP) * 0.55)  // 高度越高越靠上
  return { rx, ry }
}

function initStars() {
  const rand = seededRandom(42)
  bgStars = []
  // 亮星目录（真实 J2000，星等 0~4.5）——骨架，保证主要星座形状正确
  const BRIGHT: Array<[number, number, number]> = [
    [6.752, -16.72, -1.46], [18.616, 38.78, 0.03], [5.919, 7.41, 0.50], [5.278, 45.99, 0.08],
    [14.261, 19.18, 0.05], [12.695, -59.69, 0.76], [5.242, -8.20, 0.12], [7.655, 5.22, 0.34],
    [4.598, 16.51, 0.85], [7.577, 31.89, 1.14], [16.490, -26.43, 0.96], [20.690, 45.28, 1.25],
    [13.420, -11.16, 0.97], [13.578, 49.31, 1.86], [10.140, 11.97, 1.35], [11.062, 61.75, 1.79],
    [2.530, 89.26, 1.98], [12.900, 55.96, 1.77], [11.031, 56.38, 2.37], [11.897, 53.69, 2.44],
    [12.257, 57.03, 3.31], [13.399, 54.93, 2.27], [23.079, 15.21, 2.48], [19.846, 8.87, 0.77],
    [6.400, -52.70, 1.68], [14.846, 74.16, 2.08], [18.982, 32.69, 3.52], [22.961, 29.38, 2.42],
    [0.945, 60.72, 2.23], [0.140, 29.09, 2.06], [17.792, -40.13, 1.87], [4.850, 8.90, 3.53],
  ]
  BRIGHT.forEach(([ra, dec, mag]) => {
    bgStars.push({
      ra, dec, mag,
      size: magToSize(mag),
      baseAlpha: magToAlpha(mag),
      twinkleSpeed: 0.5 + rand() * 2,
      phase: rand() * Math.PI * 2,
      x: 0, y: 0, visible: false, alt: 0,
    })
  })
  // 较暗的补充星场：按真实星等分布（越暗越多），并向银河带（银纬低处）加权。
  // 银河中心方向约在赤经 17.8h、赤纬 -29°（人马），银河带横跨天鹅—天鹰—人马—天蝎—船底。
  const milkyRa = 17.8, milkyDec = -29
  for (let i = 0; i < 6000; i++) {
    // 星等分布：dN/dm ∝ 10^(0.6m) → 反变换采样，极限星等 ~7
    const mag = Math.min(7.0, 1.8 + Math.log10(1 + rand() * 400) / 0.6)
    // 约 55% 向银河带聚集（沿银道面），其余均匀
    let ra: number, dec: number
    if (rand() < 0.55) {
      const along = (rand() - 0.5) * 14
      const across = (rand() - 0.5) * 34
      ra = (milkyRa + along + 24) % 24
      dec = Math.max(-35, Math.min(80, milkyDec + 42 + across))
    } else {
      // 均匀分布但偏向南半天（观测者 35°N 可见天区，dec 大致 -30°~+75° 最常出现）
      ra = rand() * 24
      dec = -30 + rand() * 105
    }
    bgStars.push({
      ra, dec, mag,
      size: magToSize(mag),
      baseAlpha: magToAlpha(mag) * 0.9,
      twinkleSpeed: 0.5 + rand() * 2,
      phase: rand() * Math.PI * 2,
      x: 0, y: 0, visible: false, alt: 0,
    })
  }

  featureStars = []
  const add = (ra: number, dec: number, mag: number, name: string, desc: string,
    constellation: FeatureStar['constellation'], color: string, id: string) => {
    featureStars.push({ ra, dec, mag, name, desc, size: magToSize(mag), constellation, color, x: 0, y: 0, visible: false, alt: 0, id })
  }

  // 北斗七星（大熊座，J2000，视星等）
  add(11.062, 61.75, 1.79, '天枢 Dubhe', '大熊座 α，北斗七星之首，"贪狼星"。与天璇连线延长五倍即达北极星。', 'dipper', '#cfe8ff', '天枢')
  add(11.031, 56.38, 2.37, '天璇 Merak', '大熊座 β，"巨门星"。与天枢连线延长五倍即达北极星。', 'dipper', '#cfe8ff', '天璇')
  add(11.897, 53.69, 2.44, '天玑 Phecda', '大熊座 γ，"禄存星"，斗身与斗柄的分界。', 'dipper', '#cfe8ff', '天玑')
  add(12.257, 57.03, 3.31, '天权 Megrez', '大熊座 δ，"文曲星"，斗身最暗的一颗（3.3 等），主文运。', 'dipper', '#cfe8ff', '天权')
  add(12.900, 55.96, 1.77, '玉衡 Alioth', '大熊座 ε，"廉贞星"，北斗七星中最亮的一颗（1.8 等）。', 'dipper', '#cfe8ff', '玉衡')
  add(13.399, 54.93, 2.27, '开阳 Mizar', '大熊座 ζ，"武曲星"。著名的目视双星，旁有 4 等暗星"辅"。', 'dipper', '#cfe8ff', '开阳')
  add(13.792, 49.31, 1.86, '摇光 Alkaid', '大熊座 η，"破军星"，斗柄的末端。', 'dipper', '#cfe8ff', '摇光')

  // 北极星（小熊座 α）
  add(2.530, 89.26, 1.98, '北极星 Polaris', '小熊座 α，几乎正对地球自转轴（赤纬 +89.3°），是夜空的"定盘星"。北斗七星绕它四季旋转。', 'single', '#ffe9c0', 'polaris')

  // 夏季大三角
  add(18.616, 38.78, 0.03, '织女星 Vega', '天琴座 α，0 等星，夜空第五亮星，"夏季大三角"的一角，与牵牛星隔银河相望。', 'single', '#dfe8ff', 'vega')
  add(19.846, 8.87, 0.77, '牛郎星 Altair', '天鹰座 α，即河鼓二，与织女星遥遥相对，"夏季大三角"之一。', 'single', '#ffe8d0', 'altair')
  add(20.690, 45.28, 1.25, '天津四 Deneb', '天鹅座 α，"夏季大三角"的第三角，银河渡口"天津"所在，蓝白超巨星。', 'single', '#e8e4ff', 'deneb')

  // 冬季星座
  add(5.919, 7.41, 0.50, '参宿四 Betelgeuse', '猎户座 α，红色超巨星（0.5 等，色温低偏橙红），冬夜"猎户"的右肩。', 'single', '#ff9a5a', 'betelgeuse')
  add(6.752, -16.72, -1.46, '天狼星 Sirius', '大犬座 α，全天最亮恒星（-1.5 等），冬夜南方低空最耀眼的一点，常闪彩色光芒。', 'single', '#eaf2ff', 'sirius')
  add(5.242, -8.20, 0.12, '参宿七 Rigel', '猎户座 β，蓝超巨星（0.1 等），猎户左足，光度约为太阳的 12 万倍。', 'single', '#cfe4ff', 'rigel')
  add(7.655, 5.22, 0.34, '南河三 Procyon', '小犬座 α，"冬季大三角"之一，与天狼星、参宿四鼎足而立。', 'single', '#f4f0e0', 'procyon')

  // 秋季之星
  add(23.079, 15.21, 2.48, '室宿一 Markab', '飞马座 α，秋季"飞马四边形"的一角，秋夜星空的坐标原点。', 'single', '#f2ecff', 'markab')

  // 春季之星
  add(10.140, 11.97, 1.35, '轩辕十四 Regulus', '狮子座 α，"春之王者"，春夜南方天空中狮子的心脏。', 'single', '#eaffea', 'regulus')
  add(14.261, 19.18, 0.05, '大角星 Arcturus', '牧夫座 α，春夜最亮星（0 等，橙色），沿北斗斗柄弧线延伸即可找到——"斗柄指东，天下皆春"。', 'single', '#ffcf9e', 'arcturus')
}

// 由真实日期/时刻计算所有星的画布坐标（自转 + 公转 + 岁差 + 大气折射/消光）
function computeStarPositions(w: number, h: number) {
  const now = currentObserverTime()
  const lst = localSiderealHours(now)
  currentLST = lst
  const year = now.getFullYear() + now.getMonth() / 12
  const place = (s: { ra: number; dec: number; mag: number }) => {
    const p = precessRaDec(s.ra, s.dec, year)
    const { alt, az } = equatorialToHorizontal(p.ra, p.dec, lst)
    const appAlt = apparentAltitude(alt)                 // 折射抬升
    return { appAlt, az, mag: extinctMag(s.mag, Math.max(0, appAlt)) }  // 消光增暗
  }
  featureStars.forEach(s => {
    const { appAlt, az, mag } = place(s)
    const p = projectToCanvas(appAlt, az)
    if (p) { s.x = p.rx * w; s.y = p.ry * h; s.visible = true; s.alt = appAlt; s.size = magToSize(mag) }
    else { s.visible = false; s.alt = appAlt }
    // 场景切换插值：从快照旧位置平滑移动到新星位
    if (starPosBlend < 1) {
      const old = savedStarPos.get(s.id)
      if (old) {
        const t = starPosBlend
        if (old.visible && s.visible) {
          s.x = old.x + (s.x - old.x) * t
          s.y = old.y + (s.y - old.y) * t
        } else if (!old.visible && s.visible) {
          // 新星淡入：从下方升起
          s.y = s.y + (1 - t) * 30
        }
      }
    }
  })
  bgStars.forEach(s => {
    const { appAlt, az, mag } = place(s)
    const p = projectToCanvas(appAlt, az)
    if (p) { s.x = p.rx * w; s.y = p.ry * h; s.visible = true; s.alt = appAlt; s.size = magToSize(mag); s.baseAlpha = magToAlpha(mag) * 0.9 }
    else { s.visible = false; s.alt = appAlt }
  })
}

/* ==================== INIT ==================== */
function initParticles() {
  particles = []
  const rand = seededRandom(props.season === 'spring' ? 123 : props.season === 'summer' ? 456 : props.season === 'autumn' ? 789 : 999)

  const spawn = (type: Particle['type']): Particle => {
    const z = 0.3 + rand() * 0.7
    return {
      x: rand() * width.value, y: rand() * height.value, z,
      vx: (rand() - 0.5) * 0.25 * z,
      vy: (0.15 + rand() * 0.35) * z,
      size: (type === 'firefly' ? 2.2 : type === 'snow' ? 2 : 4) * z,
      rotation: rand() * Math.PI * 2,
      rotationSpeed: (rand() - 0.5) * 0.015,
      opacity: 0.5 + rand() * 0.5,
      phase: rand() * Math.PI * 2,
      wobble: rand() * 25,
      wobbleSpeed: 0.4 + rand() * 1.2,
      type
    }
  }

  // Fireflies only on summer evenings/nights
  const showFireflies = props.season === 'summer' && (props.period === 'evening' || props.period === 'night' || props.period === 'sunset')
  // 小屏按面积降低粒子密度（数量过多时移动端掉帧明显）
  const density = Math.max(0.55, Math.min(1, width.value / 1440))
  const count = (base: number) => Math.round(base * density)
  if (props.season === 'spring') for (let i = 0; i < count(30); i++) particles.push(spawn('petal'))
  if (showFireflies) for (let i = 0; i < count(26); i++) particles.push(spawn('firefly'))
  if (props.season === 'autumn') for (let i = 0; i < count(38); i++) particles.push(spawn('leaf'))
  if (props.season === 'winter') for (let i = 0; i < count(50); i++) particles.push(spawn('snow'))
}

function initClouds() {
  clouds = []
  const rand = seededRandom(555)
  for (let i = 0; i < 8; i++) {
    const puffs: Cloud['puffs'] = []
    const puffCount = 5 + Math.floor(rand() * 5)
    for (let p = 0; p < puffCount; p++) {
      puffs.push({
        dx: (rand() - 0.5) * 120,
        dy: (rand() - 0.5) * 35,
        r: 30 + rand() * 45,
        alpha: 0.7 + rand() * 0.3
      })
    }
    clouds.push({
      x: rand() * width.value,
      y: height.value * (0.06 + rand() * 0.22),
      puffs,
      speed: 0.000012 + rand() * 0.000018,
      baseOpacity: 0.2 + rand() * 0.3,
      layer: i < 4 ? 0 : 1  // 0: 日下（可透光）, 1: 日上（可染色）
    })
  }
}

function initBirds() {
  birds = []
  const rand = seededRandom(777)
  for (let i = 0; i < 6; i++) {
    birds.push({
      x: rand() * width.value,
      y: height.value * (0.12 + rand() * 0.18),
      speed: 0.000025 + rand() * 0.000035,
      phase: rand() * Math.PI * 2,
      size: 7 + rand() * 6
    })
  }
}

function initMist() {
  mistLayers = []
  for (let i = 0; i < 4; i++) {
    mistLayers.push({
      y: height.value * (0.42 + i * 0.07),
      opacity: 0.06 + i * 0.035,
      speed: 0.000008 + i * 0.000003,
      offset: Math.random() * 1000
    })
  }
}

/* ==================== DRAW: SKY ==================== */
function drawSky(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const palette = skyPalettes[props.season][props.period]
  const grad = ctx.createLinearGradient(0, 0, 0, h)
  palette.forEach((color, i) => grad.addColorStop(i / (palette.length - 1), color))
  ctx.fillStyle = grad
  ctx.fillRect(0, 0, w, h)

  // Horizon atmospheric glow
  if (props.period !== 'night') {
    const sun = sunPos(w, h)
    const glow = ctx.createRadialGradient(sun.x, h * 0.5, 0, sun.x, h * 0.5, w * 0.9)
    const glowColor = props.period === 'sunrise' || props.period === 'sunset'
      ? 'rgba(255, 150, 80, 0.25)'
      : props.period === 'noon' ? 'rgba(255, 255, 245, 0.12)' : 'rgba(255, 255, 255, 0.1)'
    glow.addColorStop(0, glowColor)
    glow.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.fillStyle = glow
    ctx.fillRect(0, 0, w, h)
  }
}

/* ==================== DRAW: STARS ==================== */
function drawStars(ctx: CanvasRenderingContext2D, w: number, h: number, time: number) {
  if (props.period !== 'night') return

  computeStarPositions(w, h)

  // 银河：银道坐标 → 赤道 → 地平投影。
  // 由两层构成：① 柔和银光带（screen 叠加）；② 密集暗星点带 + "大裂谷"暗尘带。
  const year = currentObserverTime().getFullYear() + currentObserverTime().getMonth() / 12
  // 银道(l,b) → 赤道(ra,dec)（北银极 ra=12h51.4m dec=+27.13°，升交银经 32.93°）
  const galToEq = (l: number, b: number): { ra: number; dec: number } => {
    const lR = l * Math.PI / 180, bR = b * Math.PI / 180
    const ncpRa = 12.855 * 15 * Math.PI / 180, ncpDec = 27.13 * Math.PI / 180, l0 = 32.93 * Math.PI / 180
    const sinDec = Math.sin(ncpDec) * Math.sin(bR) + Math.cos(ncpDec) * Math.cos(bR) * Math.cos(lR - l0 + Math.PI / 2)
    const dec = Math.asin(sinDec)
    const ra = ncpRa - Math.atan2(
      Math.cos(bR) * Math.sin(lR - l0 + Math.PI / 2),
      Math.cos(ncpDec) * Math.sin(bR) - Math.sin(ncpDec) * Math.cos(bR) * Math.cos(lR - l0 + Math.PI / 2)
    ) + Math.PI
    return { ra: ((ra * 180 / Math.PI) / 15 + 24) % 24, dec: dec * 180 / Math.PI }
  }
  const projGal = (l: number, b: number): { x: number; y: number } | null => {
    const eq = galToEq(l, b)
    const pp = precessRaDec(eq.ra, eq.dec, year)
    const { alt, az } = equatorialToHorizontal(pp.ra, pp.dec, currentLST)
    const p = projectToCanvas(apparentAltitude(alt), az)
    if (!p) return null
    return { x: p.rx * w, y: p.ry * h }
  }

  // ① 银光带（沿银经 0~360 扫一遍，screen 叠加成连续光带）
  ctx.save()
  ctx.globalCompositeOperation = 'screen'
  for (let l = 0; l < 360; l += 3) {
    for (let b = -14; b <= 14; b += 7) {
      const p = projGal(l, b)
      if (!p) continue
      // 银心方向(l≈0)最亮，反银心(l≈180)最暗；银纬衰减
      const centerBoost = Math.exp(-Math.pow((l > 180 ? 360 - l : l) / 60, 2)) * 0.6 + 0.4
      const latFall = Math.cos(b * Math.PI / 180)
      const alpha = 0.02 * centerBoost * latFall
      const r = w * 0.035
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r)
      g.addColorStop(0, `rgba(200,205,235,${alpha})`)
      g.addColorStop(0.5, `rgba(175,185,225,${alpha * 0.7})`)
      g.addColorStop(1, 'rgba(160,175,220,0)')
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill()
    }
  }
  ctx.restore()

  // ② 大裂谷暗尘带（银经 l≈0~60，银纬略偏负，遮挡背景的暗条）
  ctx.save()
  for (let l = 350; l < 430; l += 2) {
    const ll = l % 360
    for (let b = -6; b <= 2; b += 4) {
      const p = projGal(ll, b)
      if (!p) continue
      const r = w * 0.03
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r)
      g.addColorStop(0, 'rgba(6,8,16,0.35)')
      g.addColorStop(1, 'rgba(6,8,16,0)')
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill()
    }
  }
  ctx.restore()

  // ③ 银河星点：沿银道随机撒 900 颗小星，密度随银纬指数衰减
  const mrand = seededRandom(20250601)
  for (let i = 0; i < 900; i++) {
    const l = mrand() * 360
    const b = (mrand() + mrand() + mrand() - 1.5) * 12   // 近似高斯，集中银道面
    const p = projGal(l, b)
    if (!p) continue
    const mag = 4.5 + mrand() * 2.0
    const s = magToSize(mag)
    const a = magToAlpha(mag) * (0.5 + mrand() * 0.5)
    ctx.fillStyle = `rgba(235,238,255,${a})`
    ctx.beginPath(); ctx.arc(p.x, p.y, s, 0, Math.PI * 2); ctx.fill()
  }

  // Background stars with soft glow
  bgStars.forEach((s) => {
    if (!s.visible) return
    const x = s.x, y = s.y
    const tw = Math.sin(time * 0.001 * s.twinkleSpeed + s.phase) * 0.5 + 0.5
    const alpha = s.baseAlpha * (0.5 + tw * 0.5)
    const size = s.size * (0.8 + tw * 0.4)
    if (size > 1.6) {   // 只有较亮星才画光晕，暗星单点，省性能
      const g = ctx.createRadialGradient(x, y, 0, x, y, size * 3)
      g.addColorStop(0, 'rgba(255,255,255,' + alpha * 0.6 + ')')
      g.addColorStop(1, 'rgba(255,255,255,0)')
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(x, y, size * 3, 0, Math.PI * 2); ctx.fill()
    }
    ctx.fillStyle = 'rgba(255,255,255,' + alpha + ')'
    ctx.beginPath(); ctx.arc(x, y, Math.max(0.55, size), 0, Math.PI * 2); ctx.fill()
  })

  // Big Dipper constellation lines
  const dipperStars = featureStars.filter(s => s.constellation === 'dipper')
  if (dipperStars.length === 7 && dipperStars.every(s => s.visible)) {
    ctx.strokeStyle = 'rgba(180, 210, 255, 0.28)'
    ctx.lineWidth = 1
    ctx.setLineDash([6, 6])
    ctx.beginPath()
    // Bowl: 天枢-天璇-天玑-天权 (loop), handle: 天权-玉衡-开阳-摇光
    const order = [0, 1, 2, 3, 0]  // 天枢→天璇→天玑→天权→天枢 (bowl)
    order.forEach((idx, i) => {
      const s = dipperStars[idx]
      if (i === 0) ctx.moveTo(s.x, s.y); else ctx.lineTo(s.x, s.y)
    })
    ctx.moveTo(dipperStars[3].x, dipperStars[3].y)  // 天权
    ctx.lineTo(dipperStars[4].x, dipperStars[4].y)  // 玉衡
    ctx.lineTo(dipperStars[5].x, dipperStars[5].y)  // 开阳
    ctx.lineTo(dipperStars[6].x, dipperStars[6].y)  // 摇光
    ctx.stroke()
    ctx.setLineDash([])
  }

  // Feature stars with glow + cross sparkle（亮度/颜色随视星等）
  featureStars.forEach(s => {
    if (!s.visible) return
    const tw = Math.sin(time * 0.0012 + s.x * 0.01) * 0.3 + 0.7
    const bright = magToAlpha(s.mag)          // 星等亮度
    const coreR = s.size * tw
    // Glow
    const g = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, s.size * 6)
    g.addColorStop(0, s.color)
    g.addColorStop(0.25, 'rgba(255,255,255,' + (0.32 * bright) + ')')
    g.addColorStop(1, 'rgba(255,255,255,0)')
    ctx.globalAlpha = bright
    ctx.fillStyle = g
    ctx.beginPath(); ctx.arc(s.x, s.y, s.size * 6, 0, Math.PI * 2); ctx.fill()
    ctx.globalAlpha = 1
    // Core
    ctx.fillStyle = s.color
    ctx.beginPath(); ctx.arc(s.x, s.y, coreR, 0, Math.PI * 2); ctx.fill()
    // Cross sparkle（只有亮星明显）
    if (s.mag < 1.6) {
      ctx.strokeStyle = 'rgba(255,255,255,' + (0.5 * tw * bright) + ')'
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(s.x - coreR * 3.5, s.y); ctx.lineTo(s.x + coreR * 3.5, s.y)
      ctx.moveTo(s.x, s.y - coreR * 3.5); ctx.lineTo(s.x, s.y + coreR * 3.5)
      ctx.stroke()
    }
    // Hover ring
    if (hoverFeature && hoverFeature.id === s.id) {
      ctx.strokeStyle = 'rgba(255,255,255,0.7)'
      ctx.lineWidth = 1.5
      ctx.beginPath(); ctx.arc(s.x, s.y, s.size * 6, 0, Math.PI * 2); ctx.stroke()
    }
  })
}

/* ==================== DRAW: SUN / MOON ==================== */
function drawSunMoon(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const isNight = props.period === 'night'

  if (isNight) {
    const mp = moonPos(w, h) ?? { x: w * 0.82, y: h * 0.13 }   // 月亮在地平下时兜底
    const cx = mp.x, cy = mp.y
    // 月晕：小而淡的一圈微光（贴近月面，不再是大光球）
    const glow = ctx.createRadialGradient(cx, cy, 22, cx, cy, 58)
    glow.addColorStop(0, 'rgba(240,240,248,0.4)')
    glow.addColorStop(0.6, 'rgba(225,225,238,0.14)')
    glow.addColorStop(1, 'rgba(210,210,228,0)')
    ctx.fillStyle = glow
    ctx.beginPath(); ctx.arc(cx, cy, 58, 0, Math.PI * 2); ctx.fill()

    // 月面本体
    const moonGrad = ctx.createRadialGradient(cx - 4, cy - 4, 4, cx, cy, 26)
    moonGrad.addColorStop(0, '#f4f4f8')
    moonGrad.addColorStop(1, '#d2d2dc')
    ctx.fillStyle = moonGrad
    ctx.beginPath(); ctx.arc(cx, cy, 26, 0, Math.PI * 2); ctx.fill()

    // 环形山
    ctx.fillStyle = 'rgba(180,180,192,0.7)'
    ctx.beginPath()
    ctx.arc(cx - 8, cy - 6, 5, 0, Math.PI * 2)
    ctx.arc(cx + 9, cy + 4, 3.6, 0, Math.PI * 2)
    ctx.arc(cx + 4, cy - 11, 2.8, 0, Math.PI * 2)
    ctx.fill()
    return
  }

  const sun = sunPos(w, h)
  const cx = sun.x, cy = sun.y
  const intensity = sun.intensity

  const glow = ctx.createRadialGradient(cx, cy, 30, cx, cy, 220)
  glow.addColorStop(0, 'rgba(255, 250, 235, ' + (0.98 * intensity) + ')')
  glow.addColorStop(0.2, 'rgba(255, 230, 140, ' + (0.75 * intensity) + ')')
  glow.addColorStop(0.5, 'rgba(255, 195, 70, ' + (0.35 * intensity) + ')')
  glow.addColorStop(1, 'rgba(255, 160, 30, 0)')
  ctx.fillStyle = glow
  ctx.beginPath(); ctx.arc(cx, cy, 220, 0, Math.PI * 2); ctx.fill()

  const sunGrad = ctx.createRadialGradient(cx - 8, cy - 8, 10, cx, cy, 55)
  sunGrad.addColorStop(0, '#ffeb99')
  sunGrad.addColorStop(0.5, '#ffd54a')
  sunGrad.addColorStop(1, '#ff9800')
  ctx.fillStyle = sunGrad
  ctx.shadowColor = '#ffeb3b'
  ctx.shadowBlur = 60
  ctx.beginPath(); ctx.arc(cx, cy, 55, 0, Math.PI * 2); ctx.fill()
  ctx.shadowBlur = 0

  ctx.strokeStyle = 'rgba(255, 230, 150, ' + (0.35 * intensity) + ')'
  ctx.lineWidth = 4
  ctx.beginPath(); ctx.arc(cx, cy, 78, 0, Math.PI * 2); ctx.stroke()
}

/* ==================== DRAW: CLOUDS (two layers) ==================== */
function drawCloudLayer(ctx: CanvasRenderingContext2D, layer: number, time: number, w: number, h: number) {
  if (props.period === 'night') return
  const sun = sunPos(w, h)
  const isFire = props.period === 'sunrise' || props.period === 'sunset' || props.period === 'evening'

  clouds.filter(c => c.layer === layer).forEach(cloud => {
    cloud.x += cloud.speed * time * 0.016
    if (cloud.x > w + 250) cloud.x = -250

    // Distance to sun determines tint
    const distToSun = Math.abs(cloud.x - sun.x) / w
    const nearSun = Math.max(0, 1 - distToSun * 2.2)
    
    ctx.globalAlpha = cloud.baseOpacity * (0.8 + Math.sin(time * 0.0005 + cloud.x * 0.01) * 0.2)
    cloud.puffs.forEach(p => {
      const px = cloud.x + p.dx, py = cloud.y + p.dy
      const g = ctx.createRadialGradient(px, py, p.r * 0.2, px, py, p.r)

      if (layer === 1 && isFire && nearSun > 0.15) {
        // 火烧云: sun-side orange-pink, edges deeper
        const core = lerpColor('#fff5ee', '#ff7a4a', nearSun)
        const edge = lerpColor('#e8d8e8', '#c04858', nearSun)
        g.addColorStop(0, core)
        g.addColorStop(0.6, lerpColor(core, edge, 0.5))
        g.addColorStop(1, 'rgba(200,80,90,0)')
      } else if (layer === 1 && isFire) {
        g.addColorStop(0, 'rgba(230,200,220,' + p.alpha * 0.8 + ')')
        g.addColorStop(0.7, 'rgba(210,170,200,' + p.alpha * 0.5 + ')')
        g.addColorStop(1, 'rgba(200,160,190,0)')
      } else {
        g.addColorStop(0, 'rgba(255,255,255,' + p.alpha + ')')
        g.addColorStop(0.7, 'rgba(255,255,255,' + (p.alpha * 0.6) + ')')
        g.addColorStop(1, 'rgba(255,255,255,0)')
      }
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(px, py, p.r, 0, Math.PI * 2); ctx.fill()
    })
    ctx.globalAlpha = 1
  })
}

/* ==================== DRAW: MOUNTAINS (atmospheric mix) ==================== */
function generateMountains(w: number, h: number): MountainLayer[] {
  const layers: MountainLayer[] = []
  const rand = seededRandom(props.season === 'spring' ? 111 : props.season === 'summer' ? 222 : props.season === 'autumn' ? 333 : 444)

  // 透视分层：远山更高更淡但轮廓清晰，近山更低更实。
  // opacity 保持较高（形状清晰），靠 haze 把颜色推向天际色来制造远近。
  const configs = [
    { baseY: h * 0.46, amp: h * 0.19, opacity: 0.9, octaves: 2, haze: 0.88 },  // 最远：高、轮廓清、色近天
    { baseY: h * 0.52, amp: h * 0.14, opacity: 0.92, octaves: 3, haze: 0.66 },
    { baseY: h * 0.58, amp: h * 0.10, opacity: 0.94, octaves: 4, haze: 0.42 },
    { baseY: h * 0.64, amp: h * 0.07, opacity: 0.97, octaves: 5, haze: 0.20 },
    { baseY: h * 0.69, amp: h * 0.045, opacity: 1.0, octaves: 5, haze: 0.0 },  // 最近：色最实
  ]

  for (let li = 0; li < configs.length; li++) {
    const cfg = configs[li]
    const noise = createNoise(rand)
    const points: { x: number; y: number }[] = []
    const step = w / 80
    for (let x = 0; x <= w + step; x += step) {
      const n = fbm(noise, x * 0.0012, cfg.octaves)
      points.push({ x, y: cfg.baseY - n * cfg.amp })
    }
    layers.push({ points, opacity: cfg.opacity, haze: cfg.haze, baseY: cfg.baseY })
  }
  return layers
}

function drawMountains(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const palette = skyPalettes[props.season][props.period]
  const horizonColor = palette[palette.length - 1]

  const baseFoliage: Record<Season, string> = {
    spring: '#3a6a48', summer: '#1f4a2e', autumn: '#7a4a20', winter: '#4a5a6a'
  }
  const foliage = adjustColorForPeriod(baseFoliage[props.season], props.period)

  mountains.forEach((layer) => {
    // 大气透视：远山偏蓝灰且对比低，近山饱和且对比高。
    // haze=0 最近（纯 foliage），haze→1 最远（推向带蓝的天际灰）。
    const haze = layer.haze
    // 远处的"空气色"：天际色混入一点蓝，避免发灰发死
    const airColor = lerpColor(horizonColor, '#9ab8d8', props.period === 'night' ? 0.1 : 0.4)
    const color = lerpColor(foliage, airColor, haze)

    ctx.beginPath()
    ctx.moveTo(layer.points[0].x, h)
    layer.points.forEach(p => ctx.lineTo(p.x, p.y))
    ctx.lineTo(w, h)
    ctx.closePath()

    // 垂直明度渐变：远山明暗差小（平），近山明暗差大（立体）。
    const topLight = 0.16 * (1 - haze)
    const botDark = 0.40 * (1 - haze)
    const grad = ctx.createLinearGradient(0, h * 0.35, 0, h * 0.78)
    grad.addColorStop(0, lerpColor(color, '#ffffff', topLight))
    grad.addColorStop(0.5, color)
    grad.addColorStop(1, lerpColor(color, '#0a0f1a', botDark))
    ctx.fillStyle = grad
    ctx.globalAlpha = layer.opacity
    ctx.fill()
    ctx.globalAlpha = 1

    // 山脊轮廓线：近山清晰、远山几乎没有，强化前后分层
    if (haze < 0.5) {
      ctx.beginPath()
      layer.points.forEach((p, pi) => { if (pi === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y) })
      ctx.strokeStyle = lerpColor(color, '#0a0f1a', 0.28) + ''
      ctx.globalAlpha = layer.opacity * (0.5 - haze) * 0.6
      ctx.lineWidth = 1
      ctx.stroke()
      ctx.globalAlpha = 1
    }

    // Snow caps on winter peaks (front 2 layers)
    const i = mountains.indexOf(layer)
    if (props.season === 'winter' && i >= 3) {
      layer.points.forEach((p, pi) => {
        if (pi % 5 === 0 && p.y < h * 0.56) {
          const capH = 16 + h * 0.02
          ctx.beginPath()
          ctx.moveTo(p.x, p.y)
          ctx.lineTo(p.x - 20, p.y + capH)
          ctx.lineTo(p.x + 20, p.y + capH)
          ctx.closePath()
          ctx.fillStyle = 'rgba(255,255,255,0.9)'
          ctx.fill()
        }
      })
    }
  })
}

/* ==================== DRAW: ATMOSPHERIC DEPTH ==================== */
// 大气纵深：在山脚与水面之间铺一道固定的地平霭带（非飘动雾），
// 让远山与前景之间产生清晰的空间分层，增强透视。
function drawMist(ctx: CanvasRenderingContext2D, w: number, h: number, _time: number) {
  const palette = skyPalettes[props.season][props.period]
  const horizonColor = palette[palette.length - 1]
  const hazeColor = lerpColor(horizonColor, '#ffffff', props.period === 'night' ? 0.05 : 0.35)

  // 山脚霭带：覆盖远山底部到水面上沿，越远越浓
  const band = ctx.createLinearGradient(0, h * 0.60, 0, h * 0.80)
  band.addColorStop(0, 'rgba(0,0,0,0)')
  band.addColorStop(0.45, hexToRgba(hazeColor, props.period === 'night' ? 0.10 : 0.22))
  band.addColorStop(1, 'rgba(0,0,0,0)')
  ctx.fillStyle = band
  ctx.fillRect(0, h * 0.60, w, h * 0.20)
}

/* ==================== DRAW: WATER ==================== */
function drawWater(ctx: CanvasRenderingContext2D, w: number, h: number, time: number) {
  // 裁剪式：水面在虚拟坐标系里绘制，与陆地/前景岸线一致，屏幕居中裁剪。
  ctx.save()
  applySceneView(ctx, w, h)
  const vw = VIRTUAL_WIDTH, vh = REF_HEIGHT

  // Water polygon follows shoreline
  ctx.beginPath()
  ctx.moveTo(0, waterEdge(vh, 0))
  for (let x = 0; x <= vw; x += vw / 60) {
    ctx.lineTo(x, waterEdge(vh, x))
  }
  ctx.lineTo(vw, vh)
  ctx.lineTo(0, vh)
  ctx.closePath()

  const grad = ctx.createLinearGradient(0, vh * 0.78, 0, vh)
  const palette = skyPalettes[props.season][props.period]
  const skyHorizon = palette[palette.length - 1]

  if (props.period === 'night') {
    grad.addColorStop(0, lerpColor(skyHorizon, '#0a1a2a', 0.6))
    grad.addColorStop(1, '#040a12')
  } else {
    grad.addColorStop(0, lerpColor(skyHorizon, '#2a5a80', 0.5))
    grad.addColorStop(0.5, lerpColor(skyHorizon, '#1a4060', 0.6))
    grad.addColorStop(1, lerpColor(skyHorizon, '#0c2438', 0.75))
  }
  ctx.fillStyle = grad
  ctx.fill()

  // Sun/Moon reflection column（屏幕坐标 → 虚拟坐标：x 按比例映射进虚拟宽度）
  const sun = sunPos(w, h)
  const sunVX = (sun.x / w) * vw
  if (props.period !== 'night' && sun.intensity > 0) {
    for (let i = 0; i < 14; i++) {
      const ry = vh * 0.78 + i * (vh * 0.22 / 14)
      const spread = 30 + i * 22
      const alpha = (0.22 - i * 0.012) * sun.intensity * (0.7 + Math.sin(time * 0.004 + i) * 0.3)
      if (alpha <= 0) continue
      const color = props.period === 'sunset' || props.period === 'sunrise' ? '255,170,80' : '255,240,200'
      ctx.fillStyle = 'rgba(' + color + ',' + Math.max(0, alpha) + ')'
      ctx.beginPath()
      ctx.ellipse(sunVX + Math.sin(time * 0.003 + i * 0.7) * 12, ry, spread, 4 + i * 0.4, 0, 0, Math.PI * 2)
      ctx.fill()
    }
  } else if (props.period === 'night') {
    // Moon reflection：跟随真实月位
    const mp = moonPos(w, h)
    if (mp) {
      const mpVX = (mp.x / w) * vw
      for (let i = 0; i < 10; i++) {
        const ry = vh * 0.78 + i * (vh * 0.22 / 10)
        const spread = 20 + i * 14
        const alpha = 0.12 - i * 0.01
        ctx.fillStyle = 'rgba(220,230,255,' + Math.max(0, alpha) + ')'
        ctx.beginPath()
        ctx.ellipse(mpVX + Math.sin(time * 0.003 + i * 0.7) * 8, ry, spread, 3 + i * 0.3, 0, 0, Math.PI * 2)
        ctx.fill()
      }
    }
  }

  // Shimmer
  for (let i = 0; i < 14; i++) {
    const rx = (i / 14) * vw + Math.sin(time * 0.0008 + i * 0.9) * 50
    const ry = vh * 0.80 + (i % 4) * 14
    const rw = 80 + Math.sin(time * 0.0015 + i * 0.4) * 40
    const alpha = 0.05 + Math.sin(time * 0.0025 + i * 0.7) * 0.025
    ctx.fillStyle = 'rgba(255,255,255,' + alpha + ')'
    ctx.beginPath()
    ctx.ellipse(rx, ry, rw, rw * 0.1, 0, 0, Math.PI * 2)
    ctx.fill()
  }

  // Summer lotus
  if (props.season === 'summer') {
    const lotus = [[0.15, 0.84], [0.38, 0.82], [0.62, 0.86], [0.82, 0.83], [0.93, 0.85]]
    lotus.forEach(([fx, fy]) => {
      const lx = fx * vw, ly = fy * vh
      const leafGrad = ctx.createRadialGradient(lx, ly, 5, lx, ly, 30)
      leafGrad.addColorStop(0, 'rgba(74, 222, 128, 0.95)')
      leafGrad.addColorStop(0.7, 'rgba(34, 197, 94, 0.85)')
      leafGrad.addColorStop(1, 'rgba(22, 163, 74, 0.7)')
      ctx.fillStyle = leafGrad
      ctx.beginPath(); ctx.ellipse(lx, ly, 30, 9, 0, 0, Math.PI * 2); ctx.fill()
      const petalColors = ['#ec4899', '#f472b6', '#f9a8d4']
      for (let p = 0; p < 3; p++) {
        ctx.fillStyle = petalColors[p]
        ctx.beginPath()
        ctx.ellipse(lx - 4 + p * 4, ly - 18 - p * 3, 6 - p, 11 - p * 2, (p - 1) * 0.3, 0, Math.PI * 2)
        ctx.fill()
      }
    })
  }

  // Autumn floating leaves
  if (props.season === 'autumn') {
    const leaves = [[0.2, 0.82, -0.4], [0.45, 0.84, 0.5], [0.7, 0.83, -0.3], [0.9, 0.85, 0.6]]
    leaves.forEach(([fx, fy, rot]) => {
      const lx = fx * vw, ly = fy * vh
      ctx.save(); ctx.translate(lx, ly); ctx.rotate(rot)
      const lg = ctx.createRadialGradient(0, 0, 2, 0, 0, 10)
      lg.addColorStop(0, 'rgba(234, 88, 12, 0.8)')
      lg.addColorStop(1, 'rgba(180, 83, 9, 0.6)')
      ctx.fillStyle = lg
      ctx.beginPath(); ctx.ellipse(0, 0, 10, 4.5, 0, 0, Math.PI * 2); ctx.fill()
      ctx.restore()
    })
  }

  // 渔火：夜晚水面两点摇曳灯火 + 小舟剪影
  if (props.period === 'night') {
    const boats = [[0.46, 0.86], [0.66, 0.83]]
    boats.forEach(([fx, fy], bi) => {
      const bx = fx * vw, by = fy * vh
      // 舟影
      ctx.fillStyle = 'rgba(8,10,14,0.85)'
      ctx.beginPath()
      ctx.moveTo(bx - 16, by)
      ctx.quadraticCurveTo(bx, by + 5, bx + 16, by)
      ctx.lineTo(bx + 12, by - 3)
      ctx.lineTo(bx - 12, by - 3)
      ctx.closePath()
      ctx.fill()
      // 灯火 + 摇曳 + 倒影
      const flick = 0.7 + Math.sin(time * 0.006 + bi * 2.4) * 0.3
      const lamp = ctx.createRadialGradient(bx, by - 6, 0, bx, by - 6, 10)
      lamp.addColorStop(0, `rgba(255,190,90,${0.95 * flick})`)
      lamp.addColorStop(1, 'rgba(255,170,60,0)')
      ctx.fillStyle = lamp
      ctx.beginPath(); ctx.arc(bx, by - 6, 10, 0, Math.PI * 2); ctx.fill()
      // 灯影
      ctx.fillStyle = `rgba(255,190,100,${0.25 * flick})`
      ctx.beginPath(); ctx.ellipse(bx, by + 8, 3, 8 + Math.sin(time * 0.004 + bi) * 2, 0, 0, Math.PI * 2); ctx.fill()
    })
  }

  ctx.restore()
}

/* ==================== DRAW: FOREGROUND LAND ==================== */
function drawLand(ctx: CanvasRenderingContext2D, w: number, h: number) {
  // 裁剪式：陆地在虚拟坐标系里绘制，与水面/前景元素岸线一致，屏幕居中裁剪。
  ctx.save()
  applySceneView(ctx, w, h)
  const vw = VIRTUAL_WIDTH, vh = REF_HEIGHT

  // Land strip: from shore curve down to bottom (covers ground edge + bottom corners)
  ctx.beginPath()
  ctx.moveTo(0, shoreY(vh, 0))
  for (let x = 0; x <= vw; x += vw / 60) {
    ctx.lineTo(x, shoreY(vh, x))
  }
  ctx.lineTo(vw, vh)
  ctx.lineTo(0, vh)
  ctx.closePath()

  // 地面纵深透视：岸线（远）→ 前景（近），颜色由亮冷渐变到暗暖，
  // 模拟人眼俯视时近景更暗、更饱和的透视感。
  const grad = ctx.createLinearGradient(0, vh * 0.70, 0, vh)
  const seasonTop: Record<Season, string> = { spring: '#8ab058', summer: '#6a9848', autumn: '#9a7842', winter: '#e8f0f6' }
  const seasonBot: Record<Season, string> = { spring: '#2a4a1a', summer: '#1a3410', autumn: '#3a2808', winter: '#8aa8c0' }
  const top = adjustColorForPeriod(seasonTop[props.season], props.period)
  const bot = adjustColorForPeriod(seasonBot[props.season], props.period)
  grad.addColorStop(0, top)
  grad.addColorStop(0.45, lerpColor(top, bot, 0.55))
  grad.addColorStop(1, bot)
  ctx.fillStyle = grad
  ctx.fill()

  // 岸线远近分隔线（岸与水交界的一道暗影，拉开前景与水面的空间）
  ctx.beginPath()
  ctx.moveTo(0, shoreY(vh, 0))
  for (let x = 0; x <= vw; x += vw / 60) ctx.lineTo(x, shoreY(vh, x))
  ctx.strokeStyle = 'rgba(0,0,0,0.18)'
  ctx.lineWidth = 1.5
  ctx.stroke()

  // Beach sand strip right at the waterline
  if (props.season !== 'winter') {
    ctx.beginPath()
    ctx.moveTo(0, shoreY(vh, 0) - 4)
    for (let x = 0; x <= vw; x += vw / 60) {
      ctx.lineTo(x, shoreY(vh, x) - 4)
    }
    for (let x = vw; x >= 0; x -= vw / 60) {
      ctx.lineTo(x, shoreY(vh, x) + 8)
    }
    ctx.closePath()
    const sand = adjustColorForPeriod('#c8b088', props.period)
    ctx.fillStyle = sand
    ctx.globalAlpha = 0.5
    ctx.fill()
    ctx.globalAlpha = 1
  }

  // Season ground details
  if (props.season === 'spring') {
    const flowerColors = ['#ff69b4', '#ffb6c1', '#ffd700', '#ffa07a', '#ff8fa3']
    const rand = seededRandom(321)
    for (let i = 0; i < 22; i++) {
      const fx = rand() * vw
      const fy = shoreY(vh, fx) + 12 + rand() * (vh - shoreY(vh, fx) - 20)
      if (fy > vh - 8) continue
      ctx.fillStyle = flowerColors[i % 5]
      ctx.beginPath(); ctx.arc(fx, fy, 3.2, 0, Math.PI * 2); ctx.fill()
      ctx.fillStyle = '#fff'
      ctx.beginPath(); ctx.arc(fx, fy, 1.4, 0, Math.PI * 2); ctx.fill()
    }
  }
  if (props.season === 'autumn') {
    const leafColors = ['#dc2626', '#ea580c', '#d97706', '#b45309']
    const rand = seededRandom(654)
    for (let i = 0; i < 16; i++) {
      const lx = rand() * vw
      const ly = shoreY(vh, lx) + 14 + rand() * 30
      ctx.fillStyle = leafColors[i % 4]
      ctx.globalAlpha = 0.6
      ctx.beginPath(); ctx.ellipse(lx, ly, 8, 4, rand() * 0.8 - 0.4, 0, Math.PI * 2); ctx.fill()
      ctx.globalAlpha = 1
    }
  }

  ctx.restore()

  // ===== 常驻地面景物：石头、灌木、草叶、水边芦苇、栅栏、石灯（自带裁剪变换）=====
  drawGroundProps(ctx, w, h)
}

// 地面常驻景物
function drawGroundProps(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const rand = seededRandom(5130)
  const p = props.period

  // 裁剪式：固定虚拟宽度布局，屏幕居中显示并裁掉超出部分。
  ctx.save()
  applySceneView(ctx, w, h)
  const vw = VIRTUAL_WIDTH, vh = REF_HEIGHT

  // 草丛（全岸线随机小簇）
  const grassColors: Record<Season, string> = {
    spring: '#6a9a3a', summer: '#3f7a2a', autumn: '#8a7038', winter: '#9ab0b8',
  }
  for (let i = 0; i < 40; i++) {
    const gx = rand() * vw
    const gy = shoreY(vh, gx) + 4 + rand() * 10
    const gs = 4 + rand() * 6
    ctx.strokeStyle = adjustColorForPeriod(grassColors[props.season], p)
    ctx.lineWidth = 1
    for (let b = -1; b <= 1; b++) {
      ctx.beginPath()
      ctx.moveTo(gx, gy)
      ctx.quadraticCurveTo(gx + b * gs * 0.6, gy - gs * 0.7, gx + b * gs * 0.9, gy - gs)
      ctx.stroke()
    }
  }

  // 水边芦苇丛（成簇，中央开阔区两侧）
  const reedSpots = [0.42, 0.46, 0.55, 0.58, 0.36]
  reedSpots.forEach((fx, ci) => {
    const baseX = fx * vw
    const baseY = shoreY(vh, baseX) + 2
    const stalks = 6 + Math.floor(rand() * 5)
    for (let i = 0; i < stalks; i++) {
      const sx = baseX + (rand() - 0.5) * 26
      const sh = 24 + rand() * 26
      const lean = (rand() - 0.5) * 0.3
      ctx.strokeStyle = adjustColorForPeriod(props.season === 'autumn' ? '#a88a48' : '#5a7a3a', p)
      ctx.lineWidth = 1.3
      ctx.beginPath()
      ctx.moveTo(sx, baseY)
      ctx.quadraticCurveTo(sx + lean * sh * 0.5, baseY - sh * 0.6, sx + lean * sh, baseY - sh)
      ctx.stroke()
      // 芦花（秋）
      if (props.season === 'autumn') {
        ctx.fillStyle = adjustColorForPeriod('#e8d8b0', p)
        ctx.beginPath()
        ctx.ellipse(sx + lean * sh, baseY - sh, 2.5, 6, lean, 0, Math.PI * 2)
        ctx.fill()
      }
    }
    // 底部水草
    ctx.fillStyle = adjustColorForPeriod(props.season === 'autumn' ? '#7a6a38' : '#3f6028', p)
    ctx.beginPath(); ctx.ellipse(baseX, baseY + 2, 22, 5, 0, 0, Math.PI * 2); ctx.fill()
    void ci
  })

  // 岸边石头
  for (let i = 0; i < 8; i++) {
    const fx = 0.34 + rand() * 0.3
    const sx = fx * vw
    const sy = shoreY(vh, sx) + 4 + rand() * 4
    const sr = 4 + rand() * 8
    const rockGrad = ctx.createLinearGradient(sx, sy - sr, sx, sy + sr)
    rockGrad.addColorStop(0, adjustColorForPeriod('#8a8a8a', p))
    rockGrad.addColorStop(1, adjustColorForPeriod('#4a4a4a', p))
    ctx.fillStyle = rockGrad
    ctx.beginPath()
    ctx.moveTo(sx - sr, sy)
    ctx.quadraticCurveTo(sx - sr * 0.7, sy - sr * 1.1, sx, sy - sr)
    ctx.quadraticCurveTo(sx + sr * 0.8, sy - sr * 0.9, sx + sr, sy)
    ctx.closePath()
    ctx.fill()
  }

  // 灌木丛（树区与村落之间点缀）
  for (let i = 0; i < 10; i++) {
    const fx = 0.36 + rand() * 0.62
    const bx = fx * vw
    const by = shoreY(vh, bx) + 8 + rand() * 12
    const br = 8 + rand() * 12
    const bushColors: Record<Season, string> = {
      spring: '#5a8a3a', summer: '#2f6020', autumn: '#9a5a28', winter: '#5a6a6a',
    }
    const bg2 = ctx.createRadialGradient(bx - br * 0.3, by - br * 0.4, 1, bx, by - br * 0.3, br)
    bg2.addColorStop(0, adjustColorForPeriod(bushColors[props.season], p))
    bg2.addColorStop(1, adjustColorForPeriod('#1a2a12', p))
    ctx.fillStyle = bg2
    for (let k = 0; k < 3; k++) {
      ctx.beginPath()
      ctx.arc(bx + (k - 1) * br * 0.5, by - br * 0.3 - Math.abs(k - 1) * br * 0.15, br * (0.7 - Math.abs(k - 1) * 0.15), 0, Math.PI * 2)
      ctx.fill()
    }
    // 春季灌木开花
    if (props.season === 'spring') {
      ctx.fillStyle = 'rgba(255,180,200,0.85)'
      for (let f = 0; f < 6; f++) {
        ctx.beginPath()
        ctx.arc(bx + (rand() - 0.5) * br * 1.4, by - br * 0.4 + (rand() - 0.5) * br, 1.6, 0, Math.PI * 2)
        ctx.fill()
      }
    }
  }

  // 村边竹篱笆
  const fenceX0 = VILLAGE_ZONE[1] * vw - 10
  const fenceX1 = fenceX0 + vw * 0.06
  const fenceY = shoreY(vh, fenceX0) + 8
  ctx.strokeStyle = adjustColorForPeriod('#7a5a34', p)
  ctx.lineWidth = 1.5
  for (let fx = fenceX0; fx <= fenceX1; fx += 6) {
    const fy = shoreY(vh, fx) + 8
    ctx.beginPath(); ctx.moveTo(fx, fy); ctx.lineTo(fx, fy - 14); ctx.stroke()
  }
  ctx.beginPath(); ctx.moveTo(fenceX0, fenceY - 9); ctx.lineTo(fenceX1, shoreY(vh, fenceX1) + 8 - 9); ctx.stroke()
  ctx.beginPath(); ctx.moveTo(fenceX0, fenceY - 4); ctx.lineTo(fenceX1, shoreY(vh, fenceX1) + 8 - 4); ctx.stroke()

  // 石灯笼（村口，夜晚发光）
  const lx = VILLAGE_ZONE[1] * vw + 18
  const ly = shoreY(vh, lx) + 6
  ctx.fillStyle = adjustColorForPeriod('#7a7a72', p)
  ctx.fillRect(lx - 2, ly - 12, 4, 12)                       // 柱
  ctx.beginPath(); ctx.moveTo(lx - 5, ly - 12); ctx.lineTo(lx + 5, ly - 12); ctx.lineTo(lx, ly - 16); ctx.closePath(); ctx.fill() // 顶
  ctx.fillRect(lx - 4, ly - 12, 8, 5)                         // 灯室
  if (props.period === 'night') {
    const lampGlow = ctx.createRadialGradient(lx, ly - 9.5, 0, lx, ly - 9.5, 12)
    lampGlow.addColorStop(0, 'rgba(255,200,110,0.95)')
    lampGlow.addColorStop(1, 'rgba(255,180,80,0)')
    ctx.fillStyle = lampGlow
    ctx.beginPath(); ctx.arc(lx, ly - 9.5, 12, 0, Math.PI * 2); ctx.fill()
  }

  ctx.restore()
}

/* ==================== DRAW: TREES & VILLAGE (zoned layout) ==================== */
// 布局分区（沿虚拟宽度比例）：村落在左，树群在右，中央开阔看水面/倒影。
// 村落下限 0.16：保证窄屏（只显示虚拟宽度中段）也能看到主屋。
const VILLAGE_ZONE: [number, number] = [0.16, 0.40]
const TREES_ZONE: [number, number] = [0.60, 0.97]

// 中式瓦房：硬山顶 + 上翘屋檐 + 木构门窗
function drawHouse(ctx: CanvasRenderingContext2D, hx: number, hy: number, hw: number, hh: number,
  opts: { period: Period; winter: boolean; scale: number }) {
  const { period, winter, scale } = opts
  const isNight = period === 'night'
  const wallTop = hy - hh
  const ridgeY = wallTop - hh * 0.42          // 屋脊高度
  const eaveY = wallTop                        // 檐口
  const eaveOver = hw * 0.16                   // 屋檐挑出

  // Ground shadow
  ctx.fillStyle = 'rgba(0,0,0,0.16)'
  ctx.beginPath(); ctx.ellipse(hx, hy + 2, hw * 0.62, 4 * scale, 0, 0, Math.PI * 2); ctx.fill()

  // 台基
  ctx.fillStyle = adjustColorForPeriod('#6a6258', period)
  ctx.fillRect(hx - hw / 2 - 3 * scale, hy - 4 * scale, hw + 6 * scale, 4 * scale)

  // 墙体（木色，两端有暗柱）
  const wallGrad = ctx.createLinearGradient(hx - hw / 2, wallTop, hx + hw / 2, hy)
  wallGrad.addColorStop(0, adjustColorForPeriod(winter ? '#7a6a52' : '#8f7557', period))
  wallGrad.addColorStop(1, adjustColorForPeriod(winter ? '#5c4c38' : '#6f563c', period))
  ctx.fillStyle = wallGrad
  ctx.fillRect(hx - hw / 2, wallTop, hw, hh)
  // 立柱
  ctx.fillStyle = adjustColorForPeriod('#3a2a1a', period)
  const colW = Math.max(1.5, 3 * scale)
  ctx.fillRect(hx - hw / 2, wallTop, colW, hh)
  ctx.fillRect(hx + hw / 2 - colW, wallTop, colW, hh)
  ctx.fillRect(hx - colW / 2, wallTop, colW, hh)

  // 双坡瓦屋顶（硬山顶，两端檐角上翘）
  const roofColor = adjustColorForPeriod(winter ? '#3a3f4a' : '#33383f', period)
  const roofLight = adjustColorForPeriod(winter ? '#565d68' : '#4a505a', period)
  ctx.fillStyle = roofColor
  ctx.beginPath()
  ctx.moveTo(hx - hw / 2 - eaveOver, eaveY)
  ctx.quadraticCurveTo(hx - hw / 2 - eaveOver * 0.3, eaveY - 3 * scale, hx, ridgeY)   // 左坡
  ctx.quadraticCurveTo(hx + hw / 2 + eaveOver * 0.3, eaveY - 3 * scale, hx + hw / 2 + eaveOver, eaveY) // 右坡
  ctx.lineTo(hx + hw / 2 + eaveOver + 4 * scale, eaveY - 6 * scale)  // 右檐角上翘
  ctx.lineTo(hx, ridgeY - 2 * scale)
  ctx.lineTo(hx - hw / 2 - eaveOver - 4 * scale, eaveY - 6 * scale)  // 左檐角上翘
  ctx.closePath()
  ctx.fill()
  // 屋脊
  ctx.fillStyle = roofLight
  ctx.fillRect(hx - hw * 0.1, ridgeY - 2.5 * scale, hw * 0.2, 3 * scale)
  // 瓦垄线
  ctx.strokeStyle = 'rgba(255,255,255,' + (isNight ? 0.05 : 0.1) + ')'
  ctx.lineWidth = 0.8
  for (let i = 1; i <= 4; i++) {
    const t = i / 5
    const lx = hx - hw / 2 - eaveOver + (hw + eaveOver * 2) * t
    ctx.beginPath()
    ctx.moveTo(lx, eaveY - 1)
    ctx.quadraticCurveTo(hx + (lx - hx) * 0.4, (eaveY + ridgeY) / 2, hx + (lx - hx) * 0.12, ridgeY)
    ctx.stroke()
  }
  // 屋顶积雪
  if (winter) {
    ctx.fillStyle = 'rgba(245,250,255,0.95)'
    ctx.beginPath()
    ctx.moveTo(hx - hw / 2 - eaveOver, eaveY)
    ctx.quadraticCurveTo(hx - hw / 2 - eaveOver * 0.3, eaveY - 3 * scale, hx, ridgeY)
    ctx.quadraticCurveTo(hx + hw / 2 + eaveOver * 0.3, eaveY - 3 * scale, hx + hw / 2 + eaveOver, eaveY)
    ctx.lineTo(hx + hw / 2 + eaveOver + 3 * scale, eaveY - 5 * scale)
    ctx.lineTo(hx, ridgeY - 1.5 * scale)
    ctx.lineTo(hx - hw / 2 - eaveOver - 3 * scale, eaveY - 5 * scale)
    ctx.closePath()
    ctx.fill()
  }

  // 窗（夜晚亮灯，暖黄带光晕）
  const winW = 9 * scale, winH = 11 * scale
  const winX = hx + hw * 0.16, winY = hy - hh * 0.62
  if (isNight) {
    const glow = ctx.createRadialGradient(winX + winW / 2, winY + winH / 2, 1, winX + winW / 2, winY + winH / 2, winW * 1.8)
    glow.addColorStop(0, 'rgba(255,200,90,0.9)')
    glow.addColorStop(1, 'rgba(255,180,60,0)')
    ctx.fillStyle = glow
    ctx.fillRect(winX - winW, winY - winH, winW * 3, winH * 3)
    ctx.fillStyle = '#ffd98a'
  } else {
    ctx.fillStyle = 'rgba(30,22,14,0.9)'
  }
  ctx.fillRect(winX, winY, winW, winH)
  // 窗棂
  ctx.strokeStyle = isNight ? '#8a5a20' : 'rgba(60,45,30,0.9)'
  ctx.lineWidth = 1
  ctx.strokeRect(winX, winY, winW, winH)
  ctx.beginPath()
  ctx.moveTo(winX + winW / 2, winY); ctx.lineTo(winX + winW / 2, winY + winH)
  ctx.moveTo(winX, winY + winH / 2); ctx.lineTo(winX + winW, winY + winH / 2)
  ctx.stroke()

  // 门
  ctx.fillStyle = adjustColorForPeriod('#3e2723', period)
  const doorW = 10 * scale, doorH = hh * 0.58
  ctx.fillRect(hx - hw * 0.32, hy - doorH, doorW, doorH)
  ctx.strokeStyle = 'rgba(0,0,0,0.3)'
  ctx.strokeRect(hx - hw * 0.32, hy - doorH, doorW, doorH)

  // 烟囱 + 炊烟（冬或夜）
  const chX = hx + hw * 0.3
  ctx.fillStyle = adjustColorForPeriod('#5a4a38', period)
  ctx.fillRect(chX, ridgeY - 4 * scale, 4 * scale, 6 * scale)
  if (winter || isNight) {
    for (let i = 0; i < 3; i++) {
      const sy = ridgeY - 10 * scale - i * 9 * scale
      const sr = (3 + i * 3) * scale
      const g = ctx.createRadialGradient(chX + 2, sy, 0, chX + 2, sy, sr)
      g.addColorStop(0, 'rgba(220,220,225,' + (0.3 - i * 0.08) + ')')
      g.addColorStop(1, 'rgba(220,220,225,0)')
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(chX + 2 + i * 3, sy, sr, 0, Math.PI * 2); ctx.fill()
    }
  }
}

// 噪声驱动的树分布：成簇（团块）+ 大小不一 + 避开村落与中央开阔水面
function treeLayout(w: number, h: number): Array<{ tx: number; ty: number; size: number }> {
  const rand = seededRandom(9182)
  const noise = createNoise(seededRandom(31415), 512)
  const out: Array<{ tx: number; ty: number; size: number }> = []
  const step = w / 48
  for (let gx = TREES_ZONE[0] * w; gx <= TREES_ZONE[1] * w; gx += step) {
    // 团块噪声：低频决定"这里长不长树"，值高成簇、值低留白
    const density = fbm(noise, gx * 0.0016, 3)
    if (density < 0.42) continue                      // 留空地
    // 该列树的数量随密度增加
    const count = 1 + Math.floor((density - 0.42) * 6)
    for (let k = 0; k < count; k++) {
      const tx = gx + (rand() - 0.5) * step * 1.6
      const shore = shoreY(h, tx)
      const ty = shore + 6 + rand() * Math.min(34, h - shore - 18)
      // 大小随密度与随机：簇心大树，边缘小树（整体放大，配合裁剪式缩放）
      const size = 22 + (density - 0.4) * 60 + rand() * 20
      out.push({ tx, ty, size })
    }
  }
  // 由远及近（小的/高的先画），近处大树立体压盖
  out.sort((a, b) => a.size - b.size)
  return out
}

// 单棵树：按季节绘制。春季混桃花树与垂柳。
function drawTree(ctx: CanvasRenderingContext2D, tx: number, ty: number, size: number,
  rand: () => number, season: Season, period: Period, treeType: 'peach' | 'willow' | 'generic') {
  // Trunk
  const trunkGrad = ctx.createLinearGradient(tx - 3, ty, tx + 3, ty)
  trunkGrad.addColorStop(0, '#2a1a0a')
  trunkGrad.addColorStop(0.5, '#4a3520')
  trunkGrad.addColorStop(1, '#2a1a0a')
  ctx.fillStyle = trunkGrad

  if (treeType === 'willow') {
    // 垂柳：斜干 + 下垂枝条
    ctx.save()
    ctx.strokeStyle = adjustColorForPeriod('#3a2a18', period)
    ctx.lineWidth = Math.max(1.5, size * 0.09)
    ctx.beginPath()
    ctx.moveTo(tx, ty)
    ctx.quadraticCurveTo(tx - size * 0.3, ty - size * 0.8, tx + size * 0.1, ty - size * 1.5)
    ctx.stroke()
    // 垂下的柳条
    const branches = 9
    for (let i = 0; i < branches; i++) {
      const bx = tx + size * 0.1 + (i - branches / 2) * size * 0.16
      const topY = ty - size * 1.5 + Math.abs(i - branches / 2) * size * 0.06
      const len = size * (1.1 + rand() * 0.5)
      ctx.strokeStyle = adjustColorForPeriod(i % 2 ? '#5a8a3a' : '#4a7a30', period)
      ctx.lineWidth = Math.max(0.8, size * 0.02)
      ctx.beginPath()
      ctx.moveTo(bx, topY)
      ctx.quadraticCurveTo(bx + (rand() - 0.5) * size * 0.2, topY + len * 0.6, bx + (rand() - 0.5) * size * 0.15, topY + len)
      ctx.stroke()
      // 柳叶点
      for (let d = 0; d < 5; d++) {
        const t = d / 5
        const lx = bx + (rand() - 0.5) * size * 0.1 * (1 + t)
        const ly = topY + len * t
        ctx.fillStyle = adjustColorForPeriod('#6a9a44', period)
        ctx.beginPath(); ctx.ellipse(lx, ly, size * 0.03, size * 0.06, 0.3, 0, Math.PI * 2); ctx.fill()
      }
    }
    ctx.restore()
    return
  }

  // 普通树干
  ctx.fillRect(tx - 3, ty - size * 1.3, 6, size * 1.3)

  if (treeType === 'peach' || (season === 'spring' && treeType === 'generic')) {
    // 桃花：多团粉色花簇，先于叶
    const clusters = 5
    for (let c = 0; c < clusters; c++) {
      const a = (c / clusters) * Math.PI * 2
      const cx = tx + Math.cos(a) * size * 0.5
      const cy = ty - size * 1.55 + Math.sin(a) * size * 0.42
      const r = size * (0.34 + rand() * 0.18)
      const g = ctx.createRadialGradient(cx - r * 0.3, cy - r * 0.3, 1, cx, cy, r)
      g.addColorStop(0, adjustColorForPeriod('#ffd0dd', period))
      g.addColorStop(0.6, adjustColorForPeriod('#ff9eb8', period))
      g.addColorStop(1, adjustColorForPeriod('#f06a92', period))
      ctx.globalAlpha = 0.92
      ctx.fillStyle = g
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill()
    }
    ctx.globalAlpha = 1
    // 顶冠大花团
    const tg = ctx.createRadialGradient(tx - size * 0.2, ty - size * 1.9, 1, tx, ty - size * 1.7, size * 0.8)
    tg.addColorStop(0, adjustColorForPeriod('#ffe0e8', period))
    tg.addColorStop(1, adjustColorForPeriod('#ff87ab', period))
    ctx.fillStyle = tg
    ctx.beginPath(); ctx.arc(tx, ty - size * 1.7, size * 0.8, 0, Math.PI * 2); ctx.fill()
    return
  }

  if (season === 'summer') {
    ctx.globalAlpha = 0.92
    const tg = ctx.createRadialGradient(tx - size * 0.2, ty - size * 1.5, size * 0.2, tx, ty - size * 1.5, size)
    tg.addColorStop(0, '#3a7a20')
    tg.addColorStop(0.6, '#2d5016')
    tg.addColorStop(1, '#1a3a0a')
    ctx.fillStyle = tg
    ctx.beginPath(); ctx.ellipse(tx, ty - size * 1.5, size * 0.95, size * 1.15, 0, 0, Math.PI * 2); ctx.fill()
    ctx.globalAlpha = 0.4
    ctx.fillStyle = '#4a9a30'
    ctx.beginPath(); ctx.ellipse(tx - size * 0.25, ty - size * 1.4, size * 0.5, size * 0.65, 0, 0, Math.PI * 2); ctx.fill()
    ctx.globalAlpha = 1
  } else if (season === 'autumn') {
    const colors = ['#dc2626', '#ea580c', '#d97706', '#b45309', '#f97316', '#c2410c']
    for (let c = 0; c < 7; c++) {
      const angle = (c / 7) * Math.PI * 2
      ctx.globalAlpha = 0.88
      ctx.fillStyle = colors[c % colors.length]
      ctx.beginPath()
      ctx.arc(tx + Math.cos(angle) * size * 0.28, ty - size * 1.5 + Math.sin(angle) * size * 0.24, size * 0.4, 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.globalAlpha = 0.5
    ctx.fillStyle = '#fbbf24'
    ctx.beginPath(); ctx.arc(tx - size * 0.15, ty - size * 1.65, size * 0.28, 0, Math.PI * 2); ctx.fill()
    ctx.globalAlpha = 1
  } else {
    // Pine
    ctx.globalAlpha = 0.92
    ctx.fillStyle = '#1b4332'
    for (let t = 0; t < 4; t++) {
      const tw2 = size * (1 - t * 0.2)
      const th = size * 0.7
      const ty2 = ty - size * 0.4 - t * size * 0.42
      ctx.beginPath()
      ctx.moveTo(tx, ty2 - th)
      ctx.lineTo(tx - tw2 / 2, ty2)
      ctx.lineTo(tx + tw2 / 2, ty2)
      ctx.closePath()
      ctx.fill()
    }
    ctx.fillStyle = 'rgba(255,255,255,0.94)'
    ctx.beginPath(); ctx.ellipse(tx, ty - size * 2.05, size * 0.38, 4.5, 0, 0, Math.PI * 2); ctx.fill()
    ctx.globalAlpha = 1
  }
}

function drawTreesAndVillage(ctx: CanvasRenderingContext2D, w: number, h: number) {
  const rand = seededRandom(props.season === 'spring' ? 777 : props.season === 'summer' ? 888 : props.season === 'autumn' ? 999 : 111)

  // 裁剪式：在固定虚拟宽度（VIRTUAL_WIDTH × REF_HEIGHT）里布局，屏幕居中显示并裁掉超出的两侧。
  ctx.save()
  applySceneView(ctx, w, h)
  const vw = VIRTUAL_WIDTH, vh = REF_HEIGHT

  // 噪声成簇树分布
  const trees = treeLayout(vw, vh)
  trees.forEach(t => {
    // 春季：约一半桃树、少量水边垂柳；其他季 generic
    let type: 'peach' | 'willow' | 'generic' = 'generic'
    if (props.season === 'spring') {
      const r = rand()
      type = r < 0.45 ? 'peach' : r < 0.6 ? 'willow' : 'generic'
    }
    drawTree(ctx, t.tx, t.ty, t.size, rand, props.season, props.period, type)
  })

  // 村落：只在左侧 VILLAGE_ZONE，一大两小、前后错落的中式瓦房
  const isWinter = props.season === 'winter'
  const houses: Array<{ fx: number; scale: number; depth: number }> = [
    { fx: 0.20, scale: 1.6, depth: 0 },   // 主屋（最前、最大，靠虚拟宽度中左，窄屏可见）
    { fx: 0.29, scale: 1.25, depth: 1 },  // 次屋
    { fx: 0.37, scale: 0.95, depth: 2 },  // 远处小屋
  ]
  // 先画远的（depth 大），后画近的
  houses.sort((a, b) => b.depth - a.depth).forEach(ho => {
    const hx = vw * ho.fx
    const shore = shoreY(vh, hx)
    const hy = shore + 12 + ho.depth * 6
    const hw = 52 * ho.scale
    const hh = 34 * ho.scale
    drawHouse(ctx, hx, hy, hw, hh, { period: props.period, winter: isWinter, scale: ho.scale })
  })

  ctx.restore()
}

/* ==================== DRAW: BIRDS ==================== */
function drawBirds(ctx: CanvasRenderingContext2D, w: number, time: number) {
  if (props.period === 'night') return
  ctx.strokeStyle = 'rgba(0,0,0,0.28)'
  ctx.lineWidth = 2.5
  ctx.lineCap = 'round'
  birds.forEach(bird => {
    bird.x += bird.speed * time * 0.016
    if (bird.x > w + 60) bird.x = -60
    const by = bird.y + Math.sin(time * 0.0035 + bird.phase) * 30
    const wing = bird.size + Math.sin(time * 0.011 + bird.phase) * 5
    ctx.beginPath()
    ctx.moveTo(bird.x - wing, by)
    ctx.quadraticCurveTo(bird.x - wing / 2, by - wing * 1.0, bird.x, by)
    ctx.quadraticCurveTo(bird.x + wing / 2, by - wing * 1.0, bird.x + wing, by)
    ctx.stroke()
  })
}

/* ==================== DRAW: PARTICLES ==================== */
function drawParticles(ctx: CanvasRenderingContext2D, dt: number, time: number) {
  const w = width.value, h = height.value
  particles.forEach(p => {
    p.y += p.vy * dt * 0.055
    p.x += p.vx * dt * 0.055 + Math.sin(time * 0.0012 * p.wobbleSpeed + p.phase) * 0.5
    p.rotation += p.rotationSpeed * dt * 0.055

    if (p.y > h + 40) { p.y = -40; p.x = Math.random() * w }
    if (p.x > w + 40) p.x = -40
    if (p.x < -40) p.x = w + 40

    ctx.save()
    ctx.translate(p.x, p.y)
    ctx.rotate(p.rotation)

    if (p.type === 'firefly') {
      // Pulsing glow, constrained above water
      const pulse = 0.4 + (Math.sin(time * 0.004 + p.phase) * 0.5 + 0.5) * 0.6
      ctx.globalAlpha = p.opacity * pulse
      const glow = ctx.createRadialGradient(0, 0, 0, 0, 0, p.size * 6)
      glow.addColorStop(0, 'rgba(255, 255, 140, 0.95)')
      glow.addColorStop(0.3, 'rgba(255, 230, 80, 0.5)')
      glow.addColorStop(1, 'rgba(255, 220, 0, 0)')
      ctx.fillStyle = glow
      ctx.beginPath(); ctx.arc(0, 0, p.size * 6, 0, Math.PI * 2); ctx.fill()
      ctx.fillStyle = '#ffffaa'
      ctx.beginPath(); ctx.arc(0, 0, p.size, 0, Math.PI * 2); ctx.fill()
    } else {
      ctx.globalAlpha = p.opacity * (0.65 + Math.sin(time * 0.0022 + p.phase) * 0.35)

      if (p.type === 'petal') {
        const pg = ctx.createRadialGradient(-p.size * 0.3, -p.size * 0.2, 1, 0, 0, p.size)
        pg.addColorStop(0, '#ffd1dc')
        pg.addColorStop(0.5, '#ffb6c1')
        pg.addColorStop(1, '#ff8fa3')
        ctx.fillStyle = pg
        ctx.beginPath(); ctx.ellipse(0, 0, p.size, p.size * 0.65, 0, 0, Math.PI * 2); ctx.fill()
        ctx.strokeStyle = 'rgba(255,255,255,0.3)'
        ctx.lineWidth = 0.5
        ctx.beginPath(); ctx.moveTo(-p.size * 0.6, 0); ctx.quadraticCurveTo(0, -p.size * 0.3, p.size * 0.6, 0); ctx.stroke()
      } else if (p.type === 'leaf') {
        const lg = ctx.createLinearGradient(-p.size, 0, p.size, 0)
        lg.addColorStop(0, '#d2691e')
        lg.addColorStop(0.5, '#b8860b')
        lg.addColorStop(1, '#8b4513')
        ctx.fillStyle = lg
        ctx.beginPath()
        ctx.moveTo(0, -p.size)
        ctx.quadraticCurveTo(p.size * 0.8, -p.size * 0.3, p.size * 0.6, p.size * 0.5)
        ctx.quadraticCurveTo(0, p.size * 0.8, -p.size * 0.6, p.size * 0.5)
        ctx.quadraticCurveTo(-p.size * 0.8, -p.size * 0.3, 0, -p.size)
        ctx.fill()
        ctx.strokeStyle = 'rgba(139, 69, 19, 0.4)'
        ctx.lineWidth = 0.5
        ctx.beginPath(); ctx.moveTo(0, -p.size * 0.8); ctx.lineTo(0, p.size * 0.6); ctx.stroke()
      } else {
        ctx.fillStyle = '#fff'
        ctx.shadowColor = '#fff'
        ctx.shadowBlur = 6
        ctx.beginPath(); ctx.arc(0, 0, p.size, 0, Math.PI * 2); ctx.fill()
        ctx.shadowBlur = 0
      }
    }
    ctx.restore()
  })
}

/* ==================== MAIN RENDER ==================== */
// 把整幅场景画到指定 2D 上下文（用于交叉淡化的离屏缓冲）
function drawScene(ctx: CanvasRenderingContext2D, w: number, h: number, time: number, dt: number) {
  drawSky(ctx, w, h)
  drawStars(ctx, w, h, time)
  drawCloudLayer(ctx, 0, time, w, h)   // sun-behind layer
  drawSunMoon(ctx, w, h)
  drawCloudLayer(ctx, 1, time, w, h)   // sun-front layer (fire clouds)
  drawMountains(ctx, w, h)
  drawMist(ctx, w, h, time)
  drawWater(ctx, w, h, time)
  drawLand(ctx, w, h)
  drawTreesAndVillage(ctx, w, h)
  drawBirds(ctx, w, time)
  drawParticles(ctx, dt, time)
}

function render(time: number) {
  const ctx = ctxRef.value
  if (!ctx) { rafId = requestAnimationFrame(render); return }
  if ((!onScreen || document.hidden) && !transitioning) {
    lastTime = time
    rafId = requestAnimationFrame(render)
    return
  }
  // 移动端：滚动瞬间暂停重绘（滚动的是已缓存的位图，绝对跟手），
  // 滚动停止 160ms 后恢复；常态限到 30fps，明显降低发热与掉帧。
  if (window.innerWidth < 768) {
    if (time - lastScrollAt < 160) {
      lastTime = time
      rafId = requestAnimationFrame(render)
      return
    }
    if (time - lastPaintAt < 32) {
      rafId = requestAnimationFrame(render)
      return
    }
  }
  lastPaintAt = time
  const dt = Math.min(time - lastTime, 50)
  lastTime = time

  const w = width.value
  const h = height.value
  if (w <= 0 || h <= 0) { rafId = requestAnimationFrame(render); return }

  // 推进交叉淡化进度
  if (transitioning) {
    transitionT = easeInOut(Math.min(1, (time - transitionStart) / TRANSITION_MS))
    if (transitionT >= 1) transitioning = false
  }
  // 推进星位插值进度
  if (starPosBlend < 1) {
    starPosBlend = easeInOut(Math.min(1, (time - starBlendStart) / STAR_BLEND_MS))
  }

  ensureBuffers(w, h)
  if (!frontCtx || !backCtx) { rafId = requestAnimationFrame(render); return }

  // 新场景画到 front 缓冲
  frontCtx.save()
  frontCtx.setTransform(dprCap(), 0, 0, dprCap(), 0, 0)
  frontCtx.clearRect(0, 0, w, h)
  drawScene(frontCtx, w, h, time, dt)
  frontCtx.restore()

  // 输出：先画 back（旧帧），再以 transitionT 透明度叠加 front（新帧）
  ctx.clearRect(0, 0, w, h)
  if (transitionT < 1 && backBuf) {
    ctx.drawImage(backBuf, 0, 0, w, h)
  }
  ctx.globalAlpha = transitionT
  if (frontBuf) ctx.drawImage(frontBuf, 0, 0, w, h)
  ctx.globalAlpha = 1

  rafId = requestAnimationFrame(render)
}

// 场景切换入口：快照当前 front → back，启动交叉淡化 + 星位插值
function beginSceneTransition() {
  const w = width.value, h = height.value
  ensureBuffers(w, h)
  snapshotStarPositions()
  if (frontBuf && backCtx) {
    backCtx.save()
    backCtx.setTransform(1, 0, 0, 1, 0, 0)
    backCtx.clearRect(0, 0, backBuf!.width, backBuf!.height)
    backCtx.drawImage(frontBuf, 0, 0)
    backCtx.restore()
  }
  transitioning = true
  transitionStart = performance.now()
  transitionT = 0
  starPosBlend = 0
  starBlendStart = performance.now()
}

/* ==================== INTERACTION ==================== */
function canvasPoint(e: MouseEvent): { x: number; y: number } {
  const rect = canvasRef.value!.getBoundingClientRect()
  return { x: e.clientX - rect.left, y: e.clientY - rect.top }
}

function hitStar(x: number, y: number): FeatureStar | null {
  if (props.period !== 'night') return null
  for (const s of featureStars) {
    if (!s.visible) continue
    const dx = x - s.x, dy = y - s.y
    if (Math.sqrt(dx * dx + dy * dy) < 18) return s
  }
  return null
}

function onMouseMove(e: MouseEvent) {
  if (props.period !== 'night') { hoverFeature = null; return }
  const { x, y } = canvasPoint(e)
  hoverFeature = hitStar(x, y)
  if (canvasRef.value) canvasRef.value.style.cursor = hoverFeature ? 'pointer' : 'default'
}

function onClick(e: MouseEvent) {
  if (props.period !== 'night') return
  const { x, y } = canvasPoint(e)
  const s = hitStar(x, y)
  const canvas = canvasRef.value
  if (s && canvas) {
    const rect = canvas.getBoundingClientRect()
    emit('star-click', { name: s.name, desc: s.desc, x: s.x / rect.width, y: s.y / rect.height })
  }
}

/* ==================== LIFECYCLE ==================== */
function resize() {
  const canvas = canvasRef.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const dpr = dprCap()
  width.value = rect.width
  height.value = rect.height
  canvas.width = rect.width * dpr
  canvas.height = rect.height * dpr
  ctxRef.value?.setTransform(dpr, 0, 0, dpr, 0, 0)
  mountains = generateMountains(width.value, height.value)
  initParticles()
  initClouds()
  initBirds()
  initMist()
  computeStarPositions(width.value, height.value)
}

// 季节/时段变化 → 触发交叉淡化过渡（山体/粒子在新场景内重建，星空位置插值移动）
watch(() => [props.season, props.period], () => {
  beginSceneTransition()
  mountains = generateMountains(width.value, height.value)
  initParticles()
  initMist()
  computeStarPositions(width.value, height.value)
})

// DEV 季节/时段覆盖变化 → 同样过渡 + 天区重算（公转季节 + 自转时刻）
watch(() => [props.forcedSeason, props.forcedPeriod], () => {
  beginSceneTransition()
  computeStarPositions(width.value, height.value)
})

onMounted(() => {
  const canvas = canvasRef.value
  if (!canvas) return
  ctxRef.value = canvas.getContext('2d')
  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas)
  io = new IntersectionObserver(entries => { onScreen = entries[0]?.isIntersecting ?? true }, { threshold: 0 })
  io.observe(canvas)
  initStars()
  resize()
  canvas.addEventListener('mousemove', onMouseMove)
  canvas.addEventListener('click', onClick)
  window.addEventListener('scroll', markScroll, { passive: true })
  // 每分钟按真实时钟重算一次（星星随时间东升西落）
  skyClock = window.setInterval(() => computeStarPositions(width.value, height.value), 60_000)
  rafId = requestAnimationFrame(render)
})

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId)
  window.clearInterval(skyClock)
  resizeObserver?.disconnect()
  io?.disconnect()
  if (canvasRef.value) {
    canvasRef.value.removeEventListener('mousemove', onMouseMove)
    canvasRef.value.removeEventListener('click', onClick)
  }
  window.removeEventListener('scroll', markScroll)
  if (scrollTick) cancelAnimationFrame(scrollTick)
})
</script>

<template>
  <canvas ref="canvasRef" class="banner-canvas absolute inset-0 h-full w-full"></canvas>
</template>

<style scoped>
.banner-canvas {
  display: block;
}
</style>