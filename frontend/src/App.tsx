import { useEffect, useState } from 'react'
import GeneSearch from './components/GeneSearch'
import ScoreCard from './components/ScoreCard'
import ExplanationPanel from './components/ExplanationPanel'
import { fetchHealth, fetchGene, fetchGenes, GenePrediction, HealthResponse } from './api/client'

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [genes, setGenes] = useState<{ gene_id: string }[]>([])
  const [selected, setSelected] = useState<GenePrediction | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [healthError, setHealthError] = useState<string | null>(null)
  const [loadingList, setLoadingList] = useState(false)
  const [loadingPred, setLoadingPred] = useState(false)

  useEffect(() => {
    setHealthError(null)
    fetchHealth().then(setHealth).catch(() => {
      setHealth({ status: 'unknown', model_loaded: false, release_status: 'health check failed' })
      setHealthError('We couldn\'t reach the service right now — please try again in a moment.')
    })
    setLoadingList(true)
    fetchGenes().then(setGenes).catch(() => {}).finally(() => setLoadingList(false))
  }, [])

  const isReleased = health?.model_loaded === true

  async function handleSearch(q: string) {
    setQuery(q)
    setError(null)
    setLoadingList(true)
    if (!q.trim()) {
      try {
        const list = await fetchGenes()
        setGenes(list)
      } catch (e: any) {
        setError(e.message || 'Failed to load gene list')
      } finally {
        setLoadingList(false)
      }
      return
    }
    try {
      const list = await fetchGenes(q)
      setGenes(list)
      if (list.length === 1) {
        await handleSelect(list[0].gene_id)
      }
    } catch (e: any) {
      setError(e.message || 'Search failed')
    } finally {
      setLoadingList(false)
    }
  }

  async function handleSelect(geneId: string) {
    setError(null)
    setSelected(null)
    setLoadingPred(true)
    try {
      const pred = await fetchGene(geneId)
      setSelected(pred)
    } catch (e: any) {
      if (e.status === 503) {
        setError('This prediction isn\'t available yet — our team is finishing validation before enabling live results.')
      } else if (e.message === 'gene_not_found') {
        setError(`Gene ${geneId} not found.`)
      } else {
        setError(e.message || 'Failed to fetch prediction')
      }
    } finally {
      setLoadingPred(false)
    }
  }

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
        <div
          role="status"
          aria-live="polite"
          style={{ fontSize: 12, color: isReleased ? '#0f766e' : '#475569', background: isReleased ? '#ecfdf5' : '#f1f5f9', padding: '6px 12px', borderRadius: 999, fontWeight: 600, border: `1px solid ${isReleased ? '#a7f3d0' : '#e2e8f0'}` }}
        >
          {isReleased ? 'Live predictions' : 'Preview mode'}
        </div>
      </nav>

      <section className="eg-hero" style={{ maxWidth: 980, margin: '0 auto', padding: '32px 20px 40px', display: 'grid', gridTemplateColumns: '1.1fr 0.9fr', gap: 40, alignItems: 'center' }}>
        <div>
          <div style={{ textTransform: 'uppercase', letterSpacing: '0.14em', fontSize: 12, fontWeight: 700, color: '#0e7490', marginBottom: 14 }}>Essential gene discovery</div>
          <h1 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 32, lineHeight: 1.15, margin: '0 0 18px' }}>
            Find the genes a genome <em style={{ fontStyle: 'italic', color: '#0e7490' }}>can't live without.</em>
          </h1>
          <p style={{ color: '#475569', fontSize: 16, lineHeight: 1.6, maxWidth: 480, margin: 0 }}>
            Essential Gene Atlas predicts which genes are essential for bacterial survival by reading each gene's
            position in its wider interaction network — a promising starting point for identifying antibacterial targets.
          </p>
        </div>
        <figure style={{ margin: 0 }}>
          <img
            src="/hero.png"
            alt="Scientific illustration of an Escherichia coli bacterium with an overlaid gene interaction network graph, symbolizing genome-context graph neural network analysis for essential gene prediction"
            style={{ width: '100%', aspectRatio: '1 / 1', objectFit: 'cover', borderRadius: 18, border: '1px solid #e2e8f0', boxShadow: '0 24px 50px rgba(15,23,42,0.15)', display: 'block' }}
          />
        </figure>
      </section>

      <section className="eg-features" style={{ maxWidth: 980, margin: '0 auto 40px', padding: '0 20px', display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 18 }}>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>01</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Network-aware predictions</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>Each gene's role is read from its position in the broader interaction network, not in isolation.</p>
        </div>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>02</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Explained, not opaque</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>See which features drove a gene's essentiality prediction.</p>
        </div>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>03</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Built for exploration</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>Search any gene to see its predicted essentiality at a glance.</p>
        </div>
      </section>

      {!isReleased && (
        <div role="alert" style={{ maxWidth: 980, margin: '0 auto 24px', padding: '0 20px' }}>
          <div style={{ background: '#fef3c7', border: '1px solid #fde68a', borderRadius: 12, padding: '14px 20px', fontSize: 14, color: '#78350f' }}>
            <strong>Predictions aren't available yet.</strong> Our team is finishing validation before enabling live results.
          </div>
        </div>
      )}

      {healthError && (
        <div role="alert" style={{ maxWidth: 980, margin: '0 auto 24px', padding: '0 20px' }}>
          <div style={{ background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 12, padding: '10px 20px', fontSize: 13, color: '#991b1b' }}>
            We couldn't reach the service right now — please try again in a moment.
          </div>
        </div>
      )}

      <main id="main-content" style={{ maxWidth: 980, margin: '0 auto', padding: '0 20px 24px', display: 'grid', gap: 20 }}>
        {/* Search */}
        <section style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 20 }} aria-labelledby="gene-search-heading">
          <div id="gene-search-heading" style={{ fontWeight: 700, marginBottom: 12 }}>Gene search</div>
          <GeneSearch onSearch={handleSearch} />
          <div style={{ marginTop: 16, display: 'flex', flexWrap: 'wrap', gap: 8 }} role="list" aria-label="Gene list">
            {loadingList && <span style={{ fontSize: 13, color: '#64748b' }} role="status" aria-live="polite">Loading genes…</span>}
            {!loadingList && genes.slice(0, 30).map(g => (
              <button
                key={g.gene_id}
                onClick={() => handleSelect(g.gene_id)}
                aria-label={`Select gene ${g.gene_id}`}
                style={{
                  padding: '6px 10px', borderRadius: 999, border: '1px solid #e2e8f0',
                  background: 'white', fontSize: 13, cursor: 'pointer', fontFamily: 'monospace', minHeight: 32
                }}
              >
                {g.gene_id}
              </button>
            ))}
            {!loadingList && genes.length === 0 && <span style={{ fontSize: 13, color: '#64748b' }}>No genes loaded — {isReleased ? 'no matches' : 'model not released, gene list empty'}</span>}
          </div>
          {query && !loadingList && <div style={{ marginTop: 8, fontSize: 12, color: '#475569' }} aria-live="polite">{genes.length} result(s) for "{query}"</div>}
        </section>

        {error && (
          <div role="alert" style={{ background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 12, padding: 14, color: '#991b1b', fontSize: 14 }}>
            {error}
          </div>
        )}

        {loadingPred && (
          <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 20, textAlign: 'center', color: '#64748b' }} role="status" aria-live="polite" aria-busy="true">
            Loading prediction…
          </div>
        )}

        {!loadingPred && selected && <ScoreCard pred={selected} />}
        {!loadingPred && selected && <ExplanationPanel pred={selected} />}

        {!selected && !error && !loadingPred && (
          <div style={{ textAlign: 'center', padding: 32, color: '#64748b', fontSize: 14 }}>
            Search and select a gene to view its essentiality prediction and feature explanation.
          </div>
        )}

        <section style={{ fontSize: 12, color: '#64748b', borderTop: '1px solid #e2e8f0', paddingTop: 14 }}>
          Built on published bacterial essentiality data and gene interaction networks.
        </section>
      </main>
    </div>
  )
}
