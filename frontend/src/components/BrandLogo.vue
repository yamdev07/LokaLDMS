<script setup lang="ts">
/** Logo LDMS — double toit (or + marine) + libellé. */
withDefaults(
  defineProps<{
    /** 'light' = texte clair (sur fond marine) · 'dark' = texte marine (sur fond clair) */
    variant?: 'light' | 'dark'
    /** n'afficher que la marque (sans texte) */
    markOnly?: boolean
    /** hauteur de la marque en px */
    size?: number
  }>(),
  { variant: 'dark', markOnly: false, size: 34 },
)
</script>

<template>
  <span class="logo" :class="variant">
    <svg
      class="mark"
      :width="size * 1.2"
      :height="size"
      viewBox="0 0 48 40"
      fill="none"
      aria-hidden="true"
    >
      <polyline
        points="3,33 18,9 30,25"
        stroke="var(--gold)"
        stroke-width="5"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
      <polyline
        points="18,25 30,9 45,33"
        stroke="var(--navy)"
        class="peak-navy"
        stroke-width="5"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </svg>
    <span v-if="!markOnly" class="wordmark">
      <strong>LDMS</strong>
      <small>LOUANGE DIVINE Multiservices</small>
    </span>
  </span>
</template>

<style scoped>
.logo {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}
.mark {
  flex-shrink: 0;
}
/* Sur fond marine, le pic « marine » doit rester visible → on le passe en clair */
.logo.light .peak-navy {
  stroke: #f4f6fb;
}
.wordmark {
  display: flex;
  flex-direction: column;
  line-height: 1.05;
}
.wordmark strong {
  font-size: 1.15rem;
  font-weight: 800;
  letter-spacing: 0.04em;
}
.wordmark small {
  font-size: 0.56rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  margin-top: 2px;
}
.logo.dark .wordmark strong {
  color: var(--navy);
}
.logo.dark .wordmark small {
  color: var(--gold-600);
}
.logo.light .wordmark strong {
  color: #ffffff;
}
.logo.light .wordmark small {
  color: var(--gold);
}
</style>
