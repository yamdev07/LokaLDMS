<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const canvas = ref<HTMLCanvasElement | null>(null)
const showHint = ref(true)
let ctx: CanvasRenderingContext2D | null = null
let drawing = false
let dirty = false
let last = { x: 0, y: 0 }

function setup() {
  const c = canvas.value
  if (!c) return
  if (dirty) return // ne pas effacer un tracé existant lors d'un resize
  const ratio = window.devicePixelRatio || 1
  const rect = c.getBoundingClientRect()
  c.width = Math.round(rect.width * ratio)
  c.height = Math.round(rect.height * ratio)
  ctx = c.getContext('2d')
  if (ctx) {
    ctx.scale(ratio, ratio)
    ctx.lineWidth = 2.2
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.strokeStyle = '#0b2050'
  }
}

function pos(e: PointerEvent) {
  const c = canvas.value!
  const rect = c.getBoundingClientRect()
  return { x: e.clientX - rect.left, y: e.clientY - rect.top }
}
function down(e: PointerEvent) {
  drawing = true
  dirty = true
  showHint.value = false
  last = pos(e)
  try { (e.target as Element).setPointerCapture(e.pointerId) } catch { /* ignore */ }
}
function move(e: PointerEvent) {
  if (!drawing || !ctx) return
  const p = pos(e)
  ctx.beginPath()
  ctx.moveTo(last.x, last.y)
  ctx.lineTo(p.x, p.y)
  ctx.stroke()
  last = p
}
function up() { drawing = false }

function clear() {
  const c = canvas.value
  if (c && ctx) {
    ctx.clearRect(0, 0, c.width, c.height)
    dirty = false
    showHint.value = true
  }
}
function isEmpty() { return !dirty }
function toDataURL() { return canvas.value?.toDataURL('image/png') ?? '' }

onMounted(() => {
  setup()
  window.addEventListener('resize', setup)
})
onBeforeUnmount(() => window.removeEventListener('resize', setup))

defineExpose({ clear, isEmpty, toDataURL })
</script>

<template>
  <div class="pad">
    <canvas
      ref="canvas"
      @pointerdown.prevent="down"
      @pointermove.prevent="move"
      @pointerup="up"
      @pointerleave="up"
    ></canvas>
    <span v-show="showHint" class="hint">Signez ici avec le doigt ou la souris</span>
    <button type="button" class="clear" @click="clear">Effacer</button>
  </div>
</template>

<style scoped>
.pad { position: relative; }
canvas {
  width: 100%;
  height: 180px;
  background: #fff;
  border: 1.5px dashed var(--line);
  border-radius: var(--radius-sm);
  touch-action: none;
  display: block;
  cursor: crosshair;
}
.hint {
  position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
  color: #c3ccda; font-size: 0.82rem; pointer-events: none; user-select: none;
}
.clear {
  position: absolute; top: 8px; right: 8px;
  border: 1px solid var(--line); background: #fff; color: var(--muted);
  border-radius: 999px; padding: 3px 11px; font-size: 0.76rem; font-weight: 600; cursor: pointer;
}
.clear:hover { background: #f1f4f9; }
</style>
