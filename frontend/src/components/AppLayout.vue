<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'
import type { RoleCode } from '@/types'
import BrandLogo from '@/components/BrandLogo.vue'
import AppIcon from '@/components/AppIcon.vue'

const auth = useAuth()
const router = useRouter()

interface NavItem {
  label: string
  short: string
  icon: string
  to: string
  roles?: RoleCode[]
  public?: boolean
}

const NAV: NavItem[] = [
  { label: 'Tableau de bord', short: 'Accueil', icon: 'dashboard', to: '/tableau-de-bord', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Catalogue', short: 'Catalogue', icon: 'box', to: '/catalogue', public: true },
  { label: 'Réservations', short: 'Résa', icon: 'calendar', to: '/reservations', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Clients', short: 'Clients', icon: 'users', to: '/clients', roles: ['agent', 'caisse', 'gerant'] },
  { label: 'Stock', short: 'Stock', icon: 'layers', to: '/stock', roles: ['agent', 'magasinier', 'livreur', 'caisse', 'gerant'] },
  { label: 'Facturation', short: 'Factures', icon: 'invoice', to: '/finances', roles: ['agent', 'caisse', 'gerant'] },
  { label: 'Logistique', short: 'Logist.', icon: 'truck', to: '/logistique', roles: ['magasinier', 'livreur', 'gerant'] },
  { label: 'Mon espace', short: 'Espace', icon: 'home', to: '/mon-espace', roles: ['client'] },
]

const ROLE_LABELS: Record<string, string> = {
  client: 'Client', agent: 'Agent', magasinier: 'Magasinier',
  livreur: 'Livreur', caisse: 'Caisse', gerant: 'Gérant',
}

const visibleNav = computed(() =>
  NAV.filter((item) => {
    if (!auth.isAuthenticated) return item.public
    if (!item.roles) return true
    return auth.hasRole(...item.roles)
  }),
)
const bottomNav = computed(() => visibleNav.value.slice(0, 5))

const initials = computed(() => {
  const n = (auth.user?.full_name || auth.user?.username || '').trim()
  if (!n) return '?'
  const parts = n.split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts[1]?.[0] ?? '')).toUpperCase() || n[0].toUpperCase()
})
const roleLabel = computed(() =>
  auth.roles.map((r) => ROLE_LABELS[r] ?? r).join(' · '),
)

const menuOpen = ref(false)
const drawerOpen = ref(false)
const search = ref('')

function logout() {
  menuOpen.value = false
  auth.logout()
  router.push({ name: 'login' })
}
function submitSearch() {
  const q = search.value.trim()
  router.push(q ? { path: '/catalogue', query: { q } } : { path: '/catalogue' })
}
function go(to: string) {
  drawerOpen.value = false
  router.push(to)
}
</script>

<template>
  <div class="layout">
    <!-- Sidebar -->
    <aside class="sidebar" :class="{ open: drawerOpen }" v-if="auth.isAuthenticated">
      <div class="brand">
        <BrandLogo variant="light" :size="30" />
      </div>
      <nav>
        <a
          v-for="item in visibleNav"
          :key="item.to"
          class="nav-link"
          :class="{ active: $route.path.startsWith(item.to) }"
          @click="go(item.to)"
        >
          <AppIcon :name="item.icon" :size="19" />
          <span>{{ item.label }}</span>
        </a>
      </nav>
      <button class="nav-link logout" @click="logout">
        <AppIcon name="logout" :size="19" />
        <span>Déconnexion</span>
      </button>
    </aside>
    <div class="backdrop" v-if="drawerOpen" @click="drawerOpen = false"></div>

    <!-- Main -->
    <div class="main">
      <header class="topbar">
        <button
          v-if="auth.isAuthenticated"
          class="icon-btn only-mobile"
          @click="drawerOpen = true"
          aria-label="Menu"
        >
          <AppIcon name="menu" :size="22" />
        </button>

        <RouterLink v-if="!auth.isAuthenticated" to="/catalogue" class="brand-inline">
          <BrandLogo variant="dark" :size="26" />
        </RouterLink>

        <form v-if="auth.isAuthenticated" class="search" @submit.prevent="submitSearch">
          <AppIcon name="search" :size="18" />
          <input v-model="search" placeholder="Rechercher…" />
        </form>
        <div class="spacer"></div>

        <template v-if="auth.isAuthenticated">
          <button class="icon-btn bell" aria-label="Notifications">
            <AppIcon name="bell" :size="20" />
          </button>
          <div class="usermenu">
            <button class="user-btn" @click="menuOpen = !menuOpen">
              <span class="avatar">{{ initials }}</span>
              <span class="user-id only-desk">
                <strong>{{ auth.user?.full_name || auth.user?.username }}</strong>
                <small>{{ roleLabel }}</small>
              </span>
              <AppIcon name="chevron-down" :size="16" class="only-desk" />
            </button>
            <template v-if="menuOpen">
              <div class="menu-backdrop" @click="menuOpen = false"></div>
              <div class="menu">
                <div class="menu-head">
                  <strong>{{ auth.user?.full_name || auth.user?.username }}</strong>
                  <small>{{ roleLabel }}</small>
                </div>
                <button class="menu-item" @click="logout">
                  <AppIcon name="logout" :size="17" /> Déconnexion
                </button>
              </div>
            </template>
          </div>
        </template>
        <RouterLink v-else to="/login" class="btn btn-sm">Se connecter</RouterLink>
      </header>

      <main class="content">
        <RouterView />
      </main>

      <!-- Nav mobile basse -->
      <nav class="bottomnav" v-if="auth.isAuthenticated">
        <a
          v-for="item in bottomNav"
          :key="item.to"
          class="bn-item"
          :class="{ active: $route.path.startsWith(item.to) }"
          @click="go(item.to)"
        >
          <AppIcon :name="item.icon" :size="20" />
          <span>{{ item.short }}</span>
        </a>
      </nav>
    </div>
  </div>
