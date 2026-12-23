<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'
import { errorMessage } from '@/api/client'
import BrandLogo from '@/components/BrandLogo.vue'
import AppIcon from '@/components/AppIcon.vue'

const auth = useAuth()
const router = useRouter()
const route = useRoute()

const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

const FEATURES = [
  { icon: 'calendar', title: 'Réservez en ligne', text: 'Catalogue, disponibilité et devis en quelques clics.' },
  { icon: 'shield', title: 'Gérez vos événements', text: 'Suivi des sorties, retours et cautions.' },
  { icon: 'trending', title: 'Suivez vos activités', text: 'Tableau de bord, encaissements et stock en temps réel.' },
]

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
  <div class="login">
    <!-- Panneau marketing -->
    <aside class="brandside">
      <BrandLogo variant="light" :size="38" />
      <h2 class="tagline">Location de matériel événementiel,<br />une solution simple et professionnelle.</h2>
      <ul class="features">
        <li v-for="f in FEATURES" :key="f.title">
          <span class="f-ico"><AppIcon :name="f.icon" :size="20" /></span>
          <span>
            <strong>{{ f.title }}</strong>
            <small>{{ f.text }}</small>
          </span>
        </li>
      </ul>
      <p class="partner">Louange Divine — <em>Événementiel &amp; Commerce</em></p>
    </aside>

    <!-- Formulaire -->
    <div class="formside">
      <div class="login-card">
        <div class="login-head only-mobile">
          <BrandLogo variant="dark" :size="34" />
        </div>
        <h1>Connexion</h1>
        <p class="muted mb-2">Accédez à votre espace de gestion.</p>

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
  </div>
</template>

<style scoped>
.login { min-height: 100vh; display: grid; grid-template-columns: 1.1fr 1fr; }
.brandside {
  background: linear-gradient(145deg, var(--navy) 0%, var(--navy-700) 55%, var(--navy-500) 100%);
  color: #fff;
  padding: 48px 46px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 26px;
}
.tagline { color: #fff; font-size: 1.5rem; font-weight: 650; line-height: 1.35; margin: 0; }
.features { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 18px; }
.features li { display: flex; gap: 14px; align-items: flex-start; }
.f-ico {
  width: 42px; height: 42px; border-radius: 12px; flex-shrink: 0;
  background: rgba(200, 160, 78, 0.18); color: var(--gold);
  display: grid; place-items: center;
}
.features strong { display: block; color: #fff; font-size: 0.98rem; }
.features small { color: #c2cde0; font-size: 0.84rem; }
.partner { color: var(--gold); font-size: 0.92rem; margin: 0; }
.partner em { font-style: italic; }

.formside { display: flex; align-items: center; justify-content: center; padding: 24px; background: var(--bg); }
.login-card { width: 100%; max-width: 380px; }
.login-head { margin-bottom: 18px; }
.only-mobile { display: none; }
.catalog-link { display: block; text-align: center; margin-top: 18px; font-size: 0.86rem; }

@media (max-width: 820px) {
  .login { grid-template-columns: 1fr; }
  .brandside { display: none; }
  .only-mobile { display: block; }
}
</style>
