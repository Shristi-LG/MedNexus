<template>
  <div class="dashboard">
    <ToastNotification v-if="toast" :message="toast.message" :type="toast.type" @close="toast = null" />

    <div v-if="busy" class="loading-overlay">
      <div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>
    </div>

    <!-- Medical record -->
    <div v-if="modal === 'record'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content wide card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Medical Record</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="saveRecord">
          <div class="info-panel d-flex justify-content-between flex-wrap gap-2 mb-3">
            <span><strong>Patient:</strong> {{ editing.patient.full_name }}</span>
            <span><strong>Visit:</strong> {{ formatDateTime(editing.starts_at) }}</span>
            <span><strong>Type:</strong> {{ visitTypeLabel(editing.visit_type) }}</span>
          </div>
          <div class="mb-3">
            <label class="form-label" for="r-diagnosis">Diagnosis <span class="text-danger">*</span></label>
            <textarea id="r-diagnosis" v-model="recordForm.diagnosis" class="form-control" rows="2" required maxlength="2000"></textarea>
          </div>
          <div class="mb-3">
            <label class="form-label" for="r-notes">Treatment notes</label>
            <textarea id="r-notes" v-model="recordForm.treatment_notes" class="form-control" rows="3" maxlength="10000"></textarea>
          </div>

          <div class="d-flex justify-content-between align-items-center mb-2">
            <label class="form-label mb-0">Prescription</label>
            <button type="button" class="btn btn-sm btn-outline-primary" :disabled="recordForm.items.length >= 30" @click="addItem">+ Add medicine</button>
          </div>
          <p v-if="recordForm.items.length === 0" class="text-muted small">No medicines prescribed.</p>
          <div v-for="(item, i) in recordForm.items" :key="i" class="row g-2 align-items-center mb-2">
            <div class="col-md-3"><input v-model="item.medicine" class="form-control form-control-sm" placeholder="Medicine *" required maxlength="200" /></div>
            <div class="col-md-2"><input v-model="item.dosage" class="form-control form-control-sm" placeholder="Dosage" maxlength="100" /></div>
            <div class="col-md-2"><input v-model="item.frequency" class="form-control form-control-sm" placeholder="Frequency" maxlength="100" /></div>
            <div class="col-md-1"><input v-model.number="item.duration_days" type="number" min="1" max="365" class="form-control form-control-sm" placeholder="Days" /></div>
            <div class="col-md-3"><input v-model="item.instructions" class="form-control form-control-sm" placeholder="Instructions" maxlength="500" /></div>
            <div class="col-md-1 text-end">
              <button type="button" class="btn btn-sm btn-outline-danger" aria-label="Remove medicine" @click="recordForm.items.splice(i, 1)">&times;</button>
            </div>
          </div>

          <div class="d-flex justify-content-end gap-2 mt-4">
            <button type="button" class="btn btn-secondary" @click="modal = null">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="busy">Save Record</button>
          </div>
        </form>
      </div>
    </div>

    <!-- Patient history -->
    <div v-if="modal === 'history'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content wide card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">History of {{ historyPatient.full_name }}</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <div class="card-body">
          <div v-if="history.items.length === 0" class="text-center text-muted">No completed visits yet.</div>
          <div v-for="visit in history.items" :key="visit.id" class="history-record card mb-3">
            <div class="card-body">
              <div class="d-flex justify-content-between flex-wrap gap-2">
                <h6 class="text-primary mb-1">{{ visit.doctor.full_name }} ({{ visit.doctor.department }})</h6>
                <span class="badge bg-info text-dark">{{ visitTypeLabel(visit.visit_type) }}</span>
              </div>
              <p class="text-muted small mb-2">{{ formatDateTime(visit.starts_at) }}</p>
              <template v-if="visit.record">
                <p class="mb-1"><strong>Diagnosis:</strong> {{ visit.record.diagnosis }}</p>
                <p v-if="visit.record.treatment_notes" class="mb-1 pre-line"><strong>Notes:</strong> {{ visit.record.treatment_notes }}</p>
                <PrescriptionTable :items="visit.record.prescription_items" />
              </template>
            </div>
          </div>
          <Pager :page="history.page" :per-page="history.per_page" :total="history.total" @change="loadHistory" />
        </div>
      </div>
    </div>

    <!-- Profile -->
    <div v-if="modal === 'profile'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Edit Your Profile</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="saveProfile">
          <div class="mb-3">
            <label class="form-label" for="d-name">Your name</label>
            <input id="d-name" v-model.trim="profileForm.full_name" class="form-control" required maxlength="120" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="d-spec">Specialization</label>
            <input id="d-spec" v-model="profileForm.specialization" class="form-control" maxlength="200" />
          </div>
          <div class="row">
            <div class="col-md-6 mb-3">
              <label class="form-label" for="d-exp">Years of experience</label>
              <input id="d-exp" v-model.number="profileForm.experience_years" type="number" min="0" max="70" class="form-control" />
            </div>
            <div class="col-md-6 mb-3">
              <label class="form-label" for="d-slot">Appointment length</label>
              <select id="d-slot" v-model.number="profileForm.slot_minutes" class="form-select">
                <option v-for="m in SLOT_LENGTHS" :key="m" :value="m">{{ m }} minutes</option>
              </select>
            </div>
          </div>
          <div class="mb-3">
            <label class="form-label" for="d-edu">Education / qualifications</label>
            <input id="d-edu" v-model="profileForm.education" class="form-control" placeholder="e.g. MBBS, MD" maxlength="500" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="d-bio">Biography</label>
            <textarea id="d-bio" v-model="profileForm.bio" class="form-control" rows="4" maxlength="4000"></textarea>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-secondary" @click="modal = null">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="busy">Save Profile</button>
          </div>
        </form>
      </div>
    </div>

    <nav class="top-nav">
      <div class="container-fluid d-flex align-items-center">
        <div class="d-flex align-items-center" style="flex: 1"><span class="nav-title ms-2">Doctors' Dashboard</span></div>
        <div class="nav-center"><img :src="logo" alt="logo" class="logo-img" /></div>
        <div class="d-flex align-items-center justify-content-end" style="flex: 1">
          <span class="user-name me-3">Welcome, {{ user?.full_name || 'Doctor' }}</span>
          <a href="#" class="nav-link me-2" @click.prevent="openProfile">Edit Profile</a>
          <span class="nav-divider">|</span>
          <button class="logout-btn ms-2" @click="emit('logout')">Logout</button>
        </div>
      </div>
    </nav>

    <main class="container-fluid mt-4 main-content">
      <div class="row">
        <div class="col-md-4 mb-4">
          <div class="stat-card">
            <div><div class="stat-card-title">Open Appointments</div><div class="stat-card-value">{{ open.length }}</div></div>
            <div class="stat-card-icon">📅</div>
          </div>
        </div>
        <div class="col-md-4 mb-4">
          <div class="stat-card">
            <div><div class="stat-card-title">Patients</div><div class="stat-card-value">{{ patients.length }}</div></div>
            <div class="stat-card-icon">👤</div>
          </div>
        </div>
        <div class="col-md-4 mb-4">
          <div class="stat-card">
            <div><div class="stat-card-title">Availability Blocks</div><div class="stat-card-value">{{ blocks.length }}</div></div>
            <div class="stat-card-icon">🕒</div>
          </div>
        </div>
      </div>

      <!-- Availability -->
      <div class="card shadow-sm mb-4">
        <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">
          <h5 class="mb-0">Your Availability</h5>
          <span class="text-muted small">Patients book {{ slotMinutes }}-minute slots inside these blocks (shown in your local time).</span>
        </div>
        <div class="card-body">
          <form class="row g-2 align-items-end mb-3" @submit.prevent="addBlock">
            <div class="col-md-3">
              <label class="form-label small mb-1" for="b-date">Date</label>
              <input id="b-date" v-model="blockForm.date" type="date" class="form-control form-control-sm" :min="today" required />
            </div>
            <div class="col-md-3">
              <label class="form-label small mb-1" for="b-start">From</label>
              <input id="b-start" v-model="blockForm.start" type="time" class="form-control form-control-sm" required />
            </div>
            <div class="col-md-3">
              <label class="form-label small mb-1" for="b-end">To</label>
              <input id="b-end" v-model="blockForm.end" type="time" class="form-control form-control-sm" required />
            </div>
            <div class="col-md-3">
              <button type="submit" class="btn btn-sm btn-create w-100" :disabled="busy">Add Block</button>
            </div>
          </form>
          <table class="table table-hover align-middle">
            <thead><tr><th>Date</th><th>Time</th><th>Booked</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <tr v-if="blocks.length === 0"><td colspan="4" class="text-center text-muted">No upcoming availability. Add a block so patients can book.</td></tr>
              <tr v-for="block in blocks" :key="block.id">
                <td>{{ formatDate(block.starts_at, { weekday: 'short' }) }}</td>
                <td>{{ formatTime(block.starts_at) }} – {{ formatTime(block.ends_at) }}</td>
                <td>{{ block.booked }}</td>
                <td class="text-end">
                  <button class="btn btn-sm btn-delete" :disabled="block.booked > 0" :title="block.booked ? 'Blocks with bookings cannot be removed' : ''" @click="removeBlock(block)">Remove</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Appointments -->
      <div class="card shadow-sm mb-4">
        <div class="card-header"><h5 class="mb-0">Open Appointments</h5></div>
        <div class="card-body table-responsive">
          <table class="table table-hover align-middle">
            <thead><tr><th>Patient</th><th>Date &amp; time</th><th>Visit type</th><th>Record</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <tr v-if="open.length === 0"><td colspan="5" class="text-center text-muted">No open appointments.</td></tr>
              <tr v-for="appt in open" :key="appt.id">
                <td>{{ appt.patient.full_name }}</td>
                <td>{{ formatDateTime(appt.starts_at) }}</td>
                <td>{{ visitTypeLabel(appt.visit_type) }}</td>
                <td>
                  <span class="badge" :class="appt.has_record ? 'bg-success' : 'bg-secondary'">{{ appt.has_record ? 'Written' : 'Missing' }}</span>
                </td>
                <td class="text-end text-nowrap">
                  <button class="btn btn-sm btn-edit me-1" @click="openRecord(appt)">{{ appt.has_record ? 'Edit Record' : 'Write Record' }}</button>
                  <button class="btn btn-sm btn-view me-1" @click="openHistory(appt.patient)">History</button>
                  <button class="btn btn-sm btn-create" :disabled="!appt.has_record" :title="appt.has_record ? '' : 'Write the record first'" @click="complete(appt)">Complete</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Patients -->
      <div class="card shadow-sm mb-4">
        <div class="card-header"><h5 class="mb-0">Your Patients</h5></div>
        <div class="card-body">
          <table class="table table-hover align-middle">
            <thead><tr><th>Patient</th><th>Visits</th><th class="text-end">History</th></tr></thead>
            <tbody>
              <tr v-if="patients.length === 0"><td colspan="3" class="text-center text-muted">No patients yet.</td></tr>
              <tr v-for="p in patients" :key="p.id">
                <td>{{ p.full_name }}</td>
                <td>{{ p.visits }}</td>
                <td class="text-end"><button class="btn btn-sm btn-view" @click="openHistory(p)">View</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import logo from '../assets/Logo.png'
