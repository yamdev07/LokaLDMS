<script setup lang="ts">
/** Logo Louange Divine — monogramme « LD » traversé d'une vague dorée + libellé. */
withDefaults(
  defineProps<{
    /** 'light' = texte clair (sur fond marine) · 'dark' = texte marine (sur fond clair) */
    variant?: 'light' | 'dark'
    /** n'afficher que le monogramme (sans texte) */
    markOnly?: boolean
    /** hauteur du monogramme en px */
    size?: number
  }>(),
  { variant: 'dark', markOnly: false, size: 34 },
)
// identifiant unique pour les dégradés (plusieurs logos sur une même page)
const uid = Math.random().toString(36).slice(2, 8)
</script>

<template>
  <span class="logo" :class="variant">
    <svg
      class="mark"
      :height="size"
      :width="size * 1.3"
      viewBox="0 0 130 100"
      aria-hidden="true"
    >
      <defs>
        <linearGradient :id="`gold-${uid}`" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#f3d579" />
          <stop offset="0.5" stop-color="#dca637" />
          <stop offset="1" stop-color="#a9771f" />
        </linearGradient>
        <linearGradient :id="`navy-${uid}`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#1b3d80" />
          <stop offset="1" stop-color="#0a1d49" />
        </linearGradient>
      </defs>
      <text
        class="mono"
        x="8" y="78"
        font-family="Georgia, 'Times New Roman', serif"
        font-size="86" font-weight="700" letter-spacing="-6"
        :fill="variant === 'light' ? '#ffffff' : `url(#navy-${uid})`"
      >LD</text>
      <path
        d="M2,74 C36,49 84,52 128,22 L128,35 C86,61 38,75 7,85 Z"
        :fill="`url(#gold-${uid})`"
      />
    </svg>
    <span v-if="!markOnly" class="wordmark">
      <span class="l1"><b class="nm">LOUANGE</b> <b class="gd">DIVINE</b></span>
      <small>ÉVÉNEMENTIEL&nbsp;•&nbsp;COMMERCE</small>
    </span>
  </span>
</template>

<style scoped>
.logo { display: inline-flex; align-items: center; gap: 11px; }
.mark { flex-shrink: 0; display: block; }
.wordmark { display: flex; flex-direction: column; line-height: 1.1; }
.l1 { font-family: Georgia, 'Times New Roman', serif; font-size: 0.98rem; letter-spacing: 0.02em; }
.l1 b { font-weight: 700; }
.wordmark small {
  font-size: 0.52rem; font-weight: 600; letter-spacing: 0.14em; margin-top: 3px;
}
/* fond clair */
.logo.dark .nm { color: var(--navy); }
.logo.dark .gd { color: var(--gold-600); }
.logo.dark .wordmark small { color: var(--muted); }
/* fond marine */
.logo.light .nm { color: #ffffff; }
.logo.light .gd { color: var(--gold); }
.logo.light .wordmark small { color: #aebbd2; }
</style>
