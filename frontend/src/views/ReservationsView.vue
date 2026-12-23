<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import api, { errorMessage } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'
import AppIcon from '@/components/AppIcon.vue'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDate, formatDateTime, statusBadgeClass, toInputDateTime } from '@/utils/format'
import type { Article, Client, Pack, Paginated, Reservation } from '@/types'

const auth = useAuth()
const router = useRouter()
const canManage = auth.hasRole('agent', 'gerant')
const canSeeMoney = auth.hasRole('agent', 'caisse', 'gerant')

const reservations = ref<Reservation[]>([])
const loading = ref(true)
const error = ref('')
const statusFilter = ref('')
const search = ref('')

const STATUSES = [
  ['draft', 'Demande'], ['quote', 'Devis'], ['option', 'En option'],
  ['confirmed', 'Confirmée'], ['cancelled', 'Annulée'], ['closed', 'Clôturée'],
]

// ---- Calendrier ----
const MONTHS = ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
const WEEKDAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim']
const today = new Date(); today.setHours(0, 0, 0, 0)
const viewYear = ref(today.getFullYear())
const viewMonth = ref(today.getMonth())
function prevMonth() {
  if (viewMonth.value === 0) { viewMonth.value = 11; viewYear.value-- } else viewMonth.value--
}
function nextMonth() {
  if (viewMonth.value === 11) { viewMonth.value = 0; viewYear.value++ } else viewMonth.value++
}
function ymd(d: Date) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const dayStatus = computed(() => {
  const map: Record<string, 'reserved' | 'pending'> = {}
  for (const r of reservations.value) {
    const s = new Date(r.start); const e = new Date(r.end)
    if (Number.isNaN(s.getTime()) || Number.isNaN(e.getTime())) continue
    const committing = ['confirmed', 'option'].includes(r.status)
    const pending = ['draft', 'quote'].includes(r.status)
    if (!committing && !pending) continue
    const cur = new Date(s); cur.setHours(0, 0, 0, 0)
    const end = new Date(e); end.setHours(0, 0, 0, 0)
    let guard = 0
    while (cur <= end && guard < 400) {
      const k = ymd(cur)
      if (committing) map[k] = 'reserved'
      else if (map[k] !== 'reserved') map[k] = 'pending'
      cur.setDate(cur.getDate() + 1); guard++
    }
  }
  return map
})
const calendarCells = computed(() => {
  const first = new Date(viewYear.value, viewMonth.value, 1)
  const startOffset = (first.getDay() + 6) % 7
  const gridStart = new Date(first); gridStart.setDate(1 - startOffset)
  const cells: { date: Date; inMonth: boolean; key: string }[] = []
  for (let i = 0; i < 42; i++) {
    const d = new Date(gridStart); d.setDate(gridStart.getDate() + i)
    cells.push({ date: d, inMonth: d.getMonth() === viewMonth.value, key: ymd(d) })
  }
  return cells
})
const isToday = (d: Date) => ymd(d) === ymd(today)

const upcoming = computed(() =>
  reservations.value
    .filter((r) => new Date(r.start) >= today && !['cancelled', 'refused', 'expired'].includes(r.status))
    .sort((a, b) => +new Date(a.start) - +new Date(b.start))
    .slice(0, 6),
)

// ---- Création ----
const showModal = ref(false)
const saving = ref(false)
const formError = ref('')
const clients = ref<Client[]>([])
const articles = ref<Article[]>([])
const packs = ref<Pack[]>([])
const availability = ref<{ ok: boolean; shortages: any[] } | null>(null)

interface LineDraft { kind: 'article' | 'pack'; id: number; quantity: number }
const form = reactive({
  client: 0,
  start: '',
  end: '',
  nature: 'mariage',
  date: '',
  address: '',
  guest_count: 0,
  delivery_at: '',
  pickup_at: '',
  delivery_included: false,
  install_included: false,
  cleaning_included: false,
  insurance_required: false,
  notes: '',
  lines: [] as LineDraft[],
})