</template>

<style scoped>
.layout { display: flex; min-height: 100vh; }

/* ----- Sidebar ----- */
.sidebar {
  width: 240px;
  background: var(--navy);
  color: #dfe6f1;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
}
.brand { padding: 18px 20px; border-bottom: 1px solid rgba(255, 255, 255, 0.1); }
nav { padding: 14px 12px; display: flex; flex-direction: column; gap: 3px; flex: 1; overflow-y: auto; }
.nav-link {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: var(--radius-sm);
  color: #cfd8e6;
  font-size: 0.92rem;
  font-weight: 500;
  cursor: pointer;
  border: none;
  background: none;
  text-align: left;
  width: 100%;
}
.nav-link:hover { background: rgba(255, 255, 255, 0.08); color: #fff; text-decoration: none; }
.nav-link.active { background: var(--gold); color: #1a1405; font-weight: 600; }
.nav-link.active :deep(.ico) { color: #1a1405; }
.logout {
  margin: 10px 12px 16px;
  width: auto;
  color: #f0b8b0;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: var(--radius-sm);
  padding-top: 14px;
}
.logout:hover { background: rgba(192, 57, 43, 0.25); color: #ffd9d3; }

.backdrop {
  position: fixed; inset: 0; background: rgba(10, 20, 40, 0.45); z-index: 40;
}

/* ----- Main ----- */
.main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.topbar {
  height: 62px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  padding: 0 20px;
  gap: 14px;
  position: sticky;
  top: 0;
  z-index: 20;
}
.brand-inline { display: inline-flex; }
.icon-btn {
  position: relative;
  display: grid;
  place-items: center;
  width: 40px; height: 40px;
  border-radius: 10px;
  border: none;
  background: none;
  color: var(--navy);
  cursor: pointer;
}
.icon-btn:hover { background: #f1f4f9; }
.bell::after {
  content: '';
  position: absolute; top: 9px; right: 10px;
  width: 7px; height: 7px; border-radius: 50%;
  background: var(--danger); border: 1.5px solid #fff;
}

/* ----- User menu ----- */
.usermenu { position: relative; }
.user-btn {
  display: flex; align-items: center; gap: 9px;
  border: none; background: none; cursor: pointer; padding: 4px 6px; border-radius: 10px;
}
.user-btn:hover { background: #f1f4f9; }
.user-id { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.15; }
.user-id strong { font-size: 0.86rem; color: var(--navy); }
.user-id small { font-size: 0.72rem; color: var(--muted); }
.menu-backdrop { position: fixed; inset: 0; z-index: 30; }
.menu {
  position: absolute; right: 0; top: calc(100% + 8px);
  background: #fff; border: 1px solid var(--line); border-radius: var(--radius);
  box-shadow: var(--shadow); min-width: 210px; z-index: 31; overflow: hidden;
}
.menu-head { padding: 12px 14px; border-bottom: 1px solid var(--line); display: flex; flex-direction: column; }
.menu-head strong { color: var(--navy); font-size: 0.9rem; }
.menu-head small { color: var(--muted); font-size: 0.75rem; }
.menu-item {
  display: flex; align-items: center; gap: 9px; width: 100%;
  padding: 11px 14px; border: none; background: none; cursor: pointer;
  font-size: 0.88rem; font-weight: 600; color: var(--danger); text-align: left;
}
.menu-item:hover { background: var(--danger-bg); }

.content { padding: 24px; flex: 1; max-width: 1320px; width: 100%; }

/* ----- Nav mobile ----- */
.bottomnav { display: none; }

.only-mobile { display: none; }

@media (max-width: 960px) {
  .sidebar {
    position: fixed; left: 0; top: 0; z-index: 50;
    transform: translateX(-100%); transition: transform 0.22s ease;
    box-shadow: 0 0 40px rgba(0, 0, 0, 0.3);
  }
  .sidebar.open { transform: translateX(0); }
  .only-mobile { display: grid; }
  .search { max-width: none; }
  .bottomnav {
    display: flex;
    position: sticky; bottom: 0;
    background: #fff; border-top: 1px solid var(--line);
    padding: 6px 4px calc(6px + env(safe-area-inset-bottom));
    z-index: 20;
  }
  .bn-item {
    flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px;
    padding: 6px 2px; color: var(--muted); font-size: 0.68rem; font-weight: 600; cursor: pointer;
  }
  .bn-item.active { color: var(--gold-600); }
  .bn-item:hover { text-decoration: none; }
  .content { padding: 18px 16px; }
}
@media (max-width: 640px) {
  .only-desk { display: none; }
}
</style>
