<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDate, formatDateTime, statusBadgeClass } from '@/utils/format'
import type { Category, Paginated, Reservation } from '@/types'
import AppIcon from '@/components/AppIcon.vue'

const auth = useAuth()
const reservations = ref<Reservation[]>([])
const categories = ref<Category[]>([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const [r, c] = await Promise.all([
      api.get<Paginated<Reservation>>('/reservations/', { params: { page_size: 100 } }),
      api.get<Paginated<Category>>('/categories/', { params: { page_size: 100 } }).then((x) => x.data.results).catch(() => []),
    ])
    reservations.value = r.data.results
    categories.value = c
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

const now = new Date()
const nextResa = computed(() =>
  reservations.value
    .filter((x) => new Date(x.start) >= now && !['cancelled', 'refused', 'expired'].includes(x.status))
    .sort((a, b) => +new Date(a.start) - +new Date(b.start))[0] ?? null,
)

const MEDIAS = ['media-1', 'media-2', 'media-3', 'media-4', 'media-5', 'media-6']
function catIcon(name: string): string {
  const c = name.toLowerCase()
  if (c.includes('chaise')) return 'chair'
  if (c.includes('table')) return 'table'
  if (c.includes('son')) return 'speaker'
  if (c.includes('déco') || c.includes('deco')) return 'sparkles'
  if (c.includes('tente') || c.includes('barnum')) return 'home'
  return 'box'
}
function catMedia(i: number): string { return MEDIAS[i % MEDIAS.length] }
</script>

<template>
  <!-- Hero -->
  <div class="hero mb-2">
    <div class="hero-text">
      <h1>Bonjour {{ auth.user?.full_name?.split(' ')[0] || '' }} 👋</h1>
      <p>Suivez vos réservations et accédez à vos documents.</p>
      <RouterLink to="/catalogue" class="btn btn-gold">
        Voir le catalogue <AppIcon name="chevron-right" :size="16" />
      </RouterLink>
    </div>
    <div class="hero-art"><AppIcon name="sparkles" :size="60" :stroke="1.3" /></div>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>

  <template v-else>
    <!-- Prochaine réservation -->
    <div class="card card-pad mb-2" v-if="nextResa">
      <div class="row mb-1">
        <h3 style="margin:0">Ma prochaine réservation</h3>
        <div class="spacer"></div>
        <span class="badge" :class="statusBadgeClass(nextResa.status)">{{ nextResa.status_display }}</span>
      </div>
      <div class="ev-row" style="border:none;padding-bottom:0">
        <div class="ev-thumb media-1"><AppIcon name="calendar" :size="24" /></div>
        <div class="ev-main">
          <div class="ev-title">{{ nextResa.event?.nature_display || nextResa.code }}</div>
          <div class="ev-meta"><AppIcon name="clock" :size="13" /> {{ formatDateTime(nextResa.start) }}</div>
          <div class="ev-meta" v-if="nextResa.event?.address"><AppIcon name="pin" :size="13" /> {{ nextResa.event.address }}</div>
        </div>
        <RouterLink :to="`/reservations/${nextResa.id}`" class="btn btn-sm">Détails</RouterLink>
      </div>
    </div>

    <!-- Catégories -->
    <div class="card card-pad mb-2" v-if="categories.length">
      <div class="row mb-2">
        <h3 style="margin:0">Nos catégories</h3>
        <div class="spacer"></div>
        <RouterLink to="/catalogue" class="muted" style="font-size:.84rem">Voir tout →</RouterLink>
      </div>
      <div class="cat-grid">
        <RouterLink
          v-for="(c, i) in categories.slice(0, 6)"
          :key="c.id"
          to="/catalogue"
          class="cat-tile"
        >
          <div class="cat-media" :class="catMedia(i)"><AppIcon :name="catIcon(c.name)" :size="26" :stroke="1.5" /></div>
          <span>{{ c.name }}</span>
        </RouterLink>
      </div>
    </div>

    <!-- Mes dossiers -->
    <div class="row mb-1"><h3 style="margin:0">Mes réservations</h3></div>
    <div v-if="!reservations.length" class="empty">Aucun dossier pour le moment.</div>
    <div v-else class="grid grid-2">
      <RouterLink v-for="r in reservations" :key="r.id" :to="`/reservations/${r.id}`" class="card card-pad dossier">
        <div class="row">
          <strong>{{ r.code }}</strong>
          <div class="spacer"></div>
          <span class="badge" :class="statusBadgeClass(r.status)">{{ r.status_display }}</span>
        </div>
        <p class="muted" v-if="r.event">{{ r.event.nature_display }} · {{ formatDate(r.start) }}</p>
        <p class="mt-1"><strong>{{ fcfa(r.total_location) }}</strong></p>
      </RouterLink>
    </div>
  </template>
</template>

<style scoped>
.hero {
  display: flex;
  align-items: center;
  gap: 20px;
  border-radius: var(--radius);
  padding: 28px 28px;
  background: linear-gradient(120deg, var(--navy) 0%, var(--navy-700) 60%, var(--navy-500) 100%);
  color: #fff;
  overflow: hidden;
}
.hero-text { flex: 1; }
.hero-text h1 { color: #fff; margin: 0 0 6px; }
.hero-text p { color: #cfd8e6; margin: 0 0 16px; }
.hero-art { color: var(--gold); opacity: 0.85; flex-shrink: 0; }
.cat-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
.cat-tile {
  display: flex; flex-direction: column; align-items: center; gap: 8px;
  color: var(--navy); font-size: 0.82rem; font-weight: 600; text-align: center;
}
.cat-tile:hover { text-decoration: none; }
.cat-media {
  width: 100%; aspect-ratio: 1 / 1; border-radius: var(--radius-sm);
  display: grid; place-items: center; color: #fff;
}
.dossier { display: block; color: inherit; }
.dossier:hover { text-decoration: none; box-shadow: var(--shadow); }
@media (max-width: 760px) {
  .cat-grid { grid-template-columns: repeat(3, 1fr); }
  .hero-art { display: none; }
}
</style>
