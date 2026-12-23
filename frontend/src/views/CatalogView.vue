<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import api, { errorMessage } from '@/api/client'
import { fcfa } from '@/utils/format'
import type { Article, Category, Pack, Paginated } from '@/types'

type CatalogItem =
  | { kind: 'article'; id: number; ref: string; name: string; price: number; category: string }
  | { kind: 'pack'; id: number; ref: string; name: string; price: number; category: string }

const articles = ref<Article[]>([])
const packs = ref<Pack[]>([])
const categories = ref<Category[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const activeCategory = ref<number | 'all' | 'packs'>('all')

const cart = ref<Record<string, { item: CatalogItem; qty: number }>>({})

onMounted(async () => {
  try {
    const [a, p, c] = await Promise.all([
      api.get<Paginated<Article>>('/articles/', { params: { page_size: 100 } }),
      api.get<Paginated<Pack>>('/packs/', { params: { page_size: 100 } }),
      api.get<Paginated<Category>>('/categories/', { params: { page_size: 100 } }),
    ])
    articles.value = a.data.results
    packs.value = p.data.results
    categories.value = c.data.results
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
})

const items = computed<CatalogItem[]>(() => {
  const arr: CatalogItem[] = articles.value.map((a) => ({
    kind: 'article', id: a.id, ref: a.reference, name: a.name,
    price: a.current_price, category: a.category_name,
  }))
  const pk: CatalogItem[] = packs.value.map((p) => ({
    kind: 'pack', id: p.id, ref: p.reference, name: p.name, price: p.price_ttc, category: 'Packs',
  }))
  return [...arr, ...pk]
})

const filtered = computed(() => {
  const q = search.value.trim().toLowerCase()
  return items.value.filter((it) => {
    if (activeCategory.value === 'packs' && it.kind !== 'pack') return false
    if (typeof activeCategory.value === 'number') {
      const cat = categories.value.find((c) => c.id === activeCategory.value)
      if (!cat || it.category !== cat.name) return false
    }
    if (q && !`${it.name} ${it.ref}`.toLowerCase().includes(q)) return false
    return true
  })
})

function key(it: CatalogItem) {
  return `${it.kind}-${it.id}`
}
function add(it: CatalogItem) {
  const k = key(it)
  if (cart.value[k]) cart.value[k].qty += 1
  else cart.value[k] = { item: it, qty: 1 }
}
function setQty(k: string, qty: number) {
  if (qty <= 0) delete cart.value[k]
  else cart.value[k].qty = qty
}
const cartLines = computed(() => Object.entries(cart.value).map(([k, v]) => ({ k, ...v })))
const estimate = computed(() =>
  cartLines.value.reduce((sum, l) => sum + l.item.price * l.qty, 0),
)
</script>

<template>
  <div class="catalog">
    <div class="catalog-main">
      <h1>Catalogue de location</h1>
      <p class="muted mb-2">Vaisselle et matériel de réception — tarifs TTC en FCFA.</p>

      <div class="filters card card-pad mb-2">
        <input v-model="search" placeholder="Rechercher un article ou un pack…" />
        <div class="chips">
          <button class="chip" :class="{ on: activeCategory === 'all' }" @click="activeCategory = 'all'">Tout</button>
          <button class="chip" :class="{ on: activeCategory === 'packs' }" @click="activeCategory = 'packs'">Packs</button>
          <button v-for="c in categories" :key="c.id" class="chip"
                  :class="{ on: activeCategory === c.id }" @click="activeCategory = c.id">{{ c.name }}</button>
        </div>
      </div>

      <div v-if="loading" class="empty"><span class="spin"></span> Chargement du catalogue…</div>
      <div v-else-if="error" class="alert alert-danger">{{ error }}</div>
      <div v-else class="grid grid-3">
        <div v-for="it in filtered" :key="key(it)" class="card product">
          <div class="product-body">
            <span class="badge badge-muted">{{ it.kind === 'pack' ? 'Pack' : it.category }}</span>
            <h3>{{ it.name }}</h3>
            <div class="price">{{ it.price > 0 ? fcfa(it.price) : 'Sur devis' }}</div>
            <div class="muted ref">Réf. {{ it.ref }}</div>
          </div>
          <button class="btn btn-sm btn-gold" @click="add(it)" :disabled="it.price <= 0">Ajouter</button>
        </div>
        <div v-if="!filtered.length" class="empty" style="grid-column:1/-1">Aucun résultat.</div>
      </div>
    </div>

    <aside class="cart card">
      <div class="card-header"><h3 style="margin:0">Ma sélection</h3>
        <span class="badge">{{ cartLines.length }}</span></div>
      <div class="card-pad">
        <div v-if="!cartLines.length" class="empty">Ajoutez des articles pour estimer un devis.</div>
        <template v-else>
          <div v-for="l in cartLines" :key="l.k" class="cart-line">
            <div class="cart-name">{{ l.item.name }}</div>
            <input type="number" min="0" :value="l.qty" @input="setQty(l.k, +($event.target as HTMLInputElement).value)" />
            <div class="cart-total nowrap">{{ fcfa(l.item.price * l.qty) }}</div>
          </div>
          <div class="estimate">
            <span>Estimation</span>
            <strong>{{ fcfa(estimate) }}</strong>
          </div>
          <p class="muted hint">Estimation indicative hors prestations et caution. Contactez un agent
            pour établir un devis ferme.</p>
          <a class="btn btn-block" href="tel:">Demander un devis</a>
        </template>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.catalog { display: grid; grid-template-columns: 1fr 320px; gap: 20px; align-items: start; }
.filters input { margin-bottom: 12px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  padding: 6px 12px; border: 1px solid var(--line); background: #fff;
  border-radius: 999px; font-size: 0.82rem; cursor: pointer; color: var(--muted); width: auto;
}
.chip.on { background: var(--navy); color: #fff; border-color: var(--navy); }
.product { display: flex; flex-direction: column; justify-content: space-between; padding: 16px; gap: 12px; }
.product h3 { margin: 8px 0 4px; font-size: 1rem; }
.price { font-size: 1.15rem; font-weight: 700; color: var(--navy); }
.ref { font-size: 0.76rem; }
.cart { position: sticky; top: 24px; }
.cart-line { display: grid; grid-template-columns: 1fr 64px auto; gap: 8px; align-items: center; margin-bottom: 10px; }
.cart-name { font-size: 0.86rem; }
.cart-total { font-size: 0.85rem; font-weight: 600; }
.estimate {
  display: flex; justify-content: space-between; align-items: center;
  border-top: 1px solid var(--line); padding-top: 12px; margin-top: 6px; font-size: 1.05rem;
}
.estimate strong { color: var(--navy); font-size: 1.2rem; }
.hint { font-size: 0.76rem; margin: 10px 0 12px; }
@media (max-width: 960px) { .catalog { grid-template-columns: 1fr; } .cart { position: static; } }
</style>
