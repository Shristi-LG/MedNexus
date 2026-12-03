<template>
  <div class="dashboard">
    <ToastNotification v-if="toast" :message="toast.message" :type="toast.type" @close="toast = null" />

    <div v-if="busy" class="loading-overlay">
      <div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>
    </div>

    <!-- Treatment history -->
    <div v-if="modal === 'history'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content wide card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Treatment History</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <div class="card-body">
          <div v-if="history.items.length === 0" class="text-center text-muted">
            No completed visits{{ visitFilter ? ' of this type' : '' }} yet.
          </div>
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
              <p v-else class="text-muted mb-0">No record was written for this visit.</p>
            </div>
          </div>
          <Pager :page="history.page" :per-page="history.per_page" :total="history.total" @change="loadHistory" />
        </div>
      </div>
    </div>

    <!-- Doctor profile -->
    <div v-if="modal === 'doctor'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Doctor Profile</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <div class="card-body">
          <div class="text-center mb-3">
            <h4 class="mb-0">{{ selectedDoctor.full_name }}</h4>
            <p v-if="selectedDoctor.specialization" class="text-primary mb-0 fw-semibold">{{ selectedDoctor.specialization }}</p>
            <p class="text-muted mb-0">{{ selectedDoctor.department.name }} Department</p>
          </div>
          <hr>
          <div class="profile-details">
            <div class="mb-3"><strong>About</strong><p>{{ selectedDoctor.bio || '—' }}</p></div>
            <div class="mb-3"><strong>Education</strong><p>{{ selectedDoctor.education || '—' }}</p></div>
            <div class="mb-3"><strong>Experience</strong><p>{{ selectedDoctor.experience_years ?? '—' }} years</p></div>
            <div class="mb-3"><strong>Appointment length</strong><p>{{ selectedDoctor.slot_minutes }} minutes</p></div>
          </div>
          <div class="d-flex justify-content-end gap-2 mt-4">
            <button class="btn btn-secondary" @click="modal = null">Close</button>
            <button class="btn btn-primary" @click="openSlots(selectedDoctor)">Book Appointment</button>
          </div>
        </div>
      </div>
    </div>

    <!-- Edit profile -->
    <div v-if="modal === 'profile'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Edit Profile</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="saveProfile">
          <div class="mb-3">
            <label class="form-label" for="p-name">Full name</label>
            <input id="p-name" v-model.trim="profileForm.full_name" class="form-control" required maxlength="120" />
          </div>
          <div class="mb-3">
            <label class="form-label">Email</label>
            <input class="form-control" :value="user?.email" disabled />
          </div>
          <div class="row">
            <div class="col-md-6 mb-3">
              <label class="form-label" for="p-phone">Phone</label>
              <input id="p-phone" v-model.trim="profileForm.phone" class="form-control" placeholder="+91 98765 43210" />
            </div>
            <div class="col-md-6 mb-3">
              <label class="form-label" for="p-dob">Date of birth</label>
              <input id="p-dob" v-model="profileForm.date_of_birth" type="date" class="form-control" :max="today" />
            </div>
            <div class="col-md-6 mb-3">
              <label class="form-label" for="p-gender">Gender</label>
              <select id="p-gender" v-model="profileForm.gender" class="form-select">
                <option value="">Not specified</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
                <option value="prefer_not_to_say">Prefer not to say</option>
              </select>
            </div>
            <div class="col-md-6 mb-3">
              <label class="form-label" for="p-blood">Blood group</label>
              <select id="p-blood" v-model="profileForm.blood_group" class="form-select">
                <option value="">Not specified</option>
                <option v-for="g in BLOOD_GROUPS" :key="g" :value="g">{{ g }}</option>
              </select>
            </div>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-secondary" @click="modal = null">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="busy">Save</button>
          </div>
        </form>
      </div>
    </div>

    <nav class="top-nav">
      <div class="container-fluid d-flex align-items-center">
        <div class="d-flex align-items-center" style="flex: 1"><span class="nav-title ms-2">Patients' Dashboard</span></div>
        <div class="nav-center"><img :src="logo" alt="logo" class="logo-img" /></div>
        <div class="d-flex align-items-center justify-content-end" style="flex: 1">
          <span class="user-name me-3">Welcome, {{ user?.full_name || 'Patient' }}</span>
          <a href="#" class="nav-link me-2" @click.prevent="openProfile">Edit Profile</a>
          <span class="nav-divider">|</span>
          <button class="logout-btn ms-2" @click="emit('logout')">Logout</button>
        </div>
      </div>
    </nav>

    <main class="container-fluid mt-4 main-content">
      <!-- Dashboard -->
      <div v-if="page === 'dashboard'">
        <div class="row">
          <div class="col-lg-6 mb-4">
            <div class="card shadow-sm h-100">
              <div class="card-body d-flex flex-column justify-content-between text-center">
                <div>
                  <h5 class="fw-bold mb-1">Treatment History</h5>
                  <p class="text-muted">Your completed visits with diagnoses and prescriptions.</p>
                </div>
                <div class="d-flex gap-2 align-items-center mt-3">
                  <select v-model="visitFilter" class="form-select form-select-sm" aria-label="Visit type">
                    <option value="">All visit types</option>
                    <option v-for="t in VISIT_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
                  </select>
                  <button class="btn btn-view text-nowrap" @click="openHistory">View History</button>
                </div>
              </div>
            </div>
          </div>
          <div class="col-lg-6 mb-4">
            <div class="card shadow-sm h-100">
              <div class="card-body d-flex flex-column justify-content-between text-center">
                <div>
                  <h5 class="fw-bold mb-1">Export Treatment History</h5>
                  <p class="text-muted">Download your records as a CSV file (uses the same filter).</p>
                </div>
                <div class="mt-3">
                  <button class="btn btn-create" :disabled="exporting" @click="exportHistory">
                    <span v-if="exporting" class="spinner-border spinner-border-sm me-1"></span>
                    {{ exporting ? 'Preparing…' : 'Export as CSV' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="card shadow-sm mb-4">
          <div class="card-header"><h5 class="mb-0">Browse Departments</h5></div>
          <div class="card-body">
            <table class="table table-hover align-middle">
              <tbody>
                <tr v-if="departments.length === 0"><td class="text-center text-muted">No departments available.</td></tr>
                <tr v-for="dept in departments" :key="dept.id">
                  <td>
                    <h6 class="mb-0">{{ dept.name }}</h6>
                    <small class="text-muted">{{ dept.doctor_count }} doctor{{ dept.doctor_count === 1 ? '' : 's' }}</small>
                  </td>
                  <td class="text-end"><button class="btn btn-sm btn-view" @click="openDepartment(dept)">View Doctors</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <div class="card shadow-sm mb-4">
          <div class="card-header"><h5 class="mb-0">Upcoming Appointments</h5></div>
          <div class="card-body table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr><th>Doctor</th><th>Department</th><th>Date</th><th>Time</th><th>Visit type</th><th class="text-end">Actions</th></tr>
              </thead>
              <tbody>
                <tr v-if="upcoming.length === 0"><td colspan="6" class="text-center text-muted">No upcoming appointments.</td></tr>
                <tr v-for="appt in upcoming" :key="appt.id">
                  <td>{{ appt.doctor.full_name }}</td>
                  <td>{{ appt.doctor.department }}</td>
                  <td>{{ formatDate(appt.starts_at) }}</td>
                  <td>{{ formatTime(appt.starts_at) }} – {{ formatTime(appt.ends_at) }}</td>
                  <td>{{ visitTypeLabel(appt.visit_type) }}</td>
                  <td class="text-end"><button class="btn btn-sm btn-delete" @click="cancel(appt)">Cancel</button></td>
                </tr>
              </tbody>
            </table>
            <p class="text-muted small mb-0">Appointments can be cancelled up to 2 hours before they start.</p>
          </div>
        </div>
      </div>

      <!-- Department doctors -->
      <div v-if="page === 'department'" class="card shadow-sm">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Department of {{ selectedDepartment.name }}</h5>
          <button class="btn-back" @click="page = 'dashboard'">&larr; Back to Dashboard</button>
        </div>
        <div class="card-body">
          <div class="info-panel mb-4">
            <h6 class="fw-bold">Overview</h6>
            <p>{{ selectedDepartment.description || 'No description available for this department.' }}</p>
          </div>
          <table class="table table-hover align-middle">
            <thead><tr><th>Doctor</th><th>Specialization</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <tr v-if="doctors.length === 0"><td colspan="3" class="text-center text-muted">No doctors in this department yet.</td></tr>
              <tr v-for="doctor in doctors" :key="doctor.id">
                <td>{{ doctor.full_name }}</td>
                <td>{{ doctor.specialization || '—' }}</td>
                <td class="text-end">
                  <button class="btn btn-sm btn-view-profile me-2" @click="selectedDoctor = doctor; modal = 'doctor'">View Profile</button>
                  <button class="btn btn-sm btn-create" @click="openSlots(doctor)">Check Availability</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Slots -->
      <div v-if="page === 'slots'" class="card shadow-sm">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Book with {{ selectedDoctor.full_name }}</h5>
          <button class="btn-back" @click="page = 'department'">&larr; Back to Doctors</button>
        </div>
        <div class="card-body">
          <p class="text-muted small">Free {{ selectedDoctor.slot_minutes }}-minute slots for the next 14 days, in your local time.</p>
          <div v-if="Object.keys(slotsByDay).length === 0" class="text-center text-muted py-4">
            No free slots in the next 14 days.
          </div>
          <div v-for="(daySlots, day) in slotsByDay" :key="day" class="mb-4">
            <h6 class="mb-3">{{ formatDate(daySlots[0].starts_at, { weekday: 'long', month: 'long' }) }}</h6>
            <div class="slot-grid">
              <button
                v-for="slot in daySlots"
                :key="slot.starts_at"
                class="btn fw-semibold"
                :class="selectedSlot === slot.starts_at ? 'btn-primary' : 'btn-outline-primary'"
                @click="selectedSlot = slot.starts_at"
              >
                {{ formatTime(slot.starts_at) }}
              </button>
            </div>
          </div>
          <hr class="my-4">
          <div class="d-flex justify-content-end align-items-center gap-3 flex-wrap">
            <label class="form-label mb-0" for="visit-type">Visit type</label>
            <select id="visit-type" v-model="bookingVisitType" class="form-select w-auto">
              <option v-for="t in VISIT_TYPES" :key="t.value" :value="t.value">{{ t.label }}</option>
            </select>
            <button class="btn btn-lg btn-success" :disabled="!selectedSlot || busy" @click="book">Book Selected Slot</button>
          </div>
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
import { api, downloadFile, errorMessage } from '../api/client'
import { VISIT_TYPES, formatDate, formatDateTime, formatTime, localDateKey, visitTypeLabel } from '../utils/format'

const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

const props = defineProps({ user: Object })
const emit = defineEmits(['logout', 'update:user'])

const page = ref('dashboard') // dashboard | department | slots
const modal = ref(null) // history | doctor | profile
const busy = ref(false)
const exporting = ref(false)
const toast = ref(null)
const today = localDateKey(new Date())

const departments = ref([])
const upcoming = ref([])
const doctors = ref([])
const slots = ref([])
const history = ref({ items: [], page: 1, per_page: 10, total: 0 })

const selectedDepartment = ref(null)
const selectedDoctor = ref(null)
const selectedSlot = ref(null)
const bookingVisitType = ref('consultation')
const visitFilter = ref('')
const profileForm = ref({})

const slotsByDay = computed(() => {
  const groups = {}
  for (const slot of slots.value) (groups[localDateKey(slot.starts_at)] ||= []).push(slot)
  return groups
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

async function loadDashboard() {
  const [depts, appts] = await Promise.all([
    api.get('/departments'),
    api.get('/appointments', { status: 'booked', from: new Date().toISOString(), per_page: 50 }),
  ])
  departments.value = depts
  upcoming.value = appts.items
}

async function loadHistory(targetPage = 1) {
  history.value = await run(() =>
    api.get(`/patients/${props.user.id}/history`, {
      visit_type: visitFilter.value,
      page: targetPage,
      per_page: history.value.per_page,
    }),
  )
}

async function openHistory() {
  try {
    await loadHistory(1)
    modal.value = 'history'
  } catch {
    /* toast shown */
  }
}

async function exportHistory() {
  exporting.value = true
  try {
    let job = await api.post(`/patients/${props.user.id}/history/export`, {
      visit_type: visitFilter.value || null,
    })
    // The job may finish later (it moves to a background worker); poll until done.
    for (let i = 0; i < 30 && ['pending', 'running'].includes(job.status); i++) {
      await new Promise((resolve) => setTimeout(resolve, 1000))
      job = await api.get(`/exports/${job.job_id}`)
    }
    if (job.status !== 'done') throw new Error(job.error || 'The export is taking longer than expected. Try again shortly.')
    if (job.row_count === 0) {
      notify('There are no completed visits to export for this filter.', 'danger')
      return
    }
    await downloadFile(job.download_url, 'treatment_history.csv')
    notify(`Exported ${job.row_count} visit${job.row_count === 1 ? '' : 's'}.`)
  } catch (error) {
    if (error.status !== 401) notify(errorMessage(error), 'danger')
  } finally {
    exporting.value = false
  }
}

async function openDepartment(dept) {
  try {
    doctors.value = await run(() => api.get(`/departments/${dept.id}/doctors`))
    selectedDepartment.value = dept
    page.value = 'department'
  } catch {
    /* toast shown */
  }
}

async function openSlots(doctor) {
  try {
    slots.value = await run(() => api.get(`/doctors/${doctor.id}/slots`))
    selectedDoctor.value = doctor
    selectedSlot.value = null
    bookingVisitType.value = 'consultation'
    modal.value = null
    page.value = 'slots'
  } catch {
    /* toast shown */
  }
}

async function book() {
  try {
    const appt = await run(() =>
      api.post('/appointments', {
        doctor_id: selectedDoctor.value.id,
        starts_at: selectedSlot.value,
        visit_type: bookingVisitType.value,
      }),
    )
    notify(`Booked with ${appt.doctor.full_name} on ${formatDateTime(appt.starts_at)}.`)
    page.value = 'dashboard'
    await loadDashboard()
  } catch (error) {
    // Someone else took the slot: refresh the list so it disappears.
    if (error.code === 'slot_taken') slots.value = await api.get(`/doctors/${selectedDoctor.value.id}/slots`)
  }
}

async function cancel(appt) {
  if (!confirm(`Cancel your appointment with ${appt.doctor.full_name} on ${formatDateTime(appt.starts_at)}?`)) return
  try {
    await run(() => api.post(`/appointments/${appt.id}/cancel`))
    notify('Appointment cancelled.')
    await loadDashboard()
  } catch {
    /* toast shown */
  }
}

async function openProfile() {
  try {
    const me = await run(() => api.get('/patients/me'))
    profileForm.value = {
      full_name: me.full_name,
      phone: me.phone || '',
      date_of_birth: me.date_of_birth || '',
      gender: me.gender || '',
      blood_group: me.blood_group || '',
    }
    modal.value = 'profile'
  } catch {
    /* toast shown */
  }
}

async function saveProfile() {
  const f = profileForm.value
  try {
    const me = await run(() =>
      api.patch('/patients/me', {
        full_name: f.full_name,
        phone: f.phone || null,
        date_of_birth: f.date_of_birth || null,
        gender: f.gender || null,
        blood_group: f.blood_group || null,
      }),
    )
    emit('update:user', { ...props.user, full_name: me.full_name })
    notify('Profile updated.')
    modal.value = null
  } catch {
    /* toast shown */
  }
}

onMounted(() => run(loadDashboard).catch(() => {}))
</script>

<style scoped>
.slot-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
  gap: 0.75rem;
}
.pre-line {
  white-space: pre-line;
}
</style>
