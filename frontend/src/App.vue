<template>
  <div id="app">
    <LandingHero v-if="view === 'landing'" @open-signup="view = 'signup'" @open-signin="view = 'signin'" />
    <SignIn v-else-if="view === 'signin'" @back="view = 'landing'" @authenticated="onAuthenticated" @open-signup="view = 'signup'" />

    <SignUp v-else-if="view === 'signup'" @back="view = 'landing'" @open-signin="view = 'signin'" />

    <PatientDashboard v-else-if="view === 'patient-dashboard'" :user="user" @logout="onLogout" />
    <DoctorDashboard v-else-if="view === 'doctor-dashboard'" :user="user" @logout="onLogout" />
    <AdminDashboard v-else-if="view === 'admin-dashboard'" :user="user" @logout="onLogout" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import LandingHero from './components/landing_page.vue'
import SignUp from './components/SignUp.vue'
import SignIn from './components/SignIn.vue'
import PatientDashboard from './components/PatientDashboard.vue'
import DoctorDashboard from './components/DoctorDashboard.vue'
import AdminDashboard from './components/AdminDashboard.vue'

const view = ref('landing')
const user = ref(null)

function onAuthenticated(payload) {
  // payload: { token, refresh_token, user }
  if (!payload) return
  if (payload.token) localStorage.setItem('token', payload.token)
  if (payload.refresh_token) localStorage.setItem('refresh_token', payload.refresh_token)
  user.value = payload.user || null

  // Route to dashboard based on role
  const role = (user.value && user.value.role) ? user.value.role.toString().toLowerCase() : null
  if (role === 'doctor') view.value = 'doctor-dashboard'
  else if (role === 'admin') view.value = 'admin-dashboard'
  else view.value = 'patient-dashboard'
}

async function onLogout() {
  // Revoke the refresh token server-side; sign out locally even if that call fails.
  const token = localStorage.getItem('token')
  const refreshToken = localStorage.getItem('refresh_token')
  if (token) {
    try {
      await fetch('http://127.0.0.1:8000/api/auth/logout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(refreshToken ? { refresh_token: refreshToken } : {})
      })
    } catch (e) {
      console.warn('Logout request failed', e)
    }
  }
  localStorage.removeItem('token')
  localStorage.removeItem('refresh_token')
  user.value = null
  view.value = 'landing'
}
</script>

<style>
/* app-level background to match screenshot */
#app {
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  min-height: 100vh;
  font-family: "Helvetica Neue", Arial, sans-serif;
}
</style>