<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = withDefaults(defineProps<{
  src?: string | null
  name?: string | null
  size?: number
}>(), { size: 36, src: null, name: null })

const failed = ref(false)
watch(() => props.src, () => { failed.value = false })

const initial = computed(() => (props.name || '?').trim().slice(0, 1).toUpperCase())
const box = computed(() => `${props.size}px`)
const font = computed(() => `${Math.max(10, Math.round(props.size * 0.4))}px`)
</script>

<template>
  <img
    v-if="src && !failed"
    :src="src"
    :alt="name || '头像'"
    :style="{ width: box, height: box }"
    class="shrink-0 rounded-full object-cover"
    loading="lazy"
    decoding="async"
    referrerpolicy="no-referrer"
    @error="failed = true"
  >
  <span
    v-else
    :style="{ width: box, height: box, fontSize: font }"
    class="flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-500 font-semibold text-white select-none"
    aria-hidden="true"
  >{{ initial }}</span>
</template>
