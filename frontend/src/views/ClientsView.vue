<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import ModalDialog from '@/components/ModalDialog.vue'
import type { Client, Paginated } from '@/types'

const clients = ref<Client[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const typeFilter = ref('')

const showModal = ref(false)
const editing = ref<number | null>(null)
const saving = ref(false)
const formError = ref('')
const allowForce = ref(false)

const emptyForm = () => ({
  type: 'particulier',
  name: '',
  phone: '',
  email: '',
  address: '',
  contact_name: '',
  contact_phone: '',
  professional_id: '',
  payment_terms: 'comptant',
  is_professional_account: false,
  notes: '',
  is_active: true,
})
const form = reactive(emptyForm())

async function load() {
  loading.value = true
  try {
    const { data } = await api.get<Paginated<Client>>('/clients/', {
      params: { search: search.value || undefined, type: typeFilter.value || undefined, page_size: 100 },
    })
    clients.value = data.results
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function openNew() {
  editing.value = null
  Object.assign(form, emptyForm())
  formError.value = ''
  allowForce.value = false
  showModal.value = true
}
function openEdit(c: Client) {
  editing.value = c.id
  Object.assign(form, { ...c })
  formError.value = ''
  allowForce.value = false
  showModal.value = true
}

async function save(force = false) {
  saving.value = true
  formError.value = ''
  try {
    const params = force ? { force: '1' } : {}
    if (editing.value) {
      await api.patch(`/clients/${editing.value}/`, form, { params })
    } else {
      await api.post('/clients/', form, { params })
    }
    showModal.value = false
    await load()
  } catch (e) {
    formError.value = errorMessage(e)
    if (formError.value.toLowerCase().includes('doublon') || formError.value.includes('force=1')) {
      allowForce.value = true
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="row mb-2">
    <h1 style="margin:0">Clients</h1>
    <div class="spacer"></div>
    <button class="btn" @click="openNew">+ Nouveau client</button>
  </div>

  <div class="card card-pad mb-2 row row-wrap">
    <input v-model="search" placeholder="Rechercher (nom, téléphone, courriel)…" style="max-width:320px" @keyup.enter="load" />
    <select v-model="typeFilter" style="max-width:200px" @change="load">
      <option value="">Tous les types</option>
      <option value="particulier">Particulier</option>
      <option value="association">Association</option>
      <option value="entreprise">Entreprise</option>
    </select>
    <button class="btn btn-ghost" @click="load">Filtrer</button>
  </div>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else class="card">
    <table class="table">
      <thead><tr><th>Nom</th><th>Type</th><th>Téléphone</th><th>Courriel</th><th>Compte pro</th><th></th></tr></thead>
      <tbody>
        <tr v-for="c in clients" :key="c.id">
          <td><strong>{{ c.name }}</strong></td>
          <td>{{ c.type_display }}</td>
          <td>{{ c.phone }}</td>
          <td class="muted">{{ c.email || '—' }}</td>
          <td><span v-if="c.is_professional_account" class="badge badge-success">Oui</span><span v-else class="muted">—</span></td>
          <td class="text-right"><button class="btn btn-ghost btn-sm" @click="openEdit(c)">Modifier</button></td>
        </tr>
        <tr v-if="!clients.length"><td colspan="6" class="empty">Aucun client.</td></tr>
      </tbody>
    </table>
  </div>

  <ModalDialog v-if="showModal" :title="editing ? 'Modifier le client' : 'Nouveau client'" @close="showModal = false">
    <div class="alert alert-danger" v-if="formError">{{ formError }}</div>
    <div class="grid grid-2">
      <div class="field"><label>Type</label>
        <select v-model="form.type">
          <option value="particulier">Particulier</option>
          <option value="association">Association</option>
          <option value="entreprise">Entreprise</option>
        </select>
      </div>
      <div class="field"><label>Nom / dénomination</label><input v-model="form.name" /></div>
      <div class="field"><label>Téléphone</label><input v-model="form.phone" /></div>
      <div class="field"><label>Courriel</label><input v-model="form.email" type="email" /></div>
    </div>
    <div class="field"><label>Adresse</label><textarea v-model="form.address" rows="2"></textarea></div>
    <div class="grid grid-2">
      <div class="field"><label>Contact représentant</label><input v-model="form.contact_name" /></div>
      <div class="field"><label>Téléphone du contact</label><input v-model="form.contact_phone" /></div>
      <div class="field"><label>Identifiants professionnels</label><input v-model="form.professional_id" /></div>
      <div class="field"><label>Conditions de paiement</label>
        <select v-model="form.payment_terms">
          <option value="comptant">Comptant</option>
          <option value="reception">À réception (compte pro)</option>
          <option value="30j">30 jours (compte pro)</option>
        </select>
      </div>
    </div>
    <div class="field field-inline"><input id="pro" type="checkbox" v-model="form.is_professional_account" /><label for="pro" style="margin:0">Compte professionnel</label></div>
    <div class="field field-inline"><input id="act" type="checkbox" v-model="form.is_active" /><label for="act" style="margin:0">Actif</label></div>
    <div class="field"><label>Observations</label><textarea v-model="form.notes" rows="2"></textarea></div>

    <template #footer>
      <button class="btn btn-ghost" @click="showModal = false">Annuler</button>
      <button v-if="allowForce" class="btn btn-danger" :disabled="saving" @click="save(true)">Enregistrer malgré le doublon</button>
      <button class="btn" :disabled="saving" @click="save(false)">
        <span v-if="saving" class="spin"></span><span v-else>Enregistrer</span>
      </button>
    </template>
  </ModalDialog>
</template>
