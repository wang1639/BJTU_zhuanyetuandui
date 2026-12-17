<script setup lang="ts">
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="app-frame">
    <header class="site-header">
      <RouterLink class="brand" to="/courses" aria-label="返回课程列表">
        <span class="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <path d="M6 5.5h9.2a3 3 0 0 1 3 3v10H9.2a3.2 3.2 0 0 1-3.2-3.2v-9.8Z" stroke="currentColor" stroke-width="1.7" />
            <path d="M6 15.4h12.2M9.5 9h5.2m-5.2 3h3.4" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
        </span>
        <span class="brand-copy">
          <strong>复盘间</strong>
          <small>计算机基础课程复习系统</small>
        </span>
      </RouterLink>

      <nav class="site-nav" aria-label="主导航">
        <RouterLink to="/courses">我的课程</RouterLink>
      </nav>
    </header>

    <main class="app-main">
      <RouterView />
    </main>

    <footer class="site-footer">
      <span>建议复核，不替代你自己的判断。</span>
      <span>所有作答与修改都会保存到后端，刷新后仍可继续。</span>
    </footer>
  </div>
</template>
