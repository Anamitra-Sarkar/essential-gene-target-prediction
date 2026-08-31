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
      setHealthError('Could not reach backend — is it running?')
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
        setError('Model not yet released — predictions unavailable. The backend has no approved artifact loaded (fail-closed release gate).')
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
    <div style={{ minHeight: '100vh', background: '#f8fafc', color: '#0f172a', fontFamily: 'Inter, system-ui, -apple-system, sans-serif', lineHeight: 1.5 }}>
      <a href="#main-content" style={{ position: 'absolute', left: -9999, top: 'auto', width: 1, height: 1, overflow: 'hidden' }}>Skip to main content</a>
      {/* Header */}
      <header style={{ background: 'white', borderBottom: '1px solid #e2e8f0', padding: '16px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ minWidth: 200 }}>
          <div style={{ fontWeight: 800, fontSize: 18, letterSpacing: -0.3 }}>Essential Gene GNN</div>
          <div style={{ fontSize: 12, color: '#475569' }}>Genome-context graph neural network · E. coli K-12 · STRING + DEG</div>
        </div>
        <div
          role="status"
          aria-live="polite"
          style={{ fontSize: 12, color: isReleased ? '#0f766e' : '#991b1b', background: isReleased ? '#ecfdf5' : '#fef2f2', padding: '6px 10px', borderRadius: 999, fontWeight: 600, border: `1px solid ${isReleased ? '#a7f3d0' : '#fecaca'}` }}
        >
          {isReleased ? '● Model released' : '○ Model not released'}
        </div>
      </header>

      {!isReleased && (
        <div role="alert" style={{ background: '#fef3c7', borderBottom: '1px solid #fde68a', padding: '12px 24px', fontSize: 14, color: '#78350f' }}>
          <strong>Model not yet released — predictions unavailable.</strong> The API is in fail-closed mode: no approved artifact has been loaded.
          Set <code>MODEL_RELEASE_APPROVED=true</code> and <code>APPROVED_ARTIFACT_REVISION</code> on the backend to enable predictions. This abstention state is intentional and honest.
        </div>
      )}

      {healthError && (
        <div role="alert" style={{ background: '#fef2f2', borderBottom: '1px solid #fecaca', padding: '10px 24px', fontSize: 13, color: '#991b1b' }}>
          {healthError}
        </div>
      )}

      {/* Hero banner */}
      <div style={{ maxWidth: 980, margin: '0 auto', padding: '20px 16px 0' }}>
        <div style={{ borderRadius: 14, overflow: 'hidden', border: '1px solid #e2e8f0', background: 'white', lineHeight: 0 }}>
          <img
            src="/hero.png"
            alt="Scientific illustration of an Escherichia coli bacterium with an overlaid gene interaction network graph, symbolizing genome-context graph neural network analysis for essential gene prediction"
            style={{ width: '100%', height: 'auto', maxHeight: 340, objectFit: 'cover', display: 'block' }}
          />
        </div>
      </div>

      <main id="main-content" style={{ maxWidth: 980, margin: '0 auto', padding: '24px 16px', display: 'grid', gap: 20 }}>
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
          Data sources: DEG (essentiality), STRING v12.0 taxon 511145 (network, ≥700 confidence), NCBI RefSeq NC_000913.3 (operons), OrthoDB/eggNOG (phylogenetic profiles). Network centrality–essentiality link: Jeong et al. 2001.
        </section>
      </main>
    </div>
  )
}
