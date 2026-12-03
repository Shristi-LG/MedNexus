<template>
  <div v-if="pageCount > 1" class="d-flex justify-content-between align-items-center">
    <span class="text-muted small">Page {{ page }} of {{ pageCount }} · {{ total }} total</span>
    <div class="d-flex gap-2">
      <button class="btn btn-sm btn-secondary" :disabled="page <= 1" @click="emit('change', page - 1)">Previous</button>
      <button class="btn btn-sm btn-secondary" :disabled="page >= pageCount" @click="emit('change', page + 1)">Next</button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, required: true },
  perPage: { type: Number, required: true },
  total: { type: Number, required: true },
})
const emit = defineEmits(['change'])
const pageCount = computed(() => Math.max(1, Math.ceil(props.total / props.perPage)))
</script>
