<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import api, { errorMessage } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDate, formatDateTime, statusBadgeClass } from '@/utils/format'
import type { FinancialSummary, Payment, Reservation } from '@/types'

const route = useRoute()
const auth = useAuth()
const id = Number(route.params.id)
const canManage = auth.hasRole('agent', 'gerant')
const canCash = auth.hasRole('caisse', 'gerant')
const canWarehouse = auth.hasRole('magasinier', 'gerant')

const res = ref<Reservation | null>(null)
const fin = ref<FinancialSummary | null>(null)
const payments = ref<Payment[]>([])
const quotes = ref<any[]>([])
const sig = ref<any>(null)
const loading = ref(true)
const error = ref('')
const notice = ref('')

const ficheUrl = computed(() =>
  sig.value?.token ? `${window.location.origin}/fiche/${sig.value.token}` : '',
)

async function loadAll() {
  loading.value = true
  try {
    const [r, p] = await Promise.all([
      api.get(`/reservations/${id}/`),
      api.get('/payments/', { params: { reservation: id, page_size: 100 } }),
    ])
    res.value = r.data
    payments.value = p.data.results
    try {
      fin.value = (await api.get(`/reservations/${id}/financials/`)).data
    } catch { /* non-finance role */ }
    if (auth.hasRole('agent', 'caisse', 'gerant')) {
      quotes.value = (await api.get('/quotes/', { params: { reservation: id } })).data.results
    }
    if (canManage) {
      try {
        const s = (await api.get(`/reservations/${id}/signature/`)).data
        sig.value = s && s.status && s.status !== 'none' ? s : null
      } catch { sig.value = null }
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(loadAll)

async function transition(action: string, body: any = {}) {
  error.value = ''
  notice.value = ''
  try {
    await api.post(`/reservations/${id}/${action}/`, body)
    notice.value = 'Opération effectuée.'
    await loadAll()
  } catch (e) {
    error.value = errorMessage(e)
  }
}

// ---- Paiement ----
const showPay = ref(false)
const savingPay = ref(false)
const payErr = ref('')
const pay = reactive({ kind: 'deposit', method: 'cash', amount: 0, reference: '' })
function openPay(kind: string, amount = 0) {
  pay.kind = kind; pay.method = 'cash'; pay.amount = amount; pay.reference = ''
  payErr.value = ''; showPay.value = true
}
async function savePay() {
  savingPay.value = true; payErr.value = ''
  try {
    await api.post('/payments/', { reservation: id, ...pay })
    showPay.value = false
    await loadAll()
  } catch (e) {
    payErr.value = errorMessage(e)
  } finally {
    savingPay.value = false
  }
}

// ---- Devis ----
async function generateQuote() {
  await api.post('/quotes/', { reservation: id }).then(loadAll).catch((e) => (error.value = errorMessage(e)))
}
async function acceptQuote(qid: number) {
  error.value = ''
  try {
    await api.post(`/quotes/${qid}/accept/`)
    notice.value = 'Devis accepté, réservation confirmée.'
    await loadAll()
  } catch (e) {
    error.value = errorMessage(e)
  }
}

// ---- Logistique ----
async function generateDeparture() {
  try {
    const { data } = await api.post('/departure-notes/generate/', { reservation: id })
    notice.value = `Bon de sortie ${data.number} généré.`
  } catch (e) { error.value = errorMessage(e) }
}
async function generateReturn() {
  try {
    const { data } = await api.post('/return-notes/generate/', { reservation: id })
    notice.value = `Fiche de retour ${data.number} générée.`
  } catch (e) { error.value = errorMessage(e) }
}

// ---- Fiche à signer ----
async function generateLink() {
  error.value = ''; notice.value = ''
  try {
    const { data } = await api.post(`/reservations/${id}/signature/`)
    sig.value = data
    notice.value = 'Lien de signature généré. Envoyez-le au client.'
  } catch (e) { error.value = errorMessage(e) }
}
async function copyLink() {
  try {
    await navigator.clipboard.writeText(ficheUrl.value)
    notice.value = 'Lien copié dans le presse-papiers.'
  } catch { notice.value = ficheUrl.value }
}
function waShare() {
  const msg = `Bonjour, merci de remplir et signer votre fiche de réservation ${res.value?.code} : ${ficheUrl.value}`
  window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, '_blank')
}

const PAY_KINDS = [
  ['deposit', 'Acompte'], ['balance', 'Solde location'], ['fee', 'Frais supplémentaires'],
  ['penalty', 'Pénalité'], ['caution_in', 'Caution encaissée'],
  ['caution_refund', 'Caution restituée'], ['caution_retained', 'Caution retenue'], ['refund', 'Remboursement'],
]
</script>

<template>
  <RouterLink to="/reservations" class="muted">← Réservations</RouterLink>
  <div v-if="loading" class="empty mt-2"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error && !res" class="alert alert-danger mt-2">{{ error }}</div>

  <template v-else-if="res">
    <div class="row mb-2 mt-1">
      <h1 style="margin:0">{{ res.code }}</h1>
      <span class="badge" :class="statusBadgeClass(res.status)">{{ res.status_display }}</span>
      <span class="badge badge-muted">{{ res.logistics_status_display }}</span>
      <div class="spacer"></div>
      <div v-if="canManage" class="row">
        <button v-if="res.status !== 'confirmed'" class="btn btn-ghost btn-sm" @click="transition('quote')">Passer en devis</button>
        <button v-if="res.status !== 'option' && res.status !== 'confirmed'" class="btn btn-ghost btn-sm" @click="transition('option')">Mettre en option</button>
        <button v-if="res.status !== 'confirmed'" class="btn btn-sm" @click="transition('confirm')">Confirmer</button>
        <button v-if="res.status !== 'cancelled' && res.status !== 'closed'" class="btn btn-danger btn-sm" @click="transition('cancel', { reason: 'Annulation manuelle' })">Annuler</button>
      </div>
    </div>

    <div class="alert alert-success" v-if="notice">{{ notice }}</div>
    <div class="alert alert-danger" v-if="error">{{ error }}</div>

    <div class="grid grid-2">
      <!-- Dossier -->
      <div>
        <div class="card mb-2">
          <div class="card-header"><h3 style="margin:0">Client & événement</h3></div>
          <div class="card-pad">
            <p><strong>{{ res.client_name }}</strong></p>
            <template v-if="res.event">
              <p class="muted">{{ res.event.nature_display }} · {{ formatDate(res.event.date) }} · {{ res.event.guest_count }} invités</p>
              <p>{{ res.event.address || '—' }}</p>
              <p class="muted">Immobilisation : {{ formatDateTime(res.start) }} → {{ formatDateTime(res.end) }}</p>
            </template>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 style="margin:0">Lignes</h3></div>
          <table class="table">
            <thead><tr><th>Désignation</th><th>Qté</th><th class="text-right">PU</th><th class="text-right">Total</th></tr></thead>
            <tbody>
              <tr v-for="l in res.lines" :key="l.id">
                <td>{{ l.label }} <span v-if="l.is_pack" class="badge badge-muted">pack</span></td>
                <td>{{ l.quantity }}</td>
                <td class="text-right nowrap">{{ fcfa(l.unit_price) }}</td>
                <td class="text-right nowrap">{{ fcfa(l.line_total) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Finances -->
      <div>
        <div class="card mb-2" v-if="fin">
          <div class="card-header"><h3 style="margin:0">Finances</h3></div>
          <div class="card-pad">
            <div class="fin-row"><span>Total location</span><strong>{{ fcfa(fin.total_location) }}</strong></div>
            <div class="fin-row"><span>Acompte (30 %)</span><span>{{ fcfa(fin.deposit_amount) }}</span></div>
            <div class="fin-row"><span>Solde location</span><span>{{ fcfa(fin.balance_amount) }}</span></div>
            <div class="fin-row"><span>Caution (2,5×)</span><span>{{ fcfa(fin.caution_amount) }}</span></div>
            <div class="fin-row total"><span>À la prise en charge (solde + caution)</span><strong>{{ fcfa(fin.pickup_total) }}</strong></div>
            <hr style="border:none;border-top:1px solid var(--line);margin:12px 0" />
            <div class="fin-row"><span>Encaissé (hors caution)</span><span>{{ fcfa(fin.revenue_collected) }}</span></div>
            <div class="fin-row"><span>Reste dû</span><strong :class="{ 'text-danger': fin.balance_due > 0 }">{{ fcfa(fin.balance_due) }}</strong></div>
            <div class="fin-row"><span>Caution détenue</span><span>{{ fcfa(fin.caution.held) }}</span></div>
          </div>
        </div>

        <div class="card mb-2" v-if="canCash">
          <div class="card-header"><h3 style="margin:0">Encaissements</h3>
            <button class="btn btn-sm" @click="openPay('deposit', fin?.deposit_amount || 0)">+ Paiement</button></div>
          <table class="table" v-if="payments.length">
            <thead><tr><th>Reçu</th><th>Type</th><th>Mode</th><th class="text-right">Montant</th></tr></thead>
            <tbody>
              <tr v-for="p in payments" :key="p.id">
                <td>{{ p.receipt_number }}<span v-if="p.is_reversal" class="badge badge-danger" style="margin-left:4px">annul.</span></td>
                <td>{{ p.kind_display }}</td>
                <td class="muted">{{ p.method_display }}</td>
                <td class="text-right nowrap">{{ p.is_reversal ? '−' : '' }}{{ fcfa(p.amount) }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else class="empty">Aucun encaissement.</div>
          <div class="card-pad row row-wrap" v-if="fin">
            <button class="btn btn-ghost btn-sm" @click="openPay('balance', fin.balance_amount)">Solde</button>
            <button class="btn btn-ghost btn-sm" @click="openPay('caution_in', fin.caution_amount)">Caution</button>
            <button class="btn btn-ghost btn-sm" @click="openPay('caution_refund', fin.caution.held)">Restituer caution</button>
          </div>
        </div>

        <div class="card mb-2" v-if="canManage">
          <div class="card-header"><h3 style="margin:0">Devis</h3>
            <button class="btn btn-sm" @click="generateQuote">Générer un devis</button></div>
          <table class="table" v-if="quotes.length">
            <thead><tr><th>Numéro</th><th>Statut</th><th class="text-right">Total</th><th></th></tr></thead>
            <tbody>
              <tr v-for="q in quotes" :key="q.id">
                <td>{{ q.number }}</td><td>{{ q.status_display }}</td>
                <td class="text-right nowrap">{{ fcfa(q.total_location) }}</td>
                <td class="text-right"><button v-if="q.status !== 'accepted'" class="btn btn-sm" @click="acceptQuote(q.id)">Accepter</button></td>
              </tr>
            </tbody>
          </table>
          <div v-else class="empty">Aucun devis.</div>
        </div>

        <div class="card mb-2" v-if="canManage">
          <div class="card-header"><h3 style="margin:0">Fiche à signer (client)</h3>
            <span v-if="sig" class="badge" :class="sig.status === 'signed' ? 'badge-success' : 'badge-warn'">
              {{ sig.status === 'signed' ? 'Signée' : 'En attente' }}</span>
          </div>
          <div class="card-pad">
            <template v-if="!sig">
              <p class="muted" style="margin:0 0 12px">Générez un lien à envoyer au client : il remplit ses informations et signe en ligne (au doigt sur mobile).</p>
              <button class="btn" @click="generateLink">Générer le lien de signature</button>
            </template>
            <template v-else>
              <div class="field" style="margin-bottom:10px">
                <label>Lien à envoyer au client</label>
                <input :value="ficheUrl" readonly @focus="($event.target as HTMLInputElement).select()" />
              </div>
              <div class="row row-wrap">
                <button class="btn btn-sm" @click="copyLink">Copier le lien</button>
                <button class="btn btn-ghost btn-sm" @click="waShare">Partager via WhatsApp</button>
                <a class="btn btn-ghost btn-sm" :href="ficheUrl" target="_blank" rel="noopener">Ouvrir</a>
              </div>
              <template v-if="sig.status === 'signed'">
                <hr style="border:none;border-top:1px solid var(--line);margin:12px 0" />
                <p style="margin:0 0 8px">Signée par <strong>{{ sig.signer_name }}</strong> le {{ formatDateTime(sig.signed_at) }}</p>
                <img v-if="sig.signature_url" :src="sig.signature_url" alt="Signature"
                     style="max-width:100%;border:1px solid var(--line);border-radius:7px;background:#fff" />
              </template>
            </template>
          </div>
        </div>

        <div class="card" v-if="canWarehouse">
          <div class="card-header"><h3 style="margin:0">Logistique</h3></div>
          <div class="card-pad row row-wrap">
            <button class="btn btn-ghost btn-sm" @click="generateDeparture">Générer bon de sortie</button>
            <button class="btn btn-ghost btn-sm" @click="generateReturn">Générer fiche de retour</button>
            <RouterLink to="/logistique" class="btn btn-ghost btn-sm">Voir la logistique →</RouterLink>
          </div>
        </div>
      </div>
    </div>
  </template>

  <ModalDialog v-if="showPay" title="Enregistrer un paiement" @close="showPay = false">
    <div class="alert alert-danger" v-if="payErr">{{ payErr }}</div>
    <div class="field"><label>Type</label>
      <select v-model="pay.kind"><option v-for="[v, l] in PAY_KINDS" :key="v" :value="v">{{ l }}</option></select>
    </div>
    <div class="grid grid-2">
      <div class="field"><label>Mode</label>
        <select v-model="pay.method">
          <option value="cash">Espèces</option><option value="transfer">Virement</option>
          <option value="mobile_money">Mobile Money</option><option value="other">Autre</option>
        </select>
      </div>
      <div class="field"><label>Montant (FCFA)</label><input type="number" v-model.number="pay.amount" /></div>
    </div>
    <div class="field"><label>Référence</label><input v-model="pay.reference" placeholder="Réf. Mobile Money, virement…" /></div>
    <template #footer>
      <button class="btn btn-ghost" @click="showPay = false">Annuler</button>
      <button class="btn" :disabled="savingPay" @click="savePay">
        <span v-if="savingPay" class="spin"></span><span v-else>Enregistrer</span>
      </button>
    </template>
  </ModalDialog>
</template>

<style scoped>
.fin-row { display: flex; justify-content: space-between; padding: 5px 0; font-size: 0.92rem; }
.fin-row.total { border-top: 1px solid var(--line); margin-top: 6px; padding-top: 10px; }
.text-danger { color: var(--danger); }
</style>
