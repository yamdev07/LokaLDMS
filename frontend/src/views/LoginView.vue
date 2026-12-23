<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'
import { errorMessage } from '@/api/client'

const auth = useAuth()
const router = useRouter()
const route = useRoute()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    const next = (route.query.next as string) || (auth.isStaff ? '/tableau-de-bord' : '/mon-espace')
    router.push(next)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-wrap">
    <div class="login-card card">
      <div class="login-head">
        <img src="/favicon.svg" alt="" width="46" height="46" />
        <h1>LokaLDMS</h1>
        <p class="muted">Louange Divine Multiservices — gestion de location</p>
      </div>

      <form @submit.prevent="submit">
        <div class="alert alert-danger" v-if="error">{{ error }}</div>
        <div class="field">
          <label for="u">Identifiant</label>
          <input id="u" v-model="username" autocomplete="username" required />
        </div>
        <div class="field">
          <label for="p">Mot de passe</label>
          <input id="p" v-model="password" type="password" autocomplete="current-password" required />
        </div>
        <button class="btn btn-block" :disabled="loading" type="submit">
          <span v-if="loading" class="spin"></span>
          <span v-else>Se connecter</span>
        </button>
      </form>

      <RouterLink to="/catalogue" class="catalog-link">Voir le catalogue public →</RouterLink>
    </div>
  </div>
</template>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, var(--navy) 0%, var(--navy-700) 100%);
  padding: 20px;
}
.login-card { width: 100%; max-width: 380px; padding: 32px 28px; }
.login-head { text-align: center; margin-bottom: 22px; }
.login-head h1 { margin: 10px 0 2px; }
.catalog-link { display: block; text-align: center; margin-top: 18px; font-size: 0.86rem; }
</style>
