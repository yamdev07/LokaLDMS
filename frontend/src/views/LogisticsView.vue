<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'
import { useAuth } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'
import type { Paginated, Reservation } from '@/types'

const auth = useAuth()
const canWarehouse = auth.hasRole('magasinier', 'gerant')
const isGerant = auth.hasRole('gerant')

const tab = ref<'missions' | 'sorties' | 'retours' | 'incidents'>('sorties')
const error = ref('')
const notice = ref('')

const missions = ref<any[]>([])
const departures = ref<any[]>([])
const returns = ref<any[]>([])
const incidents = ref<any[]>([])
const reservations = ref<Reservation[]>([])

async function loadAll() {
  error.value = ''
  try {
    const [m, d, r, i, res] = await Promise.all([
      api.get('/missions/', { params: { page_size: 100 } }),
      api.get('/departure-notes/', { params: { page_size: 100 } }),
      api.get('/return-notes/', { params: { page_size: 100 } }),
      api.get('/incidents/', { params: { page_size: 100 } }),
      api.get<Paginated<Reservation>>('/reservations/', { params: { page_size: 200 } }),
    ])
    missions.value = m.data.results
    departures.value = d.data.results
    returns.value = r.data.results
    incidents.value = i.data.results
    reservations.value = res.data.results
  } catch (e) {
    error.value = errorMessage(e)
  }
}
onMounted(loadAll)

function flash(msg: string) { notice.value = msg; setTimeout(() => (notice.value = ''), 4000) }

// ---- Sorties ----
const depReservation = ref(0)
async function generateDeparture() {
  if (!depReservation.value) return
  try {
    const { data } = await api.post('/departure-notes/generate/', { reservation: depReservation.value })
    flash(`Bon de sortie ${data.number} généré.`)
    await loadAll()
  } catch (e) { error.value = errorMessage(e) }
}
async function validateDeparture(note: any, allowUnpaid: boolean) {
  try {
    await api.post(`/departure-notes/${note.id}/validate_note/`, { allow_unpaid: allowUnpaid })
    flash(`Sortie ${note.number} validée.`)
    await loadAll()
  } catch (e) { error.value = errorMessage(e) }
}

// ---- Retours ----
const retReservation = ref(0)
async function generateReturn() {
  if (!retReservation.value) return
  try {
    const { data } = await api.post('/return-notes/generate/', { reservation: retReservation.value })
    flash(`Fiche de retour ${data.number} générée.`)
    await loadAll()
  } catch (e) { error.value = errorMessage(e) }
}

const editNote = ref<any | null>(null)
const savingRet = ref(false)
const retErr = ref('')
function openReturn(note: any) {
  editNote.value = JSON.parse(JSON.stringify(note))
  retErr.value = ''
}
async function saveReturn() {
  savingRet.value = true; retErr.value = ''
  try {
    await api.patch(`/return-notes/${editNote.value.id}/`, {
      reservation: editNote.value.reservation,
      lines: editNote.value.lines.map((l: any) => ({
        article: l.article, quantity_expected: l.quantity_expected,
        quantity_returned: l.quantity_returned, quantity_damaged: l.quantity_damaged,
        quantity_lost: l.quantity_lost, notes: l.notes || '',
      })),
    })
    flash('Fiche de retour enregistrée.')
    editNote.value = null
    await loadAll()
  } catch (e) { retErr.value = errorMessage(e) } finally { savingRet.value = false }
}
async function validateReturn(note: any) {
  try {
    await api.post(`/return-notes/${note.id}/validate_note/`)
    flash(`Retour ${note.number} validé.`)
    editNote.value = null
    await loadAll()
  } catch (e) { retErr.value = error.value = errorMessage(e) }
}

// ---- Missions ----
async function completeMission(m: any) {
  try { await api.post(`/missions/${m.id}/complete/`); await loadAll() }
  catch (e) { error.value = errorMessage(e) }
}

// ---- Incidents ----
const showIncident = ref(false)
const inc = reactive({ reservation: 0, type: 'damage', description: '' })
async function createIncident() {
  try {
    await api.post('/incidents/', { ...inc })
    showIncident.value = false
    await loadAll()
  } catch (e) { error.value = errorMessage(e) }
}
async function decideIncident(i: any) {
  const decision = prompt('Décision du gérant :', i.decision || '')
  if (decision === null) return
  try {
    await api.post(`/incidents/${i.id}/decide/`, { decision, status: 'resolved' })
    await loadAll()
  } catch (e) { error.value = errorMessage(e) }
}

