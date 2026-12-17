import { createRouter, createWebHistory } from 'vue-router'
import CourseListView from '../pages/CourseListView.vue'
import SessionView from '../pages/SessionView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      redirect: '/courses',
    },
    {
      path: '/courses',
      name: 'courses',
      component: CourseListView,
      meta: { title: '我的课程' },
    },
    {
      path: '/sessions/:sessionId',
      name: 'session',
      component: SessionView,
      meta: { title: '课次复盘' },
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/courses',
    },
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : ''
  document.title = title ? `${title} · 复盘间` : '复盘间 · 课堂复盘工作台'
})

export default router
