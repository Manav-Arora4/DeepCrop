import React from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import { isNative } from './api/nativeCamera'
import AccessKeyGate from './components/AccessKeyGate'
import DashboardPage from './pages/DashboardPage'
import SensorsPage from './pages/SensorsPage'
import CVPage from './pages/CVPage'
import RecommendationsPage from './pages/RecommendationsPage'
import CropsPage from './pages/CropsPage'
import HardwarePage from './pages/HardwarePage'

export default function App() {
  return (
    <>
    <AccessKeyGate />
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="sensors" element={<SensorsPage />} />
        <Route path="cv" element={<CVPage />} />
        <Route path="recommendations" element={<RecommendationsPage />} />
        <Route path="crops" element={<CropsPage />} />
        {!isNative() && <Route path="hardware" element={<HardwarePage />} />}
      </Route>
    </Routes>
    </>
  )
}
