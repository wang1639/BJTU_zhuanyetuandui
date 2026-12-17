<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  prompt: string
  modelValue: string
  saved: boolean
  saving: boolean
  disabled: boolean
  error: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
  submit: []
}>()

const buttonLabel = computed(() => {
  if (props.saving) return '保存中…'
  return props.saved ? '更新我的回忆' : '提交回忆，查看证据'
})
</script>

<template>
  <section class="recall-card" aria-labelledby="recall-heading">
    <div class="recall-intro">
      <span class="step-mark" aria-hidden="true">01</span>
      <div>
        <p class="eyebrow">先想再看</p>
        <h3 id="recall-heading">不急着翻材料，先写下你的回忆</h3>
      </div>
    </div>
    <p class="recall-prompt">{{ prompt }}</p>

    <label class="sr-only" for="recall-answer">我的回忆或补写内容</label>
    <textarea
      id="recall-answer"
      :value="modelValue"
      class="recall-textarea"
      rows="4"
      :disabled="disabled"
      placeholder="写下你的理解、关键词，或暂时想不起来的地方…"
      @input="emit('update:modelValue', ($event.target as HTMLTextAreaElement).value)"
    ></textarea>
    <p v-if="error" class="field-error" role="alert">{{ error }}</p>

    <div class="recall-actions">
      <button type="button" class="button button-primary" :disabled="saving || disabled" @click="emit('submit')">
        <span v-if="saving" class="spinner" aria-hidden="true"></span>
        {{ buttonLabel }}
      </button>
      <span class="recall-note">
        {{ saved ? '回忆已保存，可随时修改。' : '提交后才会展开课堂证据。' }}
      </span>
    </div>
  </section>
</template>
