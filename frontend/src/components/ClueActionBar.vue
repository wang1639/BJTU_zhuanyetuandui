<script setup lang="ts">
import { computed } from 'vue'
import type { ClueStatus } from '../types'

type ClueActionName = 'confirm' | 'ignore' | 'complete' | 'reopen'

const props = defineProps<{
  status: ClueStatus
  busy: boolean
  locked: boolean
  savingAction: ClueActionName | 'modify' | 'answer' | null
}>()

const emit = defineEmits<{
  confirm: []
  ignore: []
  complete: []
  modify: []
  reopen: []
}>()

const ignoreLabel = computed(() => (props.status === 'ignored' ? '恢复待复核' : '先忽略'))
const ignoreAction = computed<ClueActionName>(() => (props.status === 'ignored' ? 'reopen' : 'ignore'))
const canReopen = computed(
  () => props.status === 'confirmed' || props.status === 'modified' || props.status === 'completed',
)
const canComplete = computed(() => props.status !== 'completed')
const isDisabled = computed(() => props.busy || props.locked)

function handleIgnore(): void {
  if (ignoreAction.value === 'reopen') {
    emit('reopen')
  } else {
    emit('ignore')
  }
}
</script>

<template>
  <section class="action-section" aria-labelledby="action-heading">
    <div class="section-heading">
      <div>
        <p class="eyebrow">留下复习痕迹</p>
        <h3 id="action-heading">处理这条线索</h3>
      </div>
    </div>

    <div class="action-bar">
      <button
        type="button"
        class="button button-primary"
        :disabled="isDisabled"
        @click="emit('confirm')"
      >
        <span v-if="savingAction === 'confirm'" class="spinner" aria-hidden="true"></span>
        {{ status === 'confirmed' ? '保持已确认' : '已掌握，确认' }}
      </button>

      <button
        type="button"
        class="button button-secondary"
        :disabled="isDisabled"
        @click="emit('modify')"
      >
        修改 / 补记
      </button>

      <button
        v-if="canComplete"
        type="button"
        class="button button-secondary"
        :disabled="isDisabled"
        @click="emit('complete')"
      >
        <span v-if="savingAction === 'complete'" class="spinner" aria-hidden="true"></span>
        标记完成
      </button>

      <button
        type="button"
        class="button button-quiet"
        :disabled="isDisabled"
        @click="handleIgnore"
      >
        <span v-if="savingAction === ignoreAction" class="spinner" aria-hidden="true"></span>
        {{ ignoreLabel }}
      </button>

      <button
        v-if="canReopen"
        type="button"
        class="text-button action-reopen"
        :disabled="isDisabled"
        @click="emit('reopen')"
      >
        恢复为待复核
      </button>
    </div>

    <p v-if="locked" class="action-note">先在上方写下回忆并提交，再确认、忽略或补记。</p>
    <p v-else class="action-note">系统只保存你的复习状态与文字，不会自动判定你是否掌握。</p>
  </section>
</template>
