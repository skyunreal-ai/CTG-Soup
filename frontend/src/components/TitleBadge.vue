<script setup lang="ts">
import { computed } from 'vue'
import type { TitleInfo } from '@/types'

const props = withDefaults(defineProps<{
  title?: TitleInfo | null
  compact?: boolean
}>(), { title: null, compact: false })

const palette: Record<string, string> = {
  slate: '#475569',
  blue: '#2563eb',
  teal: '#0d9488',
  indigo: '#4f46e5',
  violet: '#7c3aed',
  amber: '#c2740a',
  gold: '#b45309',
  red: '#dc2626',
  cyan: '#0e7490',
}

const style = computed(() => ({ background: palette[props.title?.color || 'slate'] || palette.slate }))
</script>

<template>
  <span
    v-if="title"
    class="title-chip"
    :class="{ 'title-chip-compact': compact }"
    :style="style"
    :title="`${title.kind === 'level' ? '等级称号' : '成就称号'}：${title.name}`"
  >
    <span aria-hidden="true">{{ title.icon }}</span>{{ title.name }}
  </span>
</template>

<style scoped>
.title-chip {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: .22rem;
  border-radius: 999px;
  padding: .16rem .5rem;
  font-size: .68rem;
  font-weight: 800;
  line-height: 1.2;
  color: #fff;
  letter-spacing: .01em !important;
  box-shadow: 0 1px 0 rgba(15, 23, 42, .18), 0 3px 8px rgba(15, 23, 42, .12);
  white-space: nowrap;
}
.title-chip-compact { padding: .12rem .4rem; font-size: .62rem; }
</style>
