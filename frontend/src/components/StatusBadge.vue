<script setup lang="ts">
import { computed } from 'vue'
import { CLUE_STATUS_DESCRIPTIONS, CLUE_STATUS_LABELS } from '../constants'
import type { ClueStatus } from '../types'

const props = defineProps<{ status: ClueStatus }>()

const label = computed(() => CLUE_STATUS_LABELS[props.status])
const description = computed(() => CLUE_STATUS_DESCRIPTIONS[props.status])
</script>

<template>
  <span :class="['status-badge', `status-${status}`]" :title="description">
    <span class="status-dot" aria-hidden="true"></span>{{ label }}
  </span>
</template>