import ToastNotification from './ToastNotification.vue'
import Pager from './Pager.vue'
import PrescriptionTable from './PrescriptionTable.vue'
import { api, errorMessage } from '../api/client'
import { formatDate, formatDateTime, formatTime, localDateKey, localToIso, visitTypeLabel } from '../utils/format'

const SLOT_LENGTHS = [10, 15, 20, 30, 45, 60]
const ITEM_FIELDS = ['medicine', 'dosage', 'frequency', 'duration_days', 'instructions']

const props = defineProps({ user: Object })
const emit = defineEmits(['logout', 'update:user'])

const modal = ref(null) // record | history | profile
const busy = ref(false)
const toast = ref(null)
const today = localDateKey(new Date())

const appointments = ref([]) // booked and completed
const blocks = ref([])
const slotMinutes = ref(props.user?.doctor?.slot_minutes || 30)
const editing = ref(null)
const recordForm = ref({ diagnosis: '', treatment_notes: '', items: [] })
const historyPatient = ref(null)
const history = ref({ items: [], page: 1, per_page: 10, total: 0 })
const profileForm = ref({})
const blockForm = ref({ date: today, start: '09:00', end: '13:00' })

const open = computed(() => appointments.value.filter((a) => a.status === 'booked'))
const patients = computed(() => {
  const byId = new Map()
  for (const a of appointments.value) {
    const entry = byId.get(a.patient.id) || { ...a.patient, visits: 0 }
    entry.visits += 1
    byId.set(a.patient.id, entry)
  }
  return [...byId.values()].sort((a, b) => a.full_name.localeCompare(b.full_name))
})

