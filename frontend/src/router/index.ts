import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'Home',
    component: () => import('@/views/HomeView.vue'),
    meta: { title: '首页' },
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', guestOnly: true },
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { title: '注册', guestOnly: true },
  },
  {
    path: '/verify-email',
    name: 'VerifyEmail',
    component: () => import('@/views/VerifyEmailView.vue'),
    meta: { title: '邮箱验证', requiresAuth: false },
  },
  {
    path: '/forgot-password',
    name: 'ForgotPassword',
    component: () => import('@/views/ForgotPasswordView.vue'),
    meta: { title: '忘记密码', requiresAuth: false },
  },
  {
    path: '/reset-password',
    name: 'ResetPassword',
    component: () => import('@/views/ResetPasswordView.vue'),
    meta: { title: '重置密码', requiresAuth: false },
  },
  {
    path: '/soups',
    name: 'Soups',
    component: () => import('@/views/soup/SoupListView.vue'),
    meta: { title: '海龟汤列表' },
  },
  {
    path: '/soups/create',
    name: 'CreateSoup',
    component: () => import('@/views/SoupCreateView.vue'),
    meta: { title: '发布海龟汤', requiresAuth: true },
  },
  {
    path: '/soups/:id/edit',
    name: 'EditSoup',
    component: () => import('@/views/SoupEditView.vue'),
    meta: { title: '修改海龟汤', requiresAuth: true },
  },
  {
    path: '/soups/:id',
    name: 'SoupDetail',
    component: () => import('@/views/SoupDetailView.vue'),
    meta: { title: '海龟汤详情' },
  },
  {
    path: '/collections/:id',
    name: 'CollectionDetail',
    component: () => import('@/views/CollectionDetailView.vue'),
    meta: { title: '合集详情' },
  },
  {
    path: '/leaderboard',
    name: 'Leaderboard',
    component: () => import('@/views/LeaderboardView.vue'),
    meta: { title: '排行榜' },
  },
  {
    path: '/hall-of-fame',
    name: 'HallOfFame',
    component: () => import('@/views/HallOfFameView.vue'),
    meta: { title: '殿堂' },
  },
  {
    path: '/posts',
    name: 'Notices',
    component: () => import('@/views/NoticeListView.vue'),
    meta: { title: '公告栏' },
  },
  {
    path: '/posts/create',
    name: 'CreateNotice',
    component: () => import('@/views/NoticeEditView.vue'),
    meta: { title: '发布公告', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/posts/:id/edit',
    name: 'EditNotice',
    component: () => import('@/views/NoticeEditView.vue'),
    meta: { title: '修改公告', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/posts/:id',
    name: 'NoticeDetail',
    component: () => import('@/views/NoticeDetailView.vue'),
    meta: { title: '公告详情' },
  },
  {
    path: '/competitions',
    name: 'Competitions',
    component: () => import('@/views/CompetitionListView.vue'),
    meta: { title: '比赛列表' },
  },
  {
    path: '/competitions/create',
    name: 'CreateCompetition',
    component: () => import('@/views/CompetitionCreateView.vue'),
    meta: { title: '发布比赛', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/competitions/:id/edit',
    name: 'EditCompetition',
    component: () => import('@/views/CompetitionEditView.vue'),
    meta: { title: '修改比赛', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/competitions/:id/judging',
    name: 'CompetitionJudging',
    component: () => import('@/views/CompetitionJudgingView.vue'),
    meta: { title: '比赛方评分', requiresAuth: true },
  },
  {
    path: '/competitions/:id',
    name: 'CompetitionDetail',
    component: () => import('@/views/CompetitionDetailView.vue'),
    meta: { title: '比赛详情' },
  },
  {
    path: '/ltda',
    name: 'LtdaHome',
    component: () => import('@/views/ltda/LtdaListView.vue'),
    meta: { title: 'LTDA 海龟汤鉴赏' },
  },
  {
    path: '/competitions/ltda/:slug',
    name: 'LtdaCompetition',
    component: () => import('@/views/ltda/LtdaDetailView.vue'),
    meta: { title: 'LTDA 比赛' },
  },
  {
    path: '/ltda/:slug',
    name: 'LtdaDetail',
    component: () => import('@/views/ltda/LtdaDetailView.vue'),
    meta: { title: 'LTDA 汤页' },
  },
  {
    path: '/admin/ltda',
    name: 'AdminLtda',
    component: () => import('@/views/admin/AdminLtdaView.vue'),
    meta: { title: 'LTDA 镜像管理', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/profile/:uid',
    name: 'Profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { title: '个人主页' },
  },
  {
    path: '/profile/:uid/titles',
    name: 'UserTitles',
    component: () => import('@/views/UserTitlesView.vue'),
    meta: { title: '称号墙' },
  },
  {
    path: '/titles',
    name: 'MyTitles',
    component: () => import('@/views/MyTitlesView.vue'),
    meta: { title: '称号中心' },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('@/views/SettingsView.vue'),
    meta: { title: '设置', requiresAuth: true },
  },
  {
    path: '/messages',
    name: 'Messages',
    component: () => import('@/views/MessageView.vue'),
    meta: { title: '私信', requiresAuth: true },
  },
  {
    path: '/system-messages',
    name: 'SystemMessages',
    component: () => import('@/views/SystemMessageView.vue'),
    meta: { title: '系统消息', requiresAuth: true },
  },
  {
    path: '/admin/broadcasts',
    name: 'BroadcastCenter',
    component: () => import('@/views/admin/BroadcastCenterView.vue'),
    meta: { title: '广播中心', requiresAuth: true, requiresRoot: true },
  },
  {
    path: '/admin/medals',
    name: 'AdminMedals',
    component: () => import('@/views/admin/AdminMedalsView.vue'),
    meta: { title: '纪念章发放', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin',
    name: 'Admin',
    component: () => import('@/views/admin/AdminDashboard.vue'),
    meta: { title: '管理后台', requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/search',
    name: 'Search',
    component: () => import('@/views/SearchView.vue'),
    meta: { title: '搜索' },
  },
  {
    path: '/notifications',
    name: 'Notifications',
    component: () => import('@/views/NotificationView.vue'),
    meta: { title: '通知', requiresAuth: true },
  },
  {
    path: '/surveys',
    name: 'Surveys',
    component: () => import('@/views/SurveyListView.vue'),
    meta: { title: '问卷调查' },
  },
  {
    path: '/surveys/:id',
    name: 'SurveyDetail',
    component: () => import('@/views/SurveyDetailView.vue'),
    meta: { title: '问卷详情' },
  },
  {
    path: '/error/:code(4\\d\\d|5\\d\\d)',
    name: 'Error',
    component: () => import('@/views/ErrorView.vue'),
    meta: { title: '错误' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('@/views/ErrorView.vue'),
    meta: { title: '页面不存在' },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, _from, savedPosition) {
    if (to.hash) return { el: to.hash, behavior: 'smooth' }
    // 回到首页时始终从 Banner 顶部开始，避免沿用上一页的滚动位置
    if (to.name === 'Home') return { top: 0 }
    return savedPosition ?? { top: 0 }
  },
})

// 路由守卫
router.beforeEach(async (to, _from, next) => {
  // 设置页面标题
  document.title = to.meta.title ? `${to.meta.title} - 汤吧社区` : '汤吧社区'

  const auth = useAuthStore()
  await auth.init()
  const token = auth.accessToken
  const requiresAuth = to.meta.requiresAuth === true
  const guestOnly = to.meta.guestOnly === true
  const requiresAdmin = to.meta.requiresAdmin === true
  const requiresRoot = to.meta.requiresRoot === true
  
  if (requiresAuth && !token) {
    next({ name: 'Login', query: { redirect: to.fullPath } })
    return
  }

  if (guestOnly && token) {
    next({ name: 'Home' })
    return
  }
  
  if (requiresAdmin) {
    // 这里可以检查用户角色
    const userRole = auth.user?.role
    if (userRole !== 'admin' && userRole !== 'root') {
      next({ name: 'Home' })
      return
    }
  }

  if (requiresRoot && auth.user?.role !== 'root') {
    next({ name: 'Home' })
    return
  }
  
  next()
})

// 蓝绿发布后旧页签引用的 chunk 可能已被替换，命中加载失败时自动整页刷新一次
router.onError((error, to) => {
  const msg = String((error as unknown as { message?: string })?.message || error)
  if (!/Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i.test(msg)) return
  const key = 'ctg-chunk-reload'
  const last = Number(sessionStorage.getItem(key) || 0)
  if (Date.now() - last < 10000) return
  sessionStorage.setItem(key, String(Date.now()))
  window.location.assign(to.fullPath || window.location.href)
})

export default router
