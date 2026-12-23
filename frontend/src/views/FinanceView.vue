<script setup lang="ts">
import { onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDateTime } from '@/utils/format'
import type { Paginated, Payment } from '@/types'

const auth = useAuth()
const canReverse = auth.hasRole('caisse', 'gerant')

const payments = ref<Payment[]>([])
const loading = ref(true)
const error = ref('')
const kindFilter = ref('')
const search = ref('')

const KINDS = [
  ['deposit', 'Acompte'], ['balance', 'Solde'], ['fee', 'Frais'], ['penalty', 'Pénalité'],
  ['caution_in', 'Caution encaissée'], ['caution_refund', 'Caution restituée'],
  ['caution_retained', 'Caution retenue'], ['refund', 'Remboursement'],
]

async function load() {
  loading.value = true
  try {
    const { data } = await api.get<Paginated<Payment>>('/payments/', {
      params: { kind: kindFilter.value || undefined, search: search.value || undefined, page_size: 200 },
    })
    payments.value = data.results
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
</script>

<template>
  <div class="row mb-2">
    <h1 style="margin:0">Finances — états de caisse</h1>
    <div class="spacer"></div>
    <button class="btn btn-ghost" @click="exportCsv">Exporter CSV</button>
  </div>

  <div class="card card-pad mb-2 row row-wrap">
    <input v-model="search" placeholder="Reçu, référence…" style="max-width:260px" @keyup.enter="load" />
    <select v-model="kindFilter" style="max-width:220px" @change="load">
      <option value="">Tous les types</option>
      <option v-for="[v, l] in KINDS" :key="v" :value="v">{{ l }}</option>
    </select>
    <button class="btn btn-ghost" @click="load">Filtrer</button>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else class="card">
    <table class="table">
      <thead><tr><th>Reçu</th><th>Date</th><th>Type</th><th>Mode</th><th>Référence</th><th class="text-right">Montant</th><th v-if="canReverse"></th></tr></thead>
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
  </div>
</template>
