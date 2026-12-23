<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDate, formatDateTime } from '@/utils/format'
import type { Paginated, Payment } from '@/types'
import AppIcon from '@/components/AppIcon.vue'

interface Quote {
  id: number; number: string; reservation: number; reservation_code: string
  status: string; status_display: string; total_location: number
  deposit_amount: number; caution_amount: number; issued_at: string | null; valid_until: string | null
}
interface Invoice {
  id: number; number: string; reservation: number; reservation_code: string
  status: string; status_display: string; total_location: number
  extra_total: number; total: number; issued_at: string | null
}

const auth = useAuth()
const canReverse = auth.hasRole('caisse', 'gerant')

const tab = ref<'devis' | 'factures' | 'paiements' | 'cautions'>('devis')
const quotes = ref<Quote[]>([])
const invoices = ref<Invoice[]>([])
const payments = ref<Payment[]>([])
const loading = ref(true)
const error = ref('')

const REVENUE_IN = ['deposit', 'balance', 'fee', 'penalty']
const CAUTION = ['caution_in', 'caution_refund', 'caution_retained']

const cautions = computed(() => payments.value.filter((p) => CAUTION.includes(p.kind)))
const monthRevenue = computed(() => {
  const now = new Date()
  return payments.value.reduce((sum, p) => {
    const d = new Date(p.created_at)
    if (d.getFullYear() !== now.getFullYear() || d.getMonth() !== now.getMonth()) return sum
    if (!REVENUE_IN.includes(p.kind)) return sum
    return sum + (p.is_reversal ? -p.amount : p.amount)
  }, 0)
})

function badgeFor(status: string): string {
  const s = status.toLowerCase()
  if (/(accept|pay|regl|réglé|regle|solde)/.test(s)) return 'badge-success'
  if (/(refus|annul|cancel|expir|rejet)/.test(s)) return 'badge-danger'
  if (/(attente|draft|brouillon)/.test(s)) return 'badge-warn'
  return 'badge'
}

