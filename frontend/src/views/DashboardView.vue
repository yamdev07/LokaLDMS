<script setup lang="ts">
import { onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { fcfa, formatDateTime } from '@/utils/format'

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

onMounted(async () => {
  try {
    const res = await api.get('/dashboard/')
    data.value = res.data
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <h1>Tableau de bord</h1>
  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>

  <template v-else-if="data">
    <div class="grid grid-4 mb-2">
      <div class="stat">
        <div class="label">CA encaissé (hors caution)</div>
        <div class="value">{{ fcfa(data.revenue_total) }}</div>
        <div class="sub">dont {{ fcfa(data.revenue_month) }} ce mois</div>
      </div>
      <div class="stat">
        <div class="label">Cautions en attente</div>
        <div class="value">{{ fcfa(data.caution_held) }}</div>
        <div class="sub">à restituer après contrôle</div>
      </div>
      <div class="stat">
        <div class="label">Impayés</div>
        <div class="value">{{ fcfa(data.unpaid_amount) }}</div>
        <div class="sub">{{ data.unpaid_count }} dossier(s)</div>
      </div>
      <div class="stat">
        <div class="label">Retards / stock critique</div>
        <div class="value">{{ data.late_count }} / {{ data.stock_critical_count }}</div>
        <div class="sub">à surveiller</div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <div class="card-header"><h3 class="mt-0 mb-1" style="margin:0">Locations à venir</h3>
          <span class="badge">{{ data.upcoming_count }}</span></div>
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
        <div class="card-header"><h3 style="margin:0">Retards de retour</h3>
          <span class="badge" :class="data.late_count ? 'badge-danger' : ''">{{ data.late_count }}</span></div>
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

    <div class="card mt-2">
      <div class="card-header"><h3 style="margin:0">Stock critique</h3>
        <span class="badge" :class="data.stock_critical_count ? 'badge-warn' : ''">{{ data.stock_critical_count }}</span></div>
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
