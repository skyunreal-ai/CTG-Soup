<script setup lang="ts">
import { computed } from 'vue'

type Season = 'spring' | 'summer' | 'autumn' | 'winter'
type Period = 'sunrise' | 'morning' | 'noon' | 'evening' | 'sunset' | 'night'

const props = defineProps<{ season: Season; period: Period }>()

const IMAGES: Record<Season, string> = {
  spring: '/seasons/spring.webp',
  summer: '/seasons/summer.webp',
  autumn: '/seasons/autumn.webp',
  winter: '/seasons/winter.webp',
}

const MOBILE_IMAGES: Record<Season, string> = {
  spring: '/seasons/m-spring.webp',
  summer: '/seasons/m-summer.webp',
  autumn: '/seasons/m-autumn.webp',
  winter: '/seasons/m-winter.webp',
}

const ALT: Record<Season, string> = {
  spring: '春·垂柳与杨花',
  summer: '夏·荷塘',
  autumn: '秋·枫林',
  winter: '冬·雪原',
}

const isNight = computed(() => props.period === 'night')
const isSunset = computed(() => props.period === 'sunset' || props.period === 'sunrise')
const particleCount = 16
</script>

<template>
  <div class="season-scene" :class="[`season-${season}`, `period-${period}`]">
    <picture>
      <source media="(max-width: 640px)" :srcset="MOBILE_IMAGES[season]">
      <img class="season-image" :src="IMAGES[season]" :alt="ALT[season]" decoding="async" fetchpriority="high">
    </picture>
    <div class="season-tone" aria-hidden="true"></div>
    <div class="season-scrim" aria-hidden="true"></div>
    <div class="season-particles" aria-hidden="true">
      <span v-for="n in particleCount" :key="n" :style="{ '--i': n }"></span>
    </div>
    <div v-if="isNight" class="season-moon" aria-hidden="true"></div>
    <div v-else-if="isSunset" class="season-glow" aria-hidden="true"></div>
  </div>
</template>

<style scoped>
.season-scene {
  position: absolute;
  inset: 0;
  overflow: hidden;
  background: #0b1020;
}
.season-image {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 58%;
  transform: scale(1.04);
  filter: saturate(1.02) contrast(1.02);
  will-change: transform;
}
/* 时段调色 */
.season-tone {
  position: absolute;
  inset: 0;
  background: transparent;
  mix-blend-mode: soft-light;
  transition: background 1.2s ease;
}
.period-sunrise .season-tone { background: linear-gradient(180deg, #ffd9b0 0%, #ffb98a 55%, transparent 100%); opacity: .45; }
.period-morning .season-tone { background: linear-gradient(180deg, #eaf6ff 0%, transparent 60%); opacity: .28; }
.period-noon .season-tone { background: transparent; }
.period-evening .season-tone { background: linear-gradient(180deg, #ffcf9a 0%, transparent 70%); opacity: .38; }
.period-sunset .season-tone { background: linear-gradient(180deg, #ff8f5e 0%, #b45309 60%, transparent 100%); opacity: .5; }
.period-night .season-tone { background: linear-gradient(180deg, #0b1226 0%, #172554 60%, #0b1020 100%); mix-blend-mode: multiply; opacity: .78; }

/* 中间压暗，保证标题可读 */
.season-scrim {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 62% 54% at 50% 46%, rgba(8, 16, 28, .30), rgba(8, 16, 28, 0) 70%),
    linear-gradient(180deg, rgba(8, 16, 28, .18) 0%, rgba(8, 16, 28, 0) 26%, rgba(8, 16, 28, 0) 62%, rgba(8, 16, 28, .34) 100%);
}

.period-night .season-image { filter: saturate(.75) brightness(.62) contrast(1.05); }
.period-sunset .season-image { filter: saturate(1.12) sepia(.12) brightness(.94); }
.period-sunrise .season-image { filter: saturate(1.04) brightness(1.02); }

/* 月/落日 */
.season-moon {
  position: absolute;
  right: 14%;
  top: 16%;
  width: clamp(60px, 7vw, 110px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle at 38% 34%, #ffffff, #dbeafe 62%, #bfdbfe);
  box-shadow: 0 0 60px 22px rgba(191, 219, 254, .35);
  opacity: .9;
}
.season-glow {
  position: absolute;
  right: 10%;
  top: 12%;
  width: clamp(140px, 18vw, 300px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 214, 150, .55), rgba(255, 170, 90, .18) 55%, transparent 72%);
  filter: blur(6px);
}

/* 粒子：按季节换形态 */
.season-particles { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
.season-particles span {
  position: absolute;
  top: -8%;
  left: calc(var(--i) * 6.4%);
  width: 4px;
  height: 4px;
  border-radius: 50%;
  opacity: .6;
  animation: drift calc(14s + var(--i) * 1.1s) linear infinite;
  animation-delay: calc(var(--i) * -1.37s);
}
/* 春：杨花 */
.season-spring .season-particles span {
  background: radial-gradient(circle, #ffffff, #f6faf3 60%, rgba(255,255,255,0));
  box-shadow: 0 0 5px 1px rgba(255, 255, 255, .35);
}
/* 夏：光絮 / 萤光 */
.season-summer .season-particles span {
  background: radial-gradient(circle, #fffbe6, #fde68a 60%, rgba(253,230,138,0));
  box-shadow: 0 0 10px 2px rgba(253, 230, 138, .45);
}
/* 秋：枫叶 */
.season-autumn .season-particles span {
  width: 10px;
  height: 10px;
  border-radius: 2px 60% 2px 60%;
  background: linear-gradient(135deg, #f97316, #b91c1c);
  opacity: .8;
  animation-name: drift-leaf;
}
/* 冬：雪 */
.season-winter .season-particles span {
  background: radial-gradient(circle, #ffffff, #e2e8f0 70%, rgba(255,255,255,0));
  width: 6px;
  height: 6px;
  opacity: .9;
}

@keyframes drift {
  0% { transform: translate3d(0, 0, 0) scale(.85); opacity: 0; }
  12% { opacity: .8; }
  100% { transform: translate3d(7vw, 112vh, 0) scale(1.1); opacity: 0; }
}
@keyframes drift-leaf {
  0% { transform: translate3d(0, -6vh, 0) rotate(0deg); opacity: 0; }
  10% { opacity: .85; }
  50% { transform: translate3d(5vw, 52vh, 0) rotate(220deg); }
  100% { transform: translate3d(-3vw, 112vh, 0) rotate(460deg); opacity: 0; }
}

/* 手机：粒子少一点、慢一点，避免掉帧 */
@media (max-width: 640px) {
  .season-image { object-position: center 62%; transform: scale(1.02); }
  .season-particles span:nth-child(n+9) { display: none; }
  .season-glow { right: -4%; }
}

@media (prefers-reduced-motion: reduce) {
  .season-particles span { animation: none; opacity: 0; }
}
</style>