function notify(message, type = 'success') {
  toast.value = { message, type }
}

/** Run an API call with the loading overlay; show errors as a toast. */
async function run(fn) {
  busy.value = true
  try {
    return await fn()
  } catch (error) {
    if (error.status !== 401) notify(errorMessage(error), 'danger')
    throw error
  } finally {
    busy.value = false
  }
}

async function loadAppointments() {
  const [booked, completed] = await Promise.all([
    api.get('/appointments', { status: 'booked', per_page: 100 }),
    api.get('/appointments', { status: 'completed', per_page: 100 }),
  ])
  appointments.value = [...booked.items, ...completed.items]
}

async function loadBlocks() {
  blocks.value = await api.get('/doctors/me/availability')
}

async function addBlock() {
  const { date, start, end } = blockForm.value
  if (end <= start) {
    notify('The end time must be after the start time.', 'danger')
    return
  }
  try {
    await run(() => api.post('/doctors/me/availability', { starts_at: localToIso(date, start), ends_at: localToIso(date, end) }))
    notify('Availability added.')
    await loadBlocks()
  } catch {
    /* toast shown */
  }
}

async function removeBlock(block) {
  if (!confirm(`Remove availability on ${formatDate(block.starts_at)}, ${formatTime(block.starts_at)} – ${formatTime(block.ends_at)}?`)) return
  try {
    await run(() => api.delete(`/doctors/me/availability/${block.id}`))
    notify('Availability removed.')
    await loadBlocks()
  } catch {
    /* toast shown */
  }
}

