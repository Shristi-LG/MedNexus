<template>
  <div class="dashboard">
    <ToastNotification v-if="toast" :message="toast.message" :type="toast.type" @close="toast = null" />

    <div v-if="busy" class="loading-overlay">
      <div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>
    </div>

    <!-- Create doctor -->
    <div v-if="modal === 'createDoctor'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Add New Doctor</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="createDoctor">
          <div class="mb-3">
            <label class="form-label" for="c-name">Full name</label>
            <input id="c-name" v-model.trim="doctorForm.full_name" class="form-control" required maxlength="120" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="c-email">Email</label>
            <input id="c-email" v-model.trim="doctorForm.email" type="email" class="form-control" required />
          </div>
          <div class="mb-3">
            <label class="form-label" for="c-pass">Temporary password</label>
            <input id="c-pass" v-model="doctorForm.password" type="password" class="form-control" required minlength="8" autocomplete="new-password" />
          </div>
          <div class="row">
            <div class="col-md-6 mb-3">
              <label class="form-label" for="c-dept">Department</label>
              <select id="c-dept" v-model="doctorForm.department_id" class="form-select" required>
                <option v-for="d in departments" :key="d.id" :value="d.id">{{ d.name }}</option>
              </select>
            </div>
            <div class="col-md-6 mb-3">
              <label class="form-label" for="c-exp">Years of experience</label>
              <input id="c-exp" v-model.number="doctorForm.experience_years" type="number" min="0" max="70" class="form-control" />
            </div>
          </div>
          <div class="mb-3">
            <label class="form-label" for="c-spec">Specialization</label>
            <input id="c-spec" v-model.trim="doctorForm.specialization" class="form-control" maxlength="200" />
          </div>
          <div class="d-flex justify-content-end gap-2 mt-4">
            <button type="button" class="btn btn-secondary" @click="modal = null">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="busy">Add Doctor</button>
          </div>
        </form>
      </div>
    </div>

    <!-- Edit user -->
    <div v-if="modal === 'editUser'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Edit {{ editing.role === 'doctor' ? 'Doctor' : 'Patient' }}</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="saveUser">
          <div class="mb-3">
            <label class="form-label" for="e-name">Full name</label>
            <input id="e-name" v-model.trim="userForm.full_name" class="form-control" required maxlength="120" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="e-email">Email</label>
            <input id="e-email" v-model.trim="userForm.email" type="email" class="form-control" required />
          </div>
          <div class="mb-3">
            <label class="form-label" for="e-pass">New password</label>
            <input id="e-pass" v-model="userForm.password" type="password" class="form-control" minlength="8" autocomplete="new-password" placeholder="Leave blank to keep the current password" />
            <div class="form-text">Setting a password signs the user out everywhere.</div>
          </div>
          <div v-if="editing.role === 'doctor'" class="mb-3">
            <label class="form-label" for="e-dept">Department</label>
            <select id="e-dept" v-model="userForm.department_id" class="form-select">
              <option v-for="d in departments" :key="d.id" :value="d.id">{{ d.name }}</option>
            </select>
          </div>
          <div class="d-flex justify-content-end gap-2">
            <button type="button" class="btn btn-secondary" @click="modal = null">Cancel</button>
            <button type="submit" class="btn btn-primary" :disabled="busy">Save</button>
          </div>
        </form>
      </div>
    </div>

    <!-- Department -->
    <div v-if="modal === 'department'" class="modal-overlay" @click.self="modal = null">
      <div class="modal-content card shadow-lg">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">{{ departmentForm.id ? 'Edit Department' : 'Add Department' }}</h5>
          <button class="btn-close" aria-label="Close" @click="modal = null"></button>
        </div>
        <form class="card-body" @submit.prevent="saveDepartment">
          <div class="mb-3">
            <label class="form-label" for="dep-name">Name</label>
            <input id="dep-name" v-model.trim="departmentForm.name" class="form-control" required maxlength="100" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="dep-desc">Description</label>
            <textarea id="dep-desc" v-model="departmentForm.description" class="form-control" rows="3" maxlength="2000"></textarea>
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
        <div class="d-flex align-items-center" style="flex: 1"><span class="nav-title ms-2">Admin Dashboard</span></div>
        <div class="nav-center"><img :src="logo" alt="logo" class="logo-img" /></div>
        <div class="d-flex align-items-center justify-content-end" style="flex: 1">
          <span class="user-name me-3">Welcome, {{ user?.full_name || 'Admin' }}</span>
          <button class="logout-btn" @click="emit('logout')">Logout</button>
        </div>
      </div>
    </nav>

    <main class="container-fluid mt-4 main-content">
      <div class="row">
        <div v-for="card in statCards" :key="card.title" class="col-xl-3 col-md-6 mb-4">
          <div class="stat-card">
            <div><div class="stat-card-title">{{ card.title }}</div><div class="stat-card-value">{{ card.value }}</div></div>
            <div class="stat-card-icon">{{ card.icon }}</div>
          </div>
        </div>
      </div>

      <!-- Users -->
      <div class="card shadow-sm mb-4">
        <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">
          <h5 class="mb-0">Users</h5>
          <button class="btn btn-sm btn-create" @click="openCreateDoctor">+ Add Doctor</button>
        </div>
        <div class="card-body">
          <form class="row g-2 mb-3" @submit.prevent="loadUsers(1)">
            <div class="col-md-6">
              <input v-model.trim="userQuery.q" type="search" class="form-control search-bar" placeholder="Search by name or email…" />
            </div>
            <div class="col-md-2">
              <select v-model="userQuery.role" class="form-select h-100" aria-label="Role" @change="loadUsers(1)">
                <option value="">All roles</option>
                <option value="doctor">Doctors</option>
                <option value="patient">Patients</option>
                <option value="admin">Admins</option>
              </select>
            </div>
            <div class="col-md-2">
              <select v-model="userQuery.active" class="form-select h-100" aria-label="Status" @change="loadUsers(1)">
                <option value="">Any status</option>
                <option value="true">Active</option>
                <option value="false">Deactivated</option>
              </select>
            </div>
            <div class="col-md-2"><button type="submit" class="btn btn-view w-100 h-100">Search</button></div>
          </form>

          <div class="table-responsive">
            <table class="table table-hover align-middle">
              <thead>
                <tr><th>Name</th><th>Email</th><th>Role</th><th>Department / Phone</th><th>Registered</th><th>Status</th><th class="text-end">Actions</th></tr>
              </thead>
              <tbody>
                <tr v-if="users.items.length === 0"><td colspan="7" class="text-center text-muted">No users match these filters.</td></tr>
                <tr v-for="u in users.items" :key="u.id">
                  <td>{{ u.full_name }}</td>
                  <td>{{ u.email }}</td>
                  <td class="text-capitalize">{{ u.role }}</td>
                  <td>{{ u.department?.name || u.phone || '—' }}</td>
                  <td>{{ formatDate(u.created_at) }}</td>
                  <td><span class="badge" :class="status(u).cls">{{ status(u).label }}</span></td>
                  <td class="text-end text-nowrap">
                    <template v-if="u.role !== 'admin' && u.is_active">
                      <button class="btn btn-sm btn-edit me-1" @click="openEditUser(u)">Edit</button>
                      <button class="btn btn-sm btn-blacklist me-1" @click="toggleBlacklist(u)">{{ u.is_blacklisted ? 'Unblock' : 'Block' }}</button>
                      <button class="btn btn-sm btn-delete" @click="deactivate(u)">Deactivate</button>
                    </template>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <Pager :page="users.page" :per-page="users.per_page" :total="users.total" @change="loadUsers" />
        </div>
      </div>

      <!-- Departments -->
      <div class="card shadow-sm mb-4">
        <div class="card-header d-flex justify-content-between align-items-center">
          <h5 class="mb-0">Departments</h5>
          <button class="btn btn-sm btn-create" @click="openDepartment()">+ Add Department</button>
        </div>
        <div class="card-body">
          <table class="table table-hover align-middle">
            <thead><tr><th>Name</th><th>Description</th><th>Doctors</th><th class="text-end">Actions</th></tr></thead>
            <tbody>
              <tr v-for="d in departments" :key="d.id">
                <td>{{ d.name }}</td>
                <td class="text-muted small">{{ d.description || '—' }}</td>
                <td>{{ d.doctor_count }}</td>
                <td class="text-end"><button class="btn btn-sm btn-edit" @click="openDepartment(d)">Edit</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Appointments -->
      <div class="card shadow-sm mb-4">
        <div class="card-header"><h5 class="mb-0">Upcoming Appointments</h5></div>
        <div class="card-body table-responsive">
          <table class="table table-hover align-middle">
            <thead><tr><th>ID</th><th>Patient</th><th>Doctor</th><th>Department</th><th>Date &amp; time</th><th>Visit type</th></tr></thead>
            <tbody>
              <tr v-if="appointments.items.length === 0"><td colspan="6" class="text-center text-muted">No upcoming appointments.</td></tr>
              <tr v-for="a in appointments.items" :key="a.id">
                <td>{{ a.id }}</td>
                <td>{{ a.patient.full_name }}</td>
                <td>{{ a.doctor.full_name }}</td>
                <td>{{ a.doctor.department }}</td>
                <td>{{ formatDateTime(a.starts_at) }}</td>
                <td>{{ visitTypeLabel(a.visit_type) }}</td>
              </tr>
            </tbody>
          </table>
          <Pager :page="appointments.page" :per-page="appointments.per_page" :total="appointments.total" @change="loadAppointments" />
        </div>
      </div>

      <div class="mb-4">
        <AuditLog />
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import logo from '../assets/Logo.png'
import ToastNotification from './ToastNotification.vue'
import AuditLog from './AuditLog.vue'
import Pager from './Pager.vue'
import { api, errorMessage } from '../api/client'
import { formatDate, formatDateTime, visitTypeLabel } from '../utils/format'

