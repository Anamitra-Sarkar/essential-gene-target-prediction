import { useEffect, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import Home from './pages/Home'
import Explore from './pages/Explore'
import { fetchHealth } from './api/client'

export default function App() {
  const [live, setLive] = useState(false)

  useEffect(() => {
    fetchHealth().then(h => setLive(h.model_loaded === true)).catch(() => setLive(false))
  }, [])

  return (
    <div style={{ minHeight: '100vh', background: '#f8fafc', color: '#0f172a', fontFamily: "'Inter', system-ui, -apple-system, sans-serif", lineHeight: 1.5 }}>
      <style>{`
        @media (max-width: 800px) {
          .eg-hero { grid-template-columns: 1fr !important; }
          .eg-features { grid-template-columns: 1fr !important; }
        }
      `}</style>
      <a href="#main-content" style={{ position: 'absolute', left: -9999, top: 'auto', width: 1, height: 1, overflow: 'hidden' }}>Skip to main content</a>

      <nav style={{ maxWidth: 980, margin: '0 auto', padding: '24px 20px 0', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 34, height: 34, borderRadius: 9, background: 'linear-gradient(135deg, #06b6d4, #65a30d)', color: 'white', fontWeight: 700, fontSize: 13 }}>EG</span>
          <span style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 18 }}>Essential Gene Atlas</span>
        </div>
        <div style={{ display: 'flex', gap: 4 }}>
          <NavLink to="/" end style={({ isActive }) => ({ padding: '8px 14px', borderRadius: 8, fontSize: 14, fontWeight: 500, textDecoration: 'none', color: isActive ? '#0e7490' : '#475569', background: isActive ? '#ecfeff' : 'transparent' })}>Home</NavLink>
          <NavLink to="/explore" style={({ isActive }) => ({ padding: '8px 14px', borderRadius: 8, fontSize: 14, fontWeight: 500, textDecoration: 'none', color: isActive ? '#0e7490' : '#475569', background: isActive ? '#ecfeff' : 'transparent' })}>Explore</NavLink>
        </div>
      </nav>

      <div id="main-content">
        <Routes>
          <Route path="/" element={<Home live={live} />} />
          <Route path="/explore" element={<Explore />} />
        </Routes>
      </div>
    </div>
  )
}