function addItem() {
  recordForm.value.items.push({ medicine: '', dosage: '', frequency: '', duration_days: null, instructions: '' })
}

async function openRecord(appt) {
  editing.value = appt
  recordForm.value = { diagnosis: '', treatment_notes: '', items: [] }
  if (appt.has_record) {
    try {
      const record = await run(() => api.get(`/appointments/${appt.id}/record`))
      recordForm.value = {
        diagnosis: record.diagnosis,
        treatment_notes: record.treatment_notes || '',
        items: record.prescription_items.map((item) => Object.fromEntries(ITEM_FIELDS.map((f) => [f, item[f] ?? '']))),
      }
    } catch {
      return
    }
  }
  modal.value = 'record'
}

async function saveRecord() {
  const f = recordForm.value
  const body = {
    diagnosis: f.diagnosis.trim(),
    treatment_notes: f.treatment_notes.trim() || null,
    prescription_items: f.items.map((item) => ({
      medicine: item.medicine.trim(),
      dosage: item.dosage?.trim() || null,
      frequency: item.frequency?.trim() || null,
      duration_days: item.duration_days || null,
      instructions: item.instructions?.trim() || null,
    })),
  }
  try {
    await run(() => api.put(`/appointments/${editing.value.id}/record`, body))
    notify('Record saved.')
    modal.value = null
    await loadAppointments()
  } catch {
    /* toast shown; keep the modal open */
  }
}

async function complete(appt) {
  if (!confirm(`Mark the visit of ${appt.patient.full_name} as completed? The record can no longer be edited afterwards.`)) return
  try {
    await run(() => api.post(`/appointments/${appt.id}/complete`))
    notify('Appointment completed.')
    await loadAppointments()
  } catch {
    /* toast shown */
  }
}

async function loadHistory(targetPage = 1) {
  history.value = await run(() =>
    api.get(`/patients/${historyPatient.value.id}/history`, { page: targetPage, per_page: history.value.per_page }),
  )
}

async function openHistory(patient) {
  historyPatient.value = patient
  try {
    await loadHistory(1)
    modal.value = 'history'
  } catch {
    /* toast shown */
  }
}

async function openProfile() {
  try {
    const me = await run(() => api.get('/auth/me'))
    const d = me.doctor
    profileForm.value = {
      full_name: me.full_name,
      specialization: d.specialization || '',
      experience_years: d.experience_years,
      education: d.education || '',
      bio: d.bio || '',
      slot_minutes: d.slot_minutes,
    }
    modal.value = 'profile'
  } catch {
    /* toast shown */
  }
}

async function saveProfile() {
  const f = profileForm.value
  try {
    const doctor = await run(() =>
      api.patch('/doctors/me', {
        full_name: f.full_name,
        specialization: f.specialization || null,
        experience_years: f.experience_years === '' ? null : f.experience_years,
        education: f.education || null,
        bio: f.bio || null,
        slot_minutes: f.slot_minutes,
      }),
    )
    slotMinutes.value = doctor.slot_minutes
    emit('update:user', { ...props.user, full_name: doctor.full_name, doctor })
    notify('Profile updated.')
    modal.value = null
  } catch {
    /* toast shown */
  }
}

onMounted(() => run(() => Promise.all([loadAppointments(), loadBlocks()])).catch(() => {}))
</script>

<style scoped>
.pre-line {
  white-space: pre-line;
}
</style>
