<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'
import type { RoleCode } from '@/types'

const auth = useAuth()
const router = useRouter()

interface NavItem {
  label: string
  to: string
  roles?: RoleCode[]
  public?: boolean
}

const NAV: NavItem[] = [
  { label: 'Tableau de bord', to: '/tableau-de-bord', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Catalogue', to: '/catalogue', public: true },
  { label: 'Réservations', to: '/reservations', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Clients', to: '/clients', roles: ['agent', 'caisse', 'gerant'] },
  { label: 'Stock', to: '/stock', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Finances', to: '/finances', roles: ['agent', 'caisse', 'gerant'] },
  { label: 'Logistique', to: '/logistique', roles: ['magasinier', 'livreur', 'gerant'] },
  { label: 'Mon espace', to: '/mon-espace', roles: ['client'] },
]

const visibleNav = computed(() =>
  NAV.filter((item) => {
    if (!auth.isAuthenticated) return item.public
    if (!item.roles) return true
    return auth.hasRole(...item.roles)
  }),
)

function logout() {
  auth.logout()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="layout">
    <aside class="sidebar" v-if="auth.isAuthenticated">
      <div class="brand">
        <img src="/favicon.svg" alt="" width="30" height="30" />
        <div class="brand-text">
          <strong>LokaLDMS</strong>
          <span>Louange Divine</span>
        </div>
      </div>
      <nav>
        <RouterLink v-for="item in visibleNav" :key="item.to" :to="item.to" class="nav-link">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>

    <div class="main">
      <header class="topbar">
        <RouterLink v-if="!auth.isAuthenticated" to="/catalogue" class="brand brand-inline">
          <img src="/favicon.svg" alt="" width="26" height="26" />
          <strong>Louange Divine Multiservices</strong>
        </RouterLink>
        <div class="spacer"></div>
        <template v-if="auth.isAuthenticated">
          <div class="user">
            <span class="user-name">{{ auth.user?.full_name }}</span>
            <span class="user-roles">{{ auth.roles.join(' · ') }}</span>
          </div>
          <button class="btn btn-ghost btn-sm" @click="logout">Déconnexion</button>
        </template>
        <RouterLink v-else to="/login" class="btn btn-sm">Se connecter</RouterLink>
      </header>

      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.layout { display: flex; min-height: 100vh; }
.sidebar {
  width: 236px;
  background: var(--navy);
  color: #dfe6f1;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}
.brand-text { display: flex; flex-direction: column; line-height: 1.2; }
.brand-text strong { color: #fff; font-size: 1.05rem; }
.brand-text span { color: var(--gold); font-size: 0.74rem; }
nav { padding: 12px 10px; display: flex; flex-direction: column; gap: 2px; }
.nav-link {
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  color: #cfd8e6;
  font-size: 0.92rem;
  font-weight: 500;
}
.nav-link:hover { background: rgba(255, 255, 255, 0.07); color: #fff; text-decoration: none; }
.nav-link.router-link-active { background: var(--gold); color: #1a1405; font-weight: 600; }

.main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.topbar {
  height: 60px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  padding: 0 24px;
  gap: 12px;
}
.brand-inline { color: var(--navy); }
.user { display: flex; flex-direction: column; align-items: flex-end; line-height: 1.2; }
.user-name { font-weight: 600; font-size: 0.9rem; }
.user-roles { font-size: 0.72rem; color: var(--muted); }
.content { padding: 24px; flex: 1; max-width: 1280px; width: 100%; }

@media (max-width: 760px) {
  .layout { flex-direction: column; }
  .sidebar { width: 100%; flex-direction: row; overflow-x: auto; }
  nav { flex-direction: row; padding: 8px; }
  .brand { border-bottom: none; }
}
</style>
