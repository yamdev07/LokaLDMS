<script setup lang="ts">
import { computed } from 'vue'

interface Serie { name: string; color: string; values: number[]; fill?: boolean }

const props = withDefaults(
  defineProps<{ labels: string[]; series: Serie[]; height?: number }>(),
  { height: 230 },
)

const W = 640
const H = computed(() => props.height)
const padL = 30
const padR = 12
const padT = 12
const padB = 26

const plotW = W - padL - padR
const plotH = computed(() => H.value - padT - padB)

const rawMax = computed(() =>
  Math.max(1, ...props.series.flatMap((s) => s.values.length ? s.values : [0])),
)
const step = computed(() => Math.max(1, Math.ceil(rawMax.value / 4)))
const gridMax = computed(() => step.value * 4)

const xAt = (i: number, n: number) => padL + (n <= 1 ? 0 : (i / (n - 1)) * plotW)
const yAt = (v: number) => padT + plotH.value - (v / gridMax.value) * plotH.value

const gridlines = computed(() =>
  [0, 1, 2, 3, 4].map((k) => ({ v: k * step.value, y: yAt(k * step.value) })),
)

const lines = computed(() =>
  props.series.map((s) => {
    const n = s.values.length
    const pts = s.values.map((v, i) => ({ x: xAt(i, n), y: yAt(v), v }))
    const poly = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')
    let area = ''
    if (s.fill && pts.length) {
      const base = padT + plotH.value
      area =
        `M${pts[0].x.toFixed(1)},${base.toFixed(1)} ` +
        pts.map((p) => `L${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ') +
        ` L${pts[pts.length - 1].x.toFixed(1)},${base.toFixed(1)} Z`
    }
    return { ...s, pts, poly, area }
  }),
)

const xLabels = computed(() =>
  props.labels.map((l, i) => ({ l, x: xAt(i, props.labels.length) })),
)
const hasData = computed(() => props.series.some((s) => s.values.some((v) => v > 0)))
</script>

<template>
  <div class="chart">
    <div class="legend">
      <span v-for="s in series" :key="s.name" class="leg">
        <span class="dot" :style="{ background: s.color }"></span>{{ s.name }}
      </span>
    </div>
    <svg :viewBox="`0 0 ${W} ${H}`" class="svg" role="img" aria-label="Évolution des réservations">
      <!-- grille -->
      <g>
        <line
          v-for="g in gridlines"
          :key="g.v"
          :x1="padL" :x2="W - padR" :y1="g.y" :y2="g.y"
          stroke="var(--line)" stroke-width="1"
        />
        <text
          v-for="g in gridlines"
          :key="'t' + g.v"
          :x="padL - 8" :y="g.y + 3"
          text-anchor="end" class="axis"
        >{{ g.v }}</text>
      </g>
      <!-- séries -->
      <g v-for="s in lines" :key="s.name">
        <path v-if="s.area" :d="s.area" :fill="s.color" opacity="0.1" />
        <polyline
          :points="s.poly" fill="none" :stroke="s.color"
          stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"
        />
        <circle
          v-for="(p, i) in s.pts" :key="i"
          :cx="p.x" :cy="p.y" r="3.2" :fill="s.color" stroke="#fff" stroke-width="1.5"
        />
      </g>
      <!-- labels x -->
      <text
        v-for="x in xLabels" :key="x.l"
        :x="x.x" :y="H - 8" text-anchor="middle" class="axis"
      >{{ x.l }}</text>
    </svg>
    <p v-if="!hasData" class="no-data muted">Pas encore de données sur cette période.</p>
  </div>
</template>

<style scoped>
.chart { width: 100%; }
.legend { display: flex; gap: 18px; justify-content: flex-end; margin-bottom: 6px; }
.leg { display: inline-flex; align-items: center; gap: 6px; font-size: 0.8rem; color: var(--muted); font-weight: 600; }
.dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.svg { width: 100%; height: auto; display: block; }
.axis { fill: var(--muted); font-size: 11px; }
.no-data { text-align: center; font-size: 0.82rem; margin: 6px 0 0; }
</style>