const outReservations = () => reservations.value.filter((r) => r.status === 'confirmed')
</script>

<template>
  <h1>Logistique et inventaire</h1>
  <div class="alert alert-success" v-if="notice">{{ notice }}</div>
  <div class="alert alert-danger" v-if="error">{{ error }}</div>

  <div class="tabs mb-2">
    <button class="tab" :class="{ on: tab === 'sorties' }" @click="tab = 'sorties'">Sorties</button>
    <button class="tab" :class="{ on: tab === 'retours' }" @click="tab = 'retours'">Retours</button>
    <button class="tab" :class="{ on: tab === 'missions' }" @click="tab = 'missions'">Missions</button>
    <button class="tab" :class="{ on: tab === 'incidents' }" @click="tab = 'incidents'">Incidents</button>
  </div>

  <!-- SORTIES -->
  <div v-if="tab === 'sorties'">
    <div class="card card-pad mb-2 row row-wrap" v-if="canWarehouse">
      <select v-model.number="depReservation" style="max-width:320px">
        <option :value="0" disabled>— Réservation confirmée —</option>
        <option v-for="r in outReservations()" :key="r.id" :value="r.id">{{ r.code }} · {{ r.client_name }}</option>
      </select>
      <button class="btn" @click="generateDeparture">Générer un bon de sortie</button>
    </div>
    <div class="card">
      <table class="table">
        <thead><tr><th>Numéro</th><th>Réservation</th><th>Statut</th><th>Créé</th><th v-if="canWarehouse"></th></tr></thead>
        <tbody>
          <tr v-for="n in departures" :key="n.id">
            <td>{{ n.number }}</td><td>{{ n.reservation_code }}</td>
            <td><span class="badge" :class="n.validated ? 'badge-success' : 'badge-warn'">{{ n.validated ? 'Validé' : 'À valider' }}</span></td>
            <td class="muted nowrap">{{ formatDateTime(n.created_at) }}</td>
            <td v-if="canWarehouse" class="text-right">
              <button v-if="!n.validated" class="btn btn-sm" @click="validateDeparture(n, false)">Valider la sortie</button>
              <button v-if="!n.validated" class="btn btn-ghost btn-sm" @click="validateDeparture(n, true)" title="Sortie malgré solde impayé">Forcer</button>
            </td>
          </tr>
          <tr v-if="!departures.length"><td colspan="5" class="empty">Aucun bon de sortie.</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- RETOURS -->
  <div v-else-if="tab === 'retours'">
    <div class="card card-pad mb-2 row row-wrap" v-if="canWarehouse">
      <select v-model.number="retReservation" style="max-width:320px">
        <option :value="0" disabled>— Réservation —</option>
        <option v-for="r in outReservations()" :key="r.id" :value="r.id">{{ r.code }} · {{ r.client_name }}</option>
      </select>
      <button class="btn" @click="generateReturn">Générer une fiche de retour</button>
    </div>
    <div class="card">
      <table class="table">
        <thead><tr><th>Numéro</th><th>Réservation</th><th>Statut</th><th v-if="canWarehouse"></th></tr></thead>
        <tbody>
          <tr v-for="n in returns" :key="n.id">
            <td>{{ n.number }}</td><td>{{ n.reservation_code }}</td>
            <td><span class="badge" :class="n.validated ? 'badge-success' : 'badge-warn'">{{ n.validated ? 'Validée' : 'À saisir' }}</span></td>
            <td v-if="canWarehouse" class="text-right">
              <button v-if="!n.validated" class="btn btn-ghost btn-sm" @click="openReturn(n)">Saisir le retour</button>
            </td>
          </tr>
          <tr v-if="!returns.length"><td colspan="4" class="empty">Aucune fiche de retour.</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- MISSIONS -->
  <div v-else-if="tab === 'missions'">
    <div class="card">
      <table class="table">
        <thead><tr><th>Réservation</th><th>Type</th><th>Statut</th><th>Créneau</th><th></th></tr></thead>
        <tbody>
          <tr v-for="m in missions" :key="m.id">
            <td>{{ m.reservation_code }}</td><td>{{ m.type_display }}</td>
            <td><span class="badge badge-muted">{{ m.status_display }}</span></td>
            <td class="muted nowrap">{{ formatDateTime(m.scheduled_at) }}</td>
            <td class="text-right"><button v-if="m.status !== 'done'" class="btn btn-ghost btn-sm" @click="completeMission(m)">Marquer effectuée</button></td>
          </tr>
          <tr v-if="!missions.length"><td colspan="5" class="empty">Aucune mission.</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- INCIDENTS -->
  <div v-else>
    <div class="row mb-2"><div class="spacer"></div><button class="btn" @click="showIncident = true">+ Incident</button></div>
    <div class="card">
      <table class="table">
        <thead><tr><th>Réservation</th><th>Type</th><th>Statut</th><th>Description</th><th v-if="isGerant"></th></tr></thead>
        <tbody>
          <tr v-for="i in incidents" :key="i.id">
            <td>{{ i.reservation_code }}</td><td>{{ i.type_display }}</td>
            <td><span class="badge badge-muted">{{ i.status_display }}</span></td>
            <td class="muted">{{ i.description }}</td>
            <td v-if="isGerant" class="text-right"><button v-if="i.status !== 'resolved'" class="btn btn-ghost btn-sm" @click="decideIncident(i)">Décider</button></td>
          </tr>
          <tr v-if="!incidents.length"><td colspan="5" class="empty">Aucun incident.</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <!-- Modal saisie retour -->
  <ModalDialog v-if="editNote" :title="`Retour ${editNote.number}`" wide @close="editNote = null">
    <div class="alert alert-danger" v-if="retErr">{{ retErr }}</div>
    <table class="table">
      <thead><tr><th>Article</th><th>Attendu</th><th>Conforme</th><th>Endommagé</th><th>Perdu</th></tr></thead>
      <tbody>
        <tr v-for="l in editNote.lines" :key="l.id">
          <td>{{ l.article_name }}</td>
          <td class="muted">{{ l.quantity_expected }}</td>
          <td><input type="number" min="0" v-model.number="l.quantity_returned" style="padding:4px;width:80px" /></td>
          <td><input type="number" min="0" v-model.number="l.quantity_damaged" style="padding:4px;width:80px" /></td>
          <td><input type="number" min="0" v-model.number="l.quantity_lost" style="padding:4px;width:80px" /></td>
        </tr>
      </tbody>
    </table>
    <p class="muted" style="font-size:0.8rem">La casse et la perte sont facturées au prix de remplacement à la validation.</p>
    <template #footer>
      <button class="btn btn-ghost" @click="editNote = null">Fermer</button>
      <button class="btn btn-ghost" :disabled="savingRet" @click="saveReturn">Enregistrer</button>
      <button class="btn" @click="validateReturn(editNote)">Valider le retour</button>
    </template>
  </ModalDialog>

  <ModalDialog v-if="showIncident" title="Nouvel incident" @close="showIncident = false">
    <div class="field"><label>Réservation</label>
      <select v-model.number="inc.reservation">
        <option :value="0" disabled>— Choisir —</option>
        <option v-for="r in reservations" :key="r.id" :value="r.id">{{ r.code }} · {{ r.client_name }}</option>
      </select>
    </div>
    <div class="field"><label>Type</label>
      <select v-model="inc.type">
        <option value="delivery_failed">Livraison impossible</option><option value="loss">Perte</option>
        <option value="damage">Casse / dommage</option><option value="late">Retard</option>
        <option value="dispute">Contestation</option><option value="other">Autre</option>
      </select>
    </div>
    <div class="field"><label>Description</label><textarea v-model="inc.description" rows="3"></textarea></div>
    <template #footer>
      <button class="btn btn-ghost" @click="showIncident = false">Annuler</button>
      <button class="btn" :disabled="!inc.reservation || !inc.description" @click="createIncident">Créer</button>
    </template>
  </ModalDialog>
</template>

<style scoped>
.tabs { display: flex; gap: 6px; border-bottom: 1px solid var(--line); }
.tab {
  padding: 10px 18px; border: none; background: none; cursor: pointer;
  color: var(--muted); font-weight: 600; font-size: 0.92rem; border-bottom: 2px solid transparent; width: auto;
}
.tab.on { color: var(--navy); border-bottom-color: var(--gold); }
</style>
