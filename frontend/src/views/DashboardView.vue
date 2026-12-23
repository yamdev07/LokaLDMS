<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { fcfa, formatDate, formatDateTime } from '@/utils/format'
import AppIcon from '@/components/AppIcon.vue'
import LineChart from '@/components/LineChart.vue'

interface Brief {
  id: number
  code: string
  client: string
  start: string
  end: string
  logistics_status: string
}
interface StockBrief { article: string; reference: string; usable: number; threshold: number }
interface Dashboard {
  revenue_total: number
  revenue_month: number
  caution_held: number
  upcoming_count: number
  upcoming: Brief[]
  late_count: number
  late: Brief[]
  stock_critical_count: number
  stock_critical: StockBrief[]
  unpaid_count: number
  unpaid_amount: number
}

const data = ref<Dashboard | null>(null)
const loading = ref(true)
const error = ref('')

const reservationsTotal = ref(0)
const clientsTotal = ref(0)
const articlesInStock = ref(0)

const WEEKDAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
const thisWeek = ref<number[]>([0, 0, 0, 0, 0, 0, 0])
const lastWeek = ref<number[]>([0, 0, 0, 0, 0, 0, 0])

function startOfWeek(d: Date): Date {
  const x = new Date(d)
  x.setHours(0, 0, 0, 0)
  const day = (x.getDay() + 6) % 7 // Lundi = 0
  x.setDate(x.getDate() - day)
  return x
}
const weekStart = startOfWeek(new Date())
const prevWeekStart = new Date(weekStart.getTime() - 7 * 86400000)
const weekRangeLabel = computed(
  () => `${formatDate(weekStart.toISOString())} – ${formatDate(new Date(weekStart.getTime() + 6 * 86400000).toISOString())}`,
)

const chartSeries = computed(() => [
  { name: 'Cette semaine', color: '#3b5bdb', values: thisWeek.value, fill: true },
  { name: 'Semaine précédente', color: '#b9c6e8', values: lastWeek.value },
])

const nextEvent = computed(() => data.value?.upcoming?.[0] ?? null)

async function safeCount(url: string): Promise<{ count: number; results: any[] }> {
  try {
    const res = await api.get(url, { params: { page_size: 500 } })
    return { count: res.data.count ?? 0, results: res.data.results ?? [] }
  } catch {
    return { count: 0, results: [] }
  }
}

