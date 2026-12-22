import React from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import HomePage from './pages/HomePage.jsx'
import MatchSetupPage from './pages/MatchSetupPage.jsx'
import TossPage from './pages/TossPage.jsx'
import MatchPage from './pages/MatchPage.jsx'
import ScorecardPage from './pages/ScorecardPage.jsx'
import WatchPage from './pages/WatchPage.jsx'

const App = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/match-setup/:id" element={<MatchSetupPage />} />
        <Route path="/toss/:id" element={<TossPage />} />
        <Route path="/match/:id" element={<MatchPage />} />
        <Route path="/scorecard/:id" element={<ScorecardPage />} />
        <Route path="/watch/:id" element={<WatchPage />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
