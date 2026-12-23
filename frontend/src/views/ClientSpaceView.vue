<script setup lang="ts">
import { onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { useAuth } from '@/stores/auth'
import { fcfa, formatDateTime, statusBadgeClass } from '@/utils/format'
import type { Paginated, Reservation } from '@/types'

const auth = useAuth()
const reservations = ref<Reservation[]>([])
const loading = ref(true)
const error = ref('')

onMounted(async () => {
  try {
    const { data } = await api.get<Paginated<Reservation>>('/reservations/', { params: { page_size: 100 } })
    reservations.value = data.results
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <h1>Mon espace</h1>
  <p class="muted mb-2">Bonjour {{ auth.user?.full_name }}, retrouvez ici vos dossiers de location.</p>

  <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
  <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
  <div v-else-if="!reservations.length" class="empty">Aucun dossier pour le moment.</div>
  <div v-else class="grid grid-2">
    <RouterLink v-for="r in reservations" :key="r.id" :to="`/reservations/${r.id}`" class="card card-pad dossier">
      <div class="row">
        <strong>{{ r.code }}</strong>
        <div class="spacer"></div>
        <span class="badge" :class="statusBadgeClass(r.status)">{{ r.status_display }}</span>
      </div>
      <p class="muted" v-if="r.event">{{ r.event.nature_display }} · {{ formatDateTime(r.start) }}</p>
      <p class="mt-1"><strong>{{ fcfa(r.total_location) }}</strong></p>
    </RouterLink>
  </div>
</template>

<style scoped>
.dossier { display: block; color: inherit; }
.dossier:hover { text-decoration: none; box-shadow: var(--shadow); }
</style>
