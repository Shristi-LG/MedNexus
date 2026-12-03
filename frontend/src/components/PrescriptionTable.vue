<template>
  <div>
    <p class="mb-1"><strong>Prescription:</strong> <span v-if="!items.length" class="text-muted">none</span></p>
    <table v-if="items.length" class="table table-sm compact small mb-0">
      <thead>
        <tr><th>Medicine</th><th>Dosage</th><th>Frequency</th><th>Days</th><th>Instructions</th></tr>
      </thead>
      <tbody>
        <tr v-for="(item, i) in items" :key="item.id ?? i">
          <td>{{ item.medicine }}</td>
          <td>{{ item.dosage || '—' }}</td>
          <td>{{ item.frequency || '—' }}</td>
          <td>{{ item.duration_days ?? '—' }}</td>
          <td>{{ item.instructions || '—' }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
defineProps({ items: { type: Array, default: () => [] } })
</script>
