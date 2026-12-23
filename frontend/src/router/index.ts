import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuth } from '@/stores/auth'
import type { RoleCode } from '@/types'

import AppLayout from '@/components/AppLayout.vue'

const STAFF: RoleCode[] = ['agent', 'magasinier', 'livreur', 'caisse', 'gerant']
const FINANCE: RoleCode[] = ['agent', 'caisse', 'gerant']

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { bare: true } },
  { path: '/fiche/:token', name: 'fiche', component: () => import('@/views/FicheSignatureView.vue'), meta: { bare: true } },
  {
    path: '/',
    component: AppLayout,
    children: [
      { path: '', name: 'home', redirect: { name: 'dashboard' } },
      { path: 'catalogue', name: 'catalog', component: () => import('@/views/CatalogView.vue'), meta: { public: true } },
      { path: 'tableau-de-bord', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { roles: STAFF } },
      { path: 'reservations', name: 'reservations', component: () => import('@/views/ReservationsView.vue'), meta: { roles: STAFF } },
      { path: 'reservations/:id', name: 'reservation-detail', component: () => import('@/views/ReservationDetailView.vue'), meta: { auth: true } },
      { path: 'clients', name: 'clients', component: () => import('@/views/ClientsView.vue'), meta: { roles: FINANCE } },
      { path: 'stock', name: 'stock', component: () => import('@/views/StockView.vue'), meta: { roles: STAFF } },
      { path: 'finances', name: 'finances', component: () => import('@/views/FinanceView.vue'), meta: { roles: FINANCE } },
      { path: 'logistique', name: 'logistics', component: () => import('@/views/LogisticsView.vue'), meta: { roles: ['magasinier', 'livreur', 'gerant'] } },
      { path: 'mon-espace', name: 'client-space', component: () => import('@/views/ClientSpaceView.vue'), meta: { auth: true } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuth()
  if (!auth.ready) await auth.fetchMe()

  if (to.meta.bare || to.meta.public) {
    // Déjà connecté sur /login → rediriger vers l'accueil adapté.
    if (to.name === 'login' && auth.isAuthenticated) {
      return auth.isStaff ? { name: 'dashboard' } : { name: 'client-space' }
    }
    return true
  }

  if (!auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }

  // Redirection accueil selon le rôle.
  if (to.name === 'home') {
    return auth.isStaff ? { name: 'dashboard' } : { name: 'client-space' }
  }

  const roles = to.meta.roles as RoleCode[] | undefined
  if (roles && !auth.hasRole(...roles)) {
    return auth.isStaff ? { name: 'dashboard' } : { name: 'client-space' }
  }
  return true
})

export default router