defineProps({ user: Object })
const emit = defineEmits(['logout'])

const modal = ref(null) // createDoctor | editUser | department
const busy = ref(false)
const toast = ref(null)

const stats = ref(null)
const departments = ref([])
const users = ref({ items: [], page: 1, per_page: 20, total: 0 })
const appointments = ref({ items: [], page: 1, per_page: 10, total: 0 })
const userQuery = ref({ q: '', role: '', active: 'true' })

const editing = ref(null)
const userForm = ref({})
const doctorForm = ref({})
const departmentForm = ref({})

const statCards = computed(() => {
  const s = stats.value
  return [
    { title: 'Active Patients', value: s?.patients ?? '—', icon: '👤' },
    { title: 'Active Doctors', value: s?.doctors ?? '—', icon: '🩺' },
    { title: 'Completed Visits', value: s?.appointments?.completed ?? '—', icon: '🏥' },
    { title: 'Upcoming Appointments', value: s?.upcoming ?? '—', icon: '📅' },
  ]
})

function status(u) {
  if (!u.is_active) return { label: 'Deactivated', cls: 'bg-secondary' }
  if (u.is_blacklisted) return { label: 'Blocked', cls: 'bg-danger' }
  return { label: 'Active', cls: 'bg-success' }
}

function notify(message, type = 'success') {
  toast.value = { message, type }
}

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

