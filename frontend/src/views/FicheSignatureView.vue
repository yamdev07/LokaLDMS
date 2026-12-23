<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import api, { errorMessage } from '@/api/client'
import { fcfa, formatDate, formatDateTime } from '@/utils/format'
import BrandLogo from '@/components/BrandLogo.vue'
import SignaturePad from '@/components/SignaturePad.vue'

const route = useRoute()
const token = route.params.token as string

const fiche = ref<any>(null)
const loading = ref(true)
const error = ref('')
const submitting = ref(false)
const formError = ref('')
const pad = ref<InstanceType<typeof SignaturePad> | null>(null)

const form = ref({ signer_name: '', signer_phone: '', signer_email: '', signer_address: '', accept: false })

const signed = computed(() => fiche.value?.status === 'signed')
const pct = (r: number | null | undefined) => (r == null ? '—' : Math.round(r * 100) + ' %')

onMounted(async () => {
  try {
    const { data } = await api.get(`/fiche/${token}/`)
    fiche.value = data
    form.value.signer_name = data.signer?.name || ''
    form.value.signer_phone = data.signer?.phone || ''
    form.value.signer_email = data.signer?.email || ''
    form.value.signer_address = data.signer?.address || ''
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

async function submit() {
  formError.value = ''
  if (!form.value.signer_name.trim()) { formError.value = 'Veuillez indiquer votre nom.'; return }
  if (!form.value.accept) { formError.value = 'Veuillez accepter les conditions.'; return }
  if (!pad.value || pad.value.isEmpty()) { formError.value = 'Veuillez signer dans le cadre.'; return }
  submitting.value = true
  try {
    const { data } = await api.post(`/fiche/${token}/sign/`, {
      signer_name: form.value.signer_name,
      signer_phone: form.value.signer_phone,
      signer_email: form.value.signer_email,
      signer_address: form.value.signer_address,
      accept_terms: form.value.accept,
      signature: pad.value.toDataURL(),
    })
    fiche.value = data
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="fiche">
    <header class="fiche-top">
      <BrandLogo variant="light" :size="34" />
    </header>

    <div class="fiche-body">
      <div v-if="loading" class="empty"><span class="spin"></span> Chargement…</div>
      <div v-else-if="error" class="card card-pad alert-wrap">
        <div class="alert alert-danger" style="margin:0">{{ error }}</div>
        <p class="muted mt-1">Ce lien est peut-être invalide ou expiré. Contactez Louange Divine.</p>
      </div>

      <template v-else-if="fiche">
        <!-- Bandeau signé -->
        <div v-if="signed" class="card card-pad signed-banner mb-2">
          <div class="ico-chip teal"><span style="font-size:1.1rem">✓</span></div>
          <div>
            <strong style="color:var(--navy)">Fiche signée</strong>
            <div class="muted" style="font-size:.84rem">le {{ formatDateTime(fiche.signed_at) }}</div>
          </div>
        </div>

        <div class="card card-pad mb-2">
          <h1 class="doc-title">Fiche de réservation</h1>
          <p class="muted" style="margin:0">
            Contrat de location — <strong>{{ fiche.reservation.code }}</strong>
          </p>

          <!-- Événement -->
          <h3 class="sec">Votre événement</h3>
          <div class="kv" v-if="fiche.reservation.event">
            <div><span>Nature</span><b>{{ fiche.reservation.event.nature_display }}</b></div>
            <div><span>Date</span><b>{{ formatDate(fiche.reservation.event.date) }}</b></div>
            <div><span>Invités</span><b>{{ fiche.reservation.event.guest_count }}</b></div>
            <div class="wide"><span>Lieu</span><b>{{ fiche.reservation.event.address || '—' }}</b></div>
          </div>
          <div class="kv">
            <div class="wide"><span>Immobilisation du matériel</span>
              <b>{{ formatDateTime(fiche.reservation.start) }} → {{ formatDateTime(fiche.reservation.end) }}</b></div>
          </div>

          <!-- Matériel -->
          <h3 class="sec">Matériel réservé</h3>
          <table class="table">
            <thead><tr><th>Désignation</th><th class="text-right">Qté</th><th class="text-right">P.U.</th><th class="text-right">Total</th></tr></thead>
            <tbody>
              <tr v-for="(l, i) in fiche.reservation.lines" :key="i">
                <td>{{ l.label }}<span v-if="l.is_pack" class="badge badge-muted" style="margin-left:4px">pack</span></td>
                <td class="text-right">{{ l.quantity }}</td>
                <td class="text-right nowrap">{{ fcfa(l.unit_price) }}</td>
                <td class="text-right nowrap">{{ fcfa(l.line_total) }}</td>
              </tr>
            </tbody>
          </table>

          <!-- Montants -->
          <h3 class="sec">Montants</h3>
          <div class="amounts">
            <div class="am"><span>Total location (TTC)</span><b>{{ fcfa(fiche.financials.total_location) }}</b></div>
            <div class="am"><span>Acompte ({{ pct(fiche.financials.deposit_rate) }})</span><b>{{ fcfa(fiche.financials.deposit_amount) }}</b></div>
            <div class="am"><span>Solde location</span><b>{{ fcfa(fiche.financials.balance_amount) }}</b></div>
            <div class="am"><span>Caution ({{ fiche.financials.caution_multiplier }}×)</span><b>{{ fcfa(fiche.financials.caution_amount) }}</b></div>
            <div class="am total"><span>À la prise en charge (solde + caution)</span><b>{{ fcfa(fiche.financials.pickup_total) }}</b></div>
          </div>

          <!-- Conditions -->
          <h3 class="sec">Conditions</h3>
          <ul class="terms">
            <li>Un acompte de {{ pct(fiche.financials.deposit_rate) }} est versé à la réservation ; le solde et la caution sont réglés à la prise en charge.</li>
            <li>La caution ({{ fiche.financials.caution_multiplier }}× la location) est restituée après contrôle du matériel au retour.</li>
            <li>Tout retard de restitution entraîne une pénalité de {{ pct(fiche.rules.late_fee_rate) }} du montant de la location.</li>
            <li>En cas de casse, perte ou détérioration, la valeur de remplacement du matériel concerné est due.</li>
          </ul>
        </div>

        <!-- Signature déjà faite -->
        <div v-if="signed" class="card card-pad">
          <h3 style="margin:0 0 10px">Signature</h3>
          <p class="muted" style="margin:0 0 8px">Signée par <strong>{{ fiche.signer.name }}</strong></p>
          <img v-if="fiche.signature_url" :src="fiche.signature_url" alt="Signature" class="sig-img" />
          <p class="muted mt-2" style="font-size:.82rem">Merci ! Votre fiche a bien été enregistrée. Vous pouvez fermer cette page.</p>
        </div>

        <!-- Formulaire + signature -->
        <div v-else class="card card-pad">
          <h3 style="margin:0 0 4px">Vos informations</h3>
          <p class="muted" style="margin:0 0 14px; font-size:.86rem">Vérifiez et complétez vos coordonnées, puis signez.</p>

          <div class="alert alert-danger" v-if="formError">{{ formError }}</div>

          <div class="grid grid-2">
            <div class="field"><label>Nom complet *</label><input v-model="form.signer_name" placeholder="Votre nom" /></div>
            <div class="field"><label>Téléphone</label><input v-model="form.signer_phone" placeholder="+229 …" /></div>
          </div>
          <div class="grid grid-2">
            <div class="field"><label>Email</label><input v-model="form.signer_email" type="email" placeholder="vous@exemple.com" /></div>
            <div class="field"><label>Adresse</label><input v-model="form.signer_address" placeholder="Ville / quartier" /></div>
          </div>

          <label class="field-inline accept">
            <input type="checkbox" v-model="form.accept" />
            <span>J'ai lu et j'accepte les conditions ci-dessus (« Lu et approuvé »).</span>
          </label>

          <label style="margin-top:12px">Signature *</label>
          <SignaturePad ref="pad" />

          <button class="btn btn-block mt-2" :disabled="submitting" @click="submit">
            <span v-if="submitting" class="spin"></span>
            <span v-else>Valider et signer</span>
          </button>
        </div>
      </template>
    </div>

    <footer class="fiche-foot muted">Louange Divine Multiservices · Événementiel &amp; Commerce</footer>
  </div>
</template>

<style scoped>
.fiche { min-height: 100vh; background: var(--bg); }
.fiche-top {
  background: linear-gradient(135deg, var(--navy), var(--navy-700));
  padding: 18px; display: flex; justify-content: center;
}
.fiche-body { max-width: 680px; margin: 0 auto; padding: 18px 16px; }
.doc-title { margin: 0 0 2px; font-size: 1.4rem; }
.sec { margin: 20px 0 10px; font-size: 1rem; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
.kv { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 16px; margin-bottom: 4px; }
.kv > div { display: flex; flex-direction: column; }
.kv .wide { grid-column: 1 / -1; }
.kv span { font-size: 0.74rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.03em; }
.kv b { color: var(--ink); font-weight: 600; }
.amounts { display: flex; flex-direction: column; gap: 2px; }
.am { display: flex; justify-content: space-between; padding: 6px 0; font-size: 0.94rem; }
.am b { color: var(--navy); }
.am.total { border-top: 1px solid var(--line); margin-top: 6px; padding-top: 10px; font-size: 1rem; }
.terms { margin: 0; padding-left: 18px; color: var(--ink); font-size: 0.88rem; }
.terms li { margin-bottom: 6px; }
.accept { display: flex; gap: 10px; align-items: flex-start; margin-top: 14px; font-size: 0.9rem; color: var(--ink); font-weight: 500; }
.accept input { width: auto; margin-top: 2px; }
.signed-banner { display: flex; align-items: center; gap: 12px; background: var(--success-bg); border-color: #cce8d7; }
.sig-img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: var(--radius-sm); background: #fff; }
.alert-wrap { max-width: 480px; margin: 40px auto; }
.fiche-foot { text-align: center; padding: 20px 16px 30px; font-size: 0.8rem; }
@media (max-width: 520px) { .kv { grid-template-columns: 1fr; } }
</style>