async function load() {
  loading.value = true
  try {
    const { data } = await api.get<Paginated<Reservation>>('/reservations/', {
      params: { status: statusFilter.value || undefined, search: search.value || undefined, page_size: 100 },
    })
    reservations.value = data.results
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function openNew() {
  Object.assign(form, {
    client: 0, start: '', end: '', nature: 'mariage', date: '', address: '', guest_count: 0,
    delivery_at: '', pickup_at: '', delivery_included: false, install_included: false,
    cleaning_included: false, insurance_required: false, notes: '', lines: [],
  })
  formError.value = ''
  availability.value = null
  showModal.value = true
  if (!clients.value.length) {
    const [c, a, p] = await Promise.all([
      api.get<Paginated<Client>>('/clients/', { params: { page_size: 200 } }),
      api.get<Paginated<Article>>('/articles/', { params: { page_size: 200 } }),
      api.get<Paginated<Pack>>('/packs/', { params: { page_size: 200 } }),
    ])
    clients.value = c.data.results
    articles.value = a.data.results
    packs.value = p.data.results
  }
}

function addLine() {
  form.lines.push({ kind: 'article', id: articles.value[0]?.id ?? 0, quantity: 1 })
}
function removeLine(i: number) {
  form.lines.splice(i, 1)
}
function lineUnitPrice(l: LineDraft): number {
  if (l.kind === 'article') return articles.value.find((a) => a.id === l.id)?.current_price ?? 0
  return packs.value.find((p) => p.id === l.id)?.price_ttc ?? 0
}
const total = computed(() => form.lines.reduce((s, l) => s + lineUnitPrice(l) * l.quantity, 0))

function payloadItems() {
  return form.lines.map((l) => ({
    article: l.kind === 'article' ? l.id : null,
    pack: l.kind === 'pack' ? l.id : null,
    quantity: l.quantity,
  }))
}

async function checkAvailability() {
  availability.value = null
  if (!form.start || !form.end) {
    formError.value = 'Renseignez la période d’immobilisation.'
    return
  }
  try {
    const { data } = await api.post('/reservations/availability/', {
      start: new Date(form.start).toISOString(),
      end: new Date(form.end).toISOString(),
      items: payloadItems(),
    })
    availability.value = data
  } catch (e) {
    formError.value = errorMessage(e)
  }
}

async function save() {
  saving.value = true
  formError.value = ''
  try {
    const payload = {
      client: form.client,
      start: new Date(form.start).toISOString(),
      end: new Date(form.end).toISOString(),
      notes: form.notes,
      event: {
        nature: form.nature, date: form.date, address: form.address,
        guest_count: form.guest_count, onsite_contact: '', onsite_phone: '',
        delivery_at: form.delivery_at ? new Date(form.delivery_at).toISOString() : null,
        pickup_at: form.pickup_at ? new Date(form.pickup_at).toISOString() : null,
        delivery_included: form.delivery_included, install_included: form.install_included,
        cleaning_included: form.cleaning_included, insurance_required: form.insurance_required,
        notes: '',
      },
      lines: payloadItems(),
    }
    const { data } = await api.post('/reservations/', payload)
    showModal.value = false
    router.push(`/reservations/${data.id}`)
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}

function onStartChange() {
  if (form.start && !form.end) {
    const d = new Date(form.start)
    d.setHours(d.getHours() + 48)
    form.end = toInputDateTime(d)
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h1>Réservations</h1>
      <div class="sub">Gérez vos réservations et événements</div>
    </div>
    <button v-if="canManage" class="btn btn-gold" @click="openNew">
      <AppIcon name="plus" :size="17" /> Nouvelle réservation
    </button>
  </div>

  <!-- Calendrier + à venir -->
  <div class="resa-top mb-2">
    <div class="card card-pad">
      <div class="cal-head">
        <button class="icon-nav" @click="prevMonth" aria-label="Mois précédent"><AppIcon name="chevron-left" :size="18" /></button>
        <strong>{{ MONTHS[viewMonth] }} {{ viewYear }}</strong>
        <button class="icon-nav" @click="nextMonth" aria-label="Mois suivant"><AppIcon name="chevron-right" :size="18" /></button>
      </div>
      <div class="cal-grid">
        <div v-for="w in WEEKDAYS" :key="w" class="cal-wd">{{ w }}</div>
        <div
          v-for="c in calendarCells"
          :key="c.key"
          class="cal-day"
          :class="[dayStatus[c.key], { out: !c.inMonth, today: isToday(c.date) }]"
        >{{ c.date.getDate() }}</div>
      </div>
      <div class="legend-row">
        <span class="lg"><i class="d reserved"></i>Réservé</span>
        <span class="lg"><i class="d pending"></i>En attente</span>
        <span class="lg"><i class="d free"></i>Disponible</span>
      </div>
    </div>

    <div class="card card-pad">
      <h3 style="margin:0 0 6px">Événements à venir</h3>
      <div v-if="loading" class="empty"><span class="spin"></span></div>
      <div v-else-if="!upcoming.length" class="empty">Aucun événement à venir.</div>
      <template v-else>
        <div
          v-for="r in upcoming"
          :key="r.id"
          class="ev-row"
          style="cursor:pointer"
          @click="router.push(`/reservations/${r.id}`)"
        >
          <div class="ev-thumb media-1"><AppIcon name="calendar" :size="22" /></div>
          <div class="ev-main">
            <div class="ev-title">{{ r.client_name }}</div>
            <div class="ev-meta"><AppIcon name="clock" :size="13" /> {{ formatDate(r.start) }}</div>
            <div class="ev-meta" v-if="r.event?.address"><AppIcon name="pin" :size="13" /> {{ r.event.address }}</div>
          </div>
          <span class="badge" :class="statusBadgeClass(r.status)">{{ r.status_display }}</span>
        </div>
      </template>
    </div>
  </div>

  <!-- Filtres + liste -->
  <div class="card card-pad mb-2 row row-wrap">
    <input v-model="search" placeholder="Rechercher (code, client)…" style="max-width:300px" @keyup.enter="load" />
    <select v-model="statusFilter" style="max-width:200px" @change="load">
      <option value="">Tous les statuts</option>
      <option v-for="[v, l] in STATUSES" :key="v" :value="v">{{ l }}</option>
    </select>
    <button class="btn btn-ghost" @click="load">Filtrer</button>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else class="card">
    <table class="table">
      <thead>
        <tr><th>Code</th><th>Client</th><th>Statut</th><th>Logistique</th><th>Période</th>
          <th v-if="canSeeMoney" class="text-right">Total</th></tr>
      </thead>
      <tbody>
        <tr v-for="r in reservations" :key="r.id" style="cursor:pointer" @click="router.push(`/reservations/${r.id}`)">
          <td><strong>{{ r.code }}</strong></td>
          <td>{{ r.client_name }}</td>
          <td><span class="badge" :class="statusBadgeClass(r.status)">{{ r.status_display }}</span></td>
          <td><span class="badge badge-muted">{{ r.logistics_status_display }}</span></td>
          <td class="nowrap muted">{{ formatDateTime(r.start) }}</td>
          <td v-if="canSeeMoney" class="text-right">{{ fcfa(r.total_location) }}</td>
        </tr>
        <tr v-if="!reservations.length"><td :colspan="canSeeMoney ? 6 : 5" class="empty">Aucune réservation.</td></tr>
      </tbody>
    </table>
  </div>

  <ModalDialog v-if="showModal" title="Nouvelle réservation" wide @close="showModal = false">
    <div class="alert alert-danger" v-if="formError">{{ formError }}</div>

    <h3>Client et période</h3>
    <div class="grid grid-3">
      <div class="field"><label>Client</label>
        <select v-model.number="form.client">
          <option :value="0" disabled>— Choisir —</option>
          <option v-for="c in clients" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
      </div>
      <div class="field"><label>Début d'immobilisation</label>
        <input type="datetime-local" v-model="form.start" @change="onStartChange" /></div>
      <div class="field"><label>Fin d'immobilisation</label>
        <input type="datetime-local" v-model="form.end" /></div>
    </div>

    <h3 class="mt-2">Événement</h3>
    <div class="grid grid-3">
      <div class="field"><label>Nature</label>
        <select v-model="form.nature">
          <option value="mariage">Mariage</option><option value="soiree">Soirée</option>
          <option value="salon">Salon</option><option value="seminaire">Séminaire</option>
          <option value="reception">Réception</option><option value="autre">Autre</option>
        </select>
      </div>
      <div class="field"><label>Date</label><input type="date" v-model="form.date" /></div>
      <div class="field"><label>Nombre d'invités</label><input type="number" v-model.number="form.guest_count" /></div>
    </div>
    <div class="field"><label>Adresse</label><input v-model="form.address" /></div>
    <div class="grid grid-2">
      <div class="field"><label>Livraison prévue</label><input type="datetime-local" v-model="form.delivery_at" /></div>
      <div class="field"><label>Reprise prévue</label><input type="datetime-local" v-model="form.pickup_at" /></div>
    </div>
    <div class="row row-wrap mb-2">
      <label class="field-inline" style="margin:0"><input type="checkbox" v-model="form.delivery_included" /> Livraison incluse</label>
      <label class="field-inline" style="margin:0"><input type="checkbox" v-model="form.install_included" /> Installation incluse</label>
      <label class="field-inline" style="margin:0"><input type="checkbox" v-model="form.cleaning_included" /> Nettoyage inclus</label>
      <label class="field-inline" style="margin:0"><input type="checkbox" v-model="form.insurance_required" /> Assurance exigée</label>
    </div>

    <h3 class="mt-2 row"><span>Articles et packs</span><div class="spacer"></div>
      <button class="btn btn-ghost btn-sm" @click="addLine">+ Ligne</button></h3>
    <table class="table" v-if="form.lines.length">
      <thead><tr><th>Type</th><th>Article / pack</th><th>Qté</th><th class="text-right">PU</th><th class="text-right">Total</th><th></th></tr></thead>
      <tbody>
        <tr v-for="(l, i) in form.lines" :key="i">
          <td style="width:110px">
            <select v-model="l.kind" style="padding:5px">
              <option value="article">Article</option><option value="pack">Pack</option>
            </select>
          </td>
          <td>
            <select v-if="l.kind === 'article'" v-model.number="l.id" style="padding:5px">
              <option v-for="a in articles" :key="a.id" :value="a.id">{{ a.name }}</option>
            </select>
            <select v-else v-model.number="l.id" style="padding:5px">
              <option v-for="p in packs" :key="p.id" :value="p.id">{{ p.name }}</option>
            </select>
          </td>
          <td style="width:80px"><input type="number" min="1" v-model.number="l.quantity" style="padding:5px" /></td>
          <td class="text-right nowrap">{{ fcfa(lineUnitPrice(l)) }}</td>
          <td class="text-right nowrap">{{ fcfa(lineUnitPrice(l) * l.quantity) }}</td>
          <td><button class="btn btn-ghost btn-sm" @click="removeLine(i)">✕</button></td>
        </tr>
      </tbody>
    </table>
    <div v-else class="empty">Ajoutez des articles ou des packs.</div>
    <div class="row mt-1"><div class="spacer"></div><strong>Total location : {{ fcfa(total) }}</strong></div>

    <div v-if="availability" class="mt-2">
      <div v-if="availability.ok" class="alert alert-success">Disponibilité confirmée sur le créneau.</div>
      <div v-else class="alert alert-warn">
        Rupture :
        <span v-for="(s, i) in availability.shortages" :key="i">
          {{ s.name }} (demandé {{ s.requested }}, disponible {{ s.available }}){{ i < availability.shortages.length - 1 ? ' · ' : '' }}
        </span>
      </div>
    </div>

    <template #footer>
      <button class="btn btn-ghost" @click="checkAvailability">Vérifier la disponibilité</button>
      <div class="spacer"></div>
      <button class="btn btn-ghost" @click="showModal = false">Annuler</button>
      <button class="btn" :disabled="saving || !form.client || !form.lines.length" @click="save">
        <span v-if="saving" class="spin"></span><span v-else>Créer la réservation</span>
      </button>
    </template>
  </ModalDialog>
</template>

<style scoped>
.resa-top { display: grid; grid-template-columns: 1.6fr 1fr; gap: 16px; align-items: start; }
.cal-head { display: flex; align-items: center; justify-content: center; gap: 18px; margin-bottom: 12px; }
.cal-head strong { color: var(--navy); font-size: 1.05rem; }
.icon-nav {
  border: none; background: #f1f4f9; border-radius: 8px; width: 30px; height: 30px;
  display: grid; place-items: center; cursor: pointer; color: var(--navy);
}
.icon-nav:hover { background: #e4e9f2; }
.cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; }
.cal-wd { text-align: center; font-size: 0.72rem; font-weight: 700; color: var(--muted); padding: 4px 0; }
.cal-day {
  aspect-ratio: 1 / 1; display: grid; place-items: center; border-radius: 8px;
  font-size: 0.82rem; font-weight: 600; color: var(--ink); background: #f7f9fc;
}
.cal-day.out { color: var(--muted); opacity: 0.4; background: transparent; }
.cal-day.reserved { background: #3b5bdb; color: #fff; }
.cal-day.pending { background: var(--warn-bg); color: var(--warn); }
.cal-day.today { outline: 2px solid var(--gold); outline-offset: -2px; }
.legend-row { display: flex; gap: 18px; justify-content: center; margin-top: 14px; }
.lg { display: inline-flex; align-items: center; gap: 6px; font-size: 0.78rem; color: var(--muted); font-weight: 600; }
.lg .d { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.lg .d.reserved { background: #3b5bdb; }
.lg .d.pending { background: var(--gold); }
.lg .d.free { background: #dfe5ee; }
@media (max-width: 900px) { .resa-top { grid-template-columns: 1fr; } }
</style>
