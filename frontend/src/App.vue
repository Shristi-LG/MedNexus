<template>
  <div id="app">
    <div v-if="restoring" class="d-flex vh-100 align-items-center justify-content-center">
      <div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>
    </div>
    <template v-else>
      <LandingHero v-if="view === 'landing'" @open-signup="view = 'signup'" @open-signin="view = 'signin'" />
      <SignIn v-else-if="view === 'signin'" @back="view = 'landing'" @authenticated="onAuthenticated" @open-signup="view = 'signup'" />
      <SignUp v-else-if="view === 'signup'" @back="view = 'landing'" @authenticated="onAuthenticated" @open-signin="view = 'signin'" />

      <PatientDashboard v-else-if="view === 'patient'" :user="user" @logout="logout" @update:user="user = $event" />
      <DoctorDashboard v-else-if="view === 'doctor'" :user="user" @logout="logout" @update:user="user = $event" />
      <AdminDashboard v-else-if="view === 'admin'" :user="user" @logout="logout" />
    </template>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api, session, setSessionExpiredHandler } from './api/client'
import LandingHero from './components/landing_page.vue'
import SignUp from './components/SignUp.vue'
import SignIn from './components/SignIn.vue'
import PatientDashboard from './components/PatientDashboard.vue'
import DoctorDashboard from './components/DoctorDashboard.vue'
import AdminDashboard from './components/AdminDashboard.vue'

const view = ref('landing')
const user = ref(null)
const restoring = ref(false)

function showDashboard(u) {
  user.value = u
  view.value = ['patient', 'doctor', 'admin'].includes(u?.role) ? u.role : 'landing'
}

function onAuthenticated({ access_token, refresh_token, user: u }) {
  session.save({ access_token, refresh_token })
  showDashboard(u)
}

function endSession() {
  session.clear()
  user.value = null
  view.value = 'signin'
}

async function logout() {
  // Revoke the refresh token on the server; sign out locally even if that fails.
  const refreshToken = session.refreshToken
  if (session.accessToken) {
    try {
      await api.post('/auth/logout', refreshToken ? { refresh_token: refreshToken } : {})
    } catch (e) {
      console.warn('Logout request failed', e)
    }
  }
  session.clear()
  user.value = null
  view.value = 'landing'
}

setSessionExpiredHandler(() => {
  if (user.value) endSession()
})

// Restore the session after a page reload.
onMounted(async () => {
  if (!session.accessToken && !session.refreshToken) return
  restoring.value = true
  try {
    showDashboard(await api.get('/auth/me'))
  } catch {
    session.clear()
  } finally {
    restoring.value = false
  }
})
</script>

<style>
#app {
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  min-height: 100vh;
  font-family: "Helvetica Neue", Arial, sans-serif;
}
</style>
