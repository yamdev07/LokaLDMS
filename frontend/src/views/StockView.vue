<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'
import { useAuth } from '@/stores/auth'
import type { Paginated, Stock } from '@/types'

const auth = useAuth()
const canManage = auth.hasRole('magasinier', 'gerant')

const stocks = ref<Stock[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const lowOnly = ref(false)

const MOVEMENT_TYPES = [
  { value: 'entry', label: 'Entrée' },
  { value: 'exit', label: 'Sortie (location)' },
  { value: 'return', label: 'Retour' },
  { value: 'control_ok', label: 'Contrôle conforme (remise utilisable)' },
  { value: 'to_repair', label: 'Mise en réparation' },
  { value: 'repair_done', label: 'Réparation terminée' },
  { value: 'loss', label: 'Perte' },
  { value: 'out_of_service', label: 'Hors service / casse' },
  { value: 'adjust', label: 'Ajustement motivé' },
]

const showMove = ref(false)
const saving = ref(false)
const moveError = ref('')
const move = reactive({ article: 0, articleName: '', type: 'entry', quantity: 1, reason: '' })

async function load() {
  loading.value = true
  try {
    const { data } = await api.get<Paginated<Stock>>('/stocks/', {
      params: { search: search.value || undefined, low: lowOnly.value ? '1' : undefined, page_size: 200 },
    })
    stocks.value = data.results
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function openMove(s: Stock) {
  move.article = s.article
  move.articleName = s.article_name
  move.type = 'entry'
  move.quantity = 1
  move.reason = ''
  moveError.value = ''
  showMove.value = true
}

async function saveMove() {
  saving.value = true
  moveError.value = ''
  try {
    await api.post('/stocks/movement/', {
      article: move.article, type: move.type, quantity: move.quantity, reason: move.reason,
    })
    showMove.value = false
    await load()
  } catch (e) {
    moveError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}

async function saveThreshold(s: Stock, value: number) {
  try {
    await api.patch(`/stocks/${s.id}/`, { low_threshold: value })
    s.low_threshold = value
  } catch (e) {
    error.value = errorMessage(e)
  }
}
</script>

<template>
  <div class="row mb-2">
    <h1 style="margin:0">Stock et disponibilité</h1>
  </div>

  <div class="card card-pad mb-2 row row-wrap">
    <input v-model="search" placeholder="Rechercher un article…" style="max-width:320px" @keyup.enter="load" />
    <label class="field-inline" style="margin:0"><input type="checkbox" v-model="lowOnly" @change="load" /> Stock faible uniquement</label>
    <button class="btn btn-ghost" @click="load">Filtrer</button>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else class="card" style="overflow-x:auto">
    <table class="table">
      <thead>
        <tr>
          <th>Article</th><th class="text-right">Utilisable</th><th class="text-right">Sortie</th>
          <th class="text-right">Contrôle</th><th class="text-right">Réparation</th>
          <th class="text-right">Perdu</th><th class="text-right">HS</th><th class="text-right">Seuil</th>
          <th v-if="canManage"></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="s in stocks" :key="s.id">
          <td>
            <strong>{{ s.article_name }}</strong> <span class="muted">{{ s.article_reference }}</span>
            <span v-if="s.is_low" class="badge badge-warn" style="margin-left:6px">Stock faible</span>
          </td>
          <td class="text-right"><strong>{{ s.usable }}</strong></td>
          <td class="text-right">{{ s.out }}</td>
          <td class="text-right">{{ s.in_control }}</td>
          <td class="text-right">{{ s.in_repair }}</td>
          <td class="text-right">{{ s.lost }}</td>
          <td class="text-right">{{ s.out_of_service }}</td>
          <td class="text-right" style="width:90px">
            <input v-if="canManage" type="number" min="0" :value="s.low_threshold"
                   @change="saveThreshold(s, +($event.target as HTMLInputElement).value)"
                   style="padding:4px 6px;text-align:right" />
            <span v-else>{{ s.low_threshold }}</span>
          </td>
          <td v-if="canManage" class="text-right">
            <button class="btn btn-ghost btn-sm" @click="openMove(s)">Mouvement</button>
          </td>
        </tr>
        <tr v-if="!stocks.length"><td colspan="9" class="empty">Aucun stock.</td></tr>
      </tbody>
    </table>
  </div>

  <ModalDialog v-if="showMove" :title="`Mouvement — ${move.articleName}`" @close="showMove = false">
    <div class="alert alert-danger" v-if="moveError">{{ moveError }}</div>
    <div class="field"><label>Type de mouvement</label>
      <select v-model="move.type">
        <option v-for="t in MOVEMENT_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
      </select>
    </div>
    <div class="field"><label>Quantité</label><input type="number" v-model.number="move.quantity" /></div>
    <div class="field"><label>Motif</label><textarea v-model="move.reason" rows="2"></textarea></div>
    <p class="muted" style="font-size:0.8rem">L'ajustement accepte une quantité négative pour corriger le stock utilisable.</p>
    <template #footer>
      <button class="btn btn-ghost" @click="showMove = false">Annuler</button>
      <button class="btn" :disabled="saving" @click="saveMove">
        <span v-if="saving" class="spin"></span><span v-else>Enregistrer</span>
      </button>
    </template>
  </ModalDialog>
</template>
