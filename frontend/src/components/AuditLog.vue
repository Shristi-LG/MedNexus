<template>
  <div class="card shadow-sm">
    <div class="card-header d-flex justify-content-between align-items-center">
      <h5 class="mb-0">Audit Log</h5>
      <span class="text-muted small">{{ total }} entries</span>
    </div>
    <div class="card-body">
      <form class="row g-2 align-items-end mb-3" @submit.prevent="search(1)">
        <div class="col-md-2">
          <label class="form-label small mb-1">Actor ID</label>
          <input v-model.trim="filters.actor_id" type="number" min="1" class="form-control form-control-sm" />
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1">Patient ID</label>
          <input v-model.trim="filters.patient_id" type="number" min="1" class="form-control form-control-sm" />
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1">Action</label>
          <select v-model="filters.action" class="form-select form-select-sm">
            <option value="">Any</option>
            <option v-for="a in ACTIONS" :key="a.value" :value="a.value">{{ a.label }}</option>
          </select>
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1">Outcome</label>
          <select v-model="filters.outcome" class="form-select form-select-sm">
            <option value="">Any</option>
            <option value="success">Success</option>
            <option value="denied">Denied</option>
          </select>
        </div>
        <div class="col-md-1">
          <label class="form-label small mb-1">From</label>
          <input v-model="filters.from" type="date" class="form-control form-control-sm" />
        </div>
        <div class="col-md-1">
          <label class="form-label small mb-1">To</label>
          <input v-model="filters.to" type="date" class="form-control form-control-sm" />
        </div>
        <div class="col-md-2 d-flex gap-2">
          <button type="submit" class="btn btn-sm btn-create flex-fill" :disabled="loading">Search</button>
          <button type="button" class="btn btn-sm btn-secondary flex-fill" :disabled="loading" @click="reset">Reset</button>
        </div>
      </form>

      <div v-if="error" class="alert alert-danger py-2 small">{{ error }}</div>

      <div class="table-responsive">
        <table class="table table-hover align-middle small">
          <thead>
            <tr>
              <th>When (UTC)</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Resource</th>
              <th>Patient</th>
              <th>Outcome</th>
              <th>Details</th>
              <th>IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!loading && items.length === 0">
              <td colspan="8" class="text-center text-muted">No audit entries match these filters.</td>
            </tr>
            <tr v-for="e in items" :key="e.id">
              <td class="text-nowrap">{{ formatTime(e.occurred_at) }}</td>
              <td>
                <span v-if="e.actor_id">{{ e.actor_name || 'User' }} <span class="text-muted">#{{ e.actor_id }} · {{ e.actor_role }}</span></span>
                <span v-else class="text-muted">anonymous</span>
              </td>
              <td><code>{{ e.action }}</code></td>
              <td>
                <span v-if="e.resource_type">{{ e.resource_type }}<span v-if="e.resource_id"> #{{ e.resource_id }}</span></span>
              </td>
              <td>
                <span v-if="e.patient_id">{{ e.patient_name || 'Patient' }} <span class="text-muted">#{{ e.patient_id }}</span></span>
              </td>
              <td>
                <span class="badge" :class="e.outcome === 'denied' ? 'bg-danger' : 'bg-success'">{{ e.outcome }}</span>
              </td>
              <td class="details-cell"><code v-if="hasDetails(e)">{{ JSON.stringify(e.details) }}</code></td>
              <td class="text-muted">{{ e.ip_address }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="d-flex justify-content-between align-items-center">
        <span class="text-muted small">Page {{ page }} of {{ pageCount }}</span>
        <div class="d-flex gap-2">
          <button class="btn btn-sm btn-secondary" :disabled="loading || page <= 1" @click="search(page - 1)">Previous</button>
          <button class="btn btn-sm btn-secondary" :disabled="loading || page >= pageCount" @click="search(page + 1)">Next</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'

const emit = defineEmits(['logout'])

const API = 'http://127.0.0.1:8000'
const PER_PAGE = 20
const ACTIONS = [
  { value: 'history.view', label: 'History viewed' },
  { value: 'history.export', label: 'History exported' },
  { value: 'record.update', label: 'Record updated' },
  { value: 'appointment.*', label: 'Appointment changes' },
  { value: 'user.*', label: 'User management' },
  { value: 'auth.*', label: 'Sign-in and access' },
]

const emptyFilters = () => ({ actor_id: '', patient_id: '', action: '', outcome: '', from: '', to: '' })
const filters = ref(emptyFilters())
const items = ref([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref('')

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / PER_PAGE)))

function buildQuery(targetPage) {
  const f = filters.value
  const params = new URLSearchParams({ page: targetPage, per_page: PER_PAGE })
  if (f.actor_id) params.set('actor_id', f.actor_id)
  if (f.patient_id) params.set('patient_id', f.patient_id)
  if (f.action) params.set('action', f.action)
  if (f.outcome) params.set('outcome', f.outcome)
  // Date inputs are whole days in UTC.
  if (f.from) params.set('from', `${f.from}T00:00:00Z`)
  if (f.to) params.set('to', `${f.to}T23:59:59Z`)
  return params.toString()
}

async function search(targetPage = 1) {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch(`${API}/api/admin/audit-logs?${buildQuery(targetPage)}`, {
      headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
    })
    if (response.status === 401) {
      emit('logout')
      return
    }
    const data = await response.json()
    if (!response.ok) throw new Error((data.error && data.error.message) || 'Could not load the audit log')
    items.value = data.items
    total.value = data.total
    page.value = data.page
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function reset() {
  filters.value = emptyFilters()
  search(1)
}

function hasDetails(entry) {
  return entry.details && Object.keys(entry.details).length > 0
}

function formatTime(iso) {
  if (!iso) return '—'
  return new Intl.DateTimeFormat('en-IN', {
    year: 'numeric', month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
    timeZone: 'UTC',
  }).format(new Date(iso))
}

onMounted(() => search(1))
</script>

<style scoped>
.details-cell code {
  font-size: 0.75rem;
  white-space: pre-wrap;
  word-break: break-word;
}
.btn-create {
  background-color: #4f46e5;
  color: #fff;
  border: none;
}
.btn-create:hover {
  background-color: #4338ca;
  color: #fff;
}
</style>