async function loadStats() {
  stats.value = await api.get('/admin/stats')
}

async function loadDepartments() {
  departments.value = await api.get('/departments')
}

async function loadUsers(page = 1) {
  users.value = await run(() =>
    api.get('/admin/users', { ...userQuery.value, page, per_page: users.value.per_page }),
  )
}

async function loadAppointments(page = 1) {
  appointments.value = await run(() =>
    api.get('/appointments', {
      status: 'booked',
      from: new Date().toISOString(),
      page,
      per_page: appointments.value.per_page,
    }),
  )
}

const refreshAll = () => Promise.all([loadStats(), loadDepartments(), loadUsers(users.value.page)])

function openCreateDoctor() {
  doctorForm.value = {
    full_name: '',
    email: '',
    password: '',
    department_id: departments.value[0]?.id ?? null,
    specialization: '',
    experience_years: null,
  }
  modal.value = 'createDoctor'
}

async function createDoctor() {
  const f = doctorForm.value
  try {
    await run(() =>
      api.post('/admin/doctors', {
        ...f,
        specialization: f.specialization || null,
        experience_years: f.experience_years === '' ? null : f.experience_years,
      }),
    )
    notify(`Doctor ${f.full_name} added.`)
    modal.value = null
    await refreshAll()
  } catch {
    /* toast shown */
  }
}

function openEditUser(u) {
  editing.value = u
  userForm.value = { full_name: u.full_name, email: u.email, password: '', department_id: u.department?.id ?? null }
  modal.value = 'editUser'
}

async function saveUser() {
  const f = userForm.value
  const body = { full_name: f.full_name, email: f.email }
  if (f.password) body.password = f.password
  if (editing.value.role === 'doctor' && f.department_id) body.department_id = f.department_id
  try {
    await run(() => api.patch(`/admin/users/${editing.value.id}`, body))
    notify('User updated.')
    modal.value = null
    await refreshAll()
  } catch {
    /* toast shown */
  }
}

async function toggleBlacklist(u) {
  const block = !u.is_blacklisted
  if (!confirm(`${block ? 'Block' : 'Unblock'} ${u.full_name}? ${block ? 'They are signed out immediately.' : ''}`)) return
  try {
    await run(() => api.post(`/admin/users/${u.id}/blacklist`, { blacklisted: block }))
    notify(`${u.full_name} ${block ? 'blocked' : 'unblocked'}.`)
    await loadUsers(users.value.page)
  } catch {
    /* toast shown */
  }
}

async function deactivate(u) {
  if (!confirm(`Deactivate ${u.full_name}? They can no longer sign in; their appointments and records are kept.`)) return
  try {
    await run(() => api.post(`/admin/users/${u.id}/deactivate`))
    notify(`${u.full_name} deactivated.`)
    await refreshAll()
  } catch {
    /* toast shown */
  }
}

function openDepartment(d = null) {
  departmentForm.value = d ? { id: d.id, name: d.name, description: d.description || '' } : { name: '', description: '' }
  modal.value = 'department'
}

async function saveDepartment() {
  const { id, name, description } = departmentForm.value
  const body = { name, description: description || null }
  try {
    await run(() => (id ? api.patch(`/admin/departments/${id}`, body) : api.post('/admin/departments', body)))
    notify(id ? 'Department updated.' : 'Department added.')
    modal.value = null
    await loadDepartments()
    await loadStats()
  } catch {
    /* toast shown */
  }
}

onMounted(() => run(() => Promise.all([refreshAll(), loadAppointments()])).catch(() => {}))
</script>