async function safe<T>(url: string): Promise<T[]> {
  try {
    const { data } = await api.get<Paginated<T>>(url, { params: { page_size: 200 } })
    return data.results
  } catch {
    return []
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [q, i, p] = await Promise.all([
      safe<Quote>('/quotes/'),
      safe<Invoice>('/invoices/'),
      api.get<Paginated<Payment>>('/payments/', { params: { page_size: 200 } }).then((r) => r.data.results),
    ])
    quotes.value = q
    invoices.value = i
    payments.value = p
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function reverse(p: Payment) {
  if (!confirm(`Annuler le reçu ${p.receipt_number} ?`)) return
  try {
    await api.post(`/payments/${p.id}/reverse/`)
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}

function exportCsv() {
  const header = ['Reçu', 'Date', 'Type', 'Mode', 'Montant', 'Annulation', 'Référence']
  const rows = payments.value.map((p) => [
    p.receipt_number, p.created_at, p.kind_display, p.method_display,
    p.is_reversal ? -p.amount : p.amount, p.is_reversal ? 'oui' : 'non', p.reference,
  ])
  const csv = [header, ...rows].map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(';')).join('\n')
  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `encaissements_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

const TABS: [typeof tab.value, string][] = [
  ['devis', 'Devis'], ['factures', 'Factures'], ['paiements', 'Paiements'], ['cautions', 'Cautions'],
]
</script>

<template>
  <div class="page-head">
    <div>
      <h1>Devis et factures</h1>
      <div class="sub">Gérez vos devis, factures et paiements</div>
    </div>
    <button class="btn btn-ghost" @click="exportCsv">
      <AppIcon name="invoice" :size="16" /> Exporter CSV
    </button>
  </div>

  <div class="card">
    <div class="tabs" style="padding:0 8px">
      <button v-for="[v, l] in TABS" :key="v" class="tab" :class="{ active: tab === v }" @click="tab = v">{{ l }}</button>
    </div>

    <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
    <div v-else-if="error" class="alert alert-danger" style="margin:16px">{{ error }}</div>

    <template v-else>
      <!-- Devis -->
      <table v-if="tab === 'devis'" class="table">
        <thead><tr><th>N°</th><th>Réservation</th><th>Émis le</th><th>Statut</th><th class="text-right">Montant</th></tr></thead>
        <tbody>
          <tr v-for="q in quotes" :key="q.id">
            <td><strong>{{ q.number }}</strong></td>
            <td><RouterLink :to="`/reservations/${q.reservation}`">{{ q.reservation_code }}</RouterLink></td>
            <td class="nowrap muted">{{ formatDate(q.issued_at) }}</td>
            <td><span class="badge" :class="badgeFor(q.status_display)">{{ q.status_display }}</span></td>
            <td class="text-right nowrap">{{ fcfa(q.total_location) }}</td>
          </tr>
          <tr v-if="!quotes.length"><td colspan="5" class="empty">Aucun devis.</td></tr>
        </tbody>
      </table>

      <!-- Factures -->
      <table v-else-if="tab === 'factures'" class="table">
        <thead><tr><th>N°</th><th>Réservation</th><th>Émise le</th><th>Statut</th><th class="text-right">Total</th></tr></thead>
        <tbody>
          <tr v-for="i in invoices" :key="i.id">
            <td><strong>{{ i.number }}</strong></td>
            <td><RouterLink :to="`/reservations/${i.reservation}`">{{ i.reservation_code }}</RouterLink></td>
            <td class="nowrap muted">{{ formatDate(i.issued_at) }}</td>
            <td><span class="badge" :class="badgeFor(i.status_display)">{{ i.status_display }}</span></td>
            <td class="text-right nowrap">{{ fcfa(i.total) }}</td>
          </tr>
          <tr v-if="!invoices.length"><td colspan="5" class="empty">Aucune facture.</td></tr>
        </tbody>
      </table>

      <!-- Paiements -->
      <table v-else-if="tab === 'paiements'" class="table">
        <thead><tr><th>Reçu</th><th>Date</th><th>Type</th><th>Mode</th><th>Réf.</th><th class="text-right">Montant</th><th v-if="canReverse"></th></tr></thead>
        <tbody>
          <tr v-for="p in payments" :key="p.id">
            <td>{{ p.receipt_number }}</td>
            <td class="nowrap muted">{{ formatDateTime(p.created_at) }}</td>
            <td>{{ p.kind_display }} <span v-if="p.is_reversal" class="badge badge-danger">annul.</span></td>
            <td class="muted">{{ p.method_display }}</td>
            <td class="muted">{{ p.reference || '—' }}</td>
            <td class="text-right nowrap">{{ p.is_reversal ? '−' : '' }}{{ fcfa(p.amount) }}</td>
            <td v-if="canReverse" class="text-right">
              <button v-if="!p.is_reversal" class="btn btn-ghost btn-sm" @click="reverse(p)">Annuler</button>
            </td>
          </tr>
          <tr v-if="!payments.length"><td colspan="7" class="empty">Aucun encaissement.</td></tr>
        </tbody>
      </table>

      <!-- Cautions -->
      <table v-else class="table">
        <thead><tr><th>Reçu</th><th>Date</th><th>Mouvement</th><th>Mode</th><th class="text-right">Montant</th></tr></thead>
        <tbody>
          <tr v-for="p in cautions" :key="p.id">
            <td>{{ p.receipt_number }}</td>
            <td class="nowrap muted">{{ formatDateTime(p.created_at) }}</td>
            <td>{{ p.kind_display }}</td>
            <td class="muted">{{ p.method_display }}</td>
            <td class="text-right nowrap">{{ fcfa(p.amount) }}</td>
          </tr>
          <tr v-if="!cautions.length"><td colspan="5" class="empty">Aucun mouvement de caution.</td></tr>
        </tbody>
      </table>
    </template>
  </div>

  <!-- Encaissements du mois -->
  <div class="card card-pad month-sum mt-2">
    <div class="ico-chip teal"><AppIcon name="check" :size="20" /></div>
    <div>
      <div class="muted" style="font-size:.82rem">Encaissements du mois (hors caution)</div>
      <strong style="font-size:1.3rem; color:var(--navy)">{{ fcfa(monthRevenue) }}</strong>
    </div>
    <div class="spacer"></div>
    <RouterLink to="/tableau-de-bord" class="btn btn-ghost">Voir le tableau de bord</RouterLink>
  </div>
</template>

<style scoped>
.month-sum { display: flex; align-items: center; gap: 14px; background: #fcfaf4; }
@media (max-width: 560px) {
  .month-sum { flex-wrap: wrap; }
  .month-sum .btn { width: 100%; justify-content: center; }
}
</style>
