<script setup lang="ts">
withDefaults(defineProps<{ size?: number }>(), { size: 20 })
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <circle cx="16" cy="16" r="14" fill="#F6C445" stroke="#B45309" stroke-width="2" />
    <circle cx="16" cy="16" r="10" fill="#FFE8A3" stroke="#D97706" stroke-width="1.2" />
    <path d="M16 7.6l2.35 4.76 5.25.76-3.8 3.7.9 5.23L16 19.6l-4.7 2.45.9-5.23-3.8-3.7 5.25-.76L16 7.6z" fill="#D97706" />
  </svg>
</template>