onMounted(async () => {
  try {
    const [dash, resa, clients, stocks] = await Promise.all([
      api.get('/dashboard/'),
      safeCount('/reservations/'),
      safeCount('/clients/'),
      safeCount('/stocks/'),
    ])
    data.value = dash.data
    reservationsTotal.value = resa.count
    clientsTotal.value = clients.count
    articlesInStock.value = stocks.results.reduce(
      (sum: number, s: any) => sum + (Number(s.serviceable) || 0),
      0,
    )

    // Évolution par jour (création de réservation), cette semaine vs précédente
    const tw = [0, 0, 0, 0, 0, 0, 0]
    const lw = [0, 0, 0, 0, 0, 0, 0]
    for (const r of resa.results) {
      const created = new Date(r.created_at)
      if (Number.isNaN(created.getTime())) continue
      const idx = (created.getDay() + 6) % 7
      if (created >= weekStart) tw[idx]++
      else if (created >= prevWeekStart) lw[idx]++
    }
    thisWeek.value = tw
    lastWeek.value = lw
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page-head">
    <div>
      <h1>Tableau de bord</h1>
      <div class="sub">Bienvenue sur votre espace d'administration</div>
    </div>
    <span class="pill-btn"><AppIcon name="calendar" :size="16" /> {{ weekRangeLabel }}</span>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>

  <template v-else-if="data">
    <!-- Tuiles -->
    <div class="tiles mb-2">
      <div class="tile tile-blue">
        <div class="tile-ico"><AppIcon name="calendar" :size="24" /></div>
        <div class="tile-val">{{ reservationsTotal }}</div>
        <div class="tile-label">Réservations</div>
      </div>
      <div class="tile tile-gold">
        <div class="tile-ico"><AppIcon name="wallet" :size="24" /></div>
        <div class="tile-val">{{ fcfa(data.revenue_total) }}</div>
        <div class="tile-label">Revenus encaissés · {{ fcfa(data.revenue_month) }} ce mois</div>
      </div>
      <div class="tile tile-purple">
        <div class="tile-ico"><AppIcon name="box" :size="24" /></div>
        <div class="tile-val">{{ articlesInStock }}</div>
        <div class="tile-label">Articles en stock · {{ data.stock_critical_count }} sous le seuil</div>
      </div>
      <div class="tile tile-teal">
        <div class="tile-ico"><AppIcon name="users" :size="24" /></div>
        <div class="tile-val">{{ clientsTotal }}</div>
        <div class="tile-label">Clients · {{ data.upcoming_count }} événement(s) à venir</div>
      </div>
    </div>

    <!-- Graphe + prochain événement -->
    <div class="dash-row mb-2">
      <div class="card card-pad">
        <div class="row mb-2">
          <h3 style="margin:0">Évolution des réservations</h3>
        </div>
        <LineChart :labels="WEEKDAYS" :series="chartSeries" />
      </div>

      <div class="card card-pad next-ev">
        <h3 style="margin:0 0 12px">Prochain événement</h3>
        <template v-if="nextEvent">
          <div class="next-media media-1"><AppIcon name="calendar" :size="34" /></div>
          <div class="next-title">{{ nextEvent.client }}</div>
          <div class="ev-meta"><AppIcon name="clock" :size="14" /> {{ formatDateTime(nextEvent.start) }}</div>
          <div class="ev-meta"><AppIcon name="box" :size="14" /> {{ nextEvent.code }}</div>
          <RouterLink :to="`/reservations/${nextEvent.id}`" class="btn btn-sm mt-2">
            Voir détails <AppIcon name="chevron-right" :size="15" />
          </RouterLink>
        </template>
        <div v-else class="empty" style="padding:24px 0">Aucun événement à venir.</div>
      </div>
    </div>

    <!-- Listes -->
    <div class="grid grid-2 mb-2">
      <div class="card">
        <div class="card-header">
          <h3 style="margin:0">Locations à venir</h3>
          <span class="badge">{{ data.upcoming_count }}</span>
        </div>
        <table class="table" v-if="data.upcoming.length">
          <thead><tr><th>Code</th><th>Client</th><th>Début</th></tr></thead>
          <tbody>
            <tr v-for="r in data.upcoming" :key="r.id">
              <td><RouterLink :to="`/reservations/${r.id}`">{{ r.code }}</RouterLink></td>
              <td>{{ r.client }}</td>
              <td class="nowrap">{{ formatDateTime(r.start) }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty">Aucune location à venir.</div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 style="margin:0">Retards de retour</h3>
          <span class="badge" :class="data.late_count ? 'badge-danger' : ''">{{ data.late_count }}</span>
        </div>
        <table class="table" v-if="data.late.length">
          <thead><tr><th>Code</th><th>Client</th><th>Fin prévue</th></tr></thead>
          <tbody>
            <tr v-for="r in data.late" :key="r.id">
              <td><RouterLink :to="`/reservations/${r.id}`">{{ r.code }}</RouterLink></td>
              <td>{{ r.client }}</td>
              <td class="nowrap">{{ formatDateTime(r.end) }}</td>
            </tr>
          </tbody>
        </table>
        <div v-else class="empty">Aucun retard.</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 style="margin:0">Stock critique</h3>
        <span class="badge" :class="data.stock_critical_count ? 'badge-warn' : ''">{{ data.stock_critical_count }}</span>
      </div>
      <table class="table" v-if="data.stock_critical.length">
        <thead><tr><th>Article</th><th>Référence</th><th class="text-right">Utilisable</th><th class="text-right">Seuil</th></tr></thead>
        <tbody>
          <tr v-for="s in data.stock_critical" :key="s.reference">
            <td>{{ s.article }}</td><td>{{ s.reference }}</td>
            <td class="text-right"><strong>{{ s.usable }}</strong></td>
            <td class="text-right muted">{{ s.threshold }}</td>
          </tr>
        </tbody>
      </table>
      <div v-else class="empty">Aucun stock sous le seuil d'alerte.</div>
    </div>
  </template>
</template>

<style scoped>
.dash-row { display: grid; grid-template-columns: 2fr 1fr; gap: 16px; }
.next-ev { display: flex; flex-direction: column; }
.next-media {
  height: 120px; border-radius: var(--radius-sm); display: grid; place-items: center;
  color: #fff; margin-bottom: 12px;
}
.next-title { font-weight: 700; color: var(--navy); font-size: 1.05rem; }
.next-ev .btn { align-self: flex-start; }
@media (max-width: 920px) {
  .dash-row { grid-template-columns: 1fr; }
}
</style>
