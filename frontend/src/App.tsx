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

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => setHealth({ status: 'unknown', model_loaded: false, release_status: 'health check failed' }))
    fetchGenes().then(setGenes).catch(() => {})
  }, [])

  const isReleased = health?.model_loaded === true

  async function handleSearch(q: string) {
    setQuery(q)
    setError(null)
    if (!q.trim()) {
      fetchGenes().then(setGenes).catch(() => {})
      return
    }
    try {
      const list = await fetchGenes(q)
      setGenes(list)
      if (list.length === 1) {
        await handleSelect(list[0].gene_id)
      }
    } catch (e: any) {
      setError(e.message)
    }
  }

  async function handleSelect(geneId: string) {
    setError(null)
    setSelected(null)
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
    }
  }

  return (
    <div style={{ minHeight: '100vh', background: '#f8fafc', color: '#0f172a', fontFamily: 'Inter, system-ui, sans-serif' }}>
      {/* Header */}
      <header style={{ background: 'white', borderBottom: '1px solid #e2e8f0', padding: '16px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ fontWeight: 800, fontSize: 18, letterSpacing: -0.3 }}>Essential Gene GNN</div>
          <div style={{ fontSize: 12, color: '#64748b' }}>Genome-context graph neural network · E. coli K-12 · STRING + DEG</div>
        </div>
        <div style={{ fontSize: 12, color: isReleased ? '#0f766e' : '#dc2626', background: isReleased ? '#ecfdf5' : '#fef2f2', padding: '6px 10px', borderRadius: 999, fontWeight: 600 }}>
          {isReleased ? '● Model released' : '○ Model not released'}
        </div>
      </header>

      {!isReleased && (
        <div style={{ background: '#fef3c7', borderBottom: '1px solid #fde68a', padding: '12px 24px', fontSize: 14, color: '#92400e' }}>
          <strong>Model not yet released — predictions unavailable.</strong> The API is in fail-closed mode: no approved artifact has been loaded.
          Set <code>MODEL_RELEASE_APPROVED=true</code> and <code>APPROVED_ARTIFACT_REVISION</code> on the backend to enable predictions. This abstention state is intentional and honest.
        </div>
      )}

      <main style={{ maxWidth: 980, margin: '0 auto', padding: 24, display: 'grid', gap: 20 }}>
        {/* Search */}
        <section style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 20 }}>
          <div style={{ fontWeight: 700, marginBottom: 12 }}>Gene search</div>
          <GeneSearch onSearch={handleSearch} />
          <div style={{ marginTop: 16, display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {genes.slice(0, 30).map(g => (
              <button
                key={g.gene_id}
                onClick={() => handleSelect(g.gene_id)}
                style={{
                  padding: '6px 10px', borderRadius: 999, border: '1px solid #e2e8f0',
                  background: 'white', fontSize: 13, cursor: 'pointer', fontFamily: 'monospace'
                }}
              >
                {g.gene_id}
              </button>
            ))}
            {genes.length === 0 && <span style={{ fontSize: 13, color: '#94a3b8' }}>No genes loaded — {isReleased ? 'no matches' : 'model not released, gene list empty'}</span>}
          </div>
          {query && <div style={{ marginTop: 8, fontSize: 12, color: '#64748b' }}>{genes.length} result(s) for "{query}"</div>}
        </section>

        {error && (
          <div style={{ background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 12, padding: 14, color: '#991b1b', fontSize: 14 }}>
            {error}
          </div>
        )}

        {selected && <ScoreCard pred={selected} />}
        {selected && <ExplanationPanel pred={selected} />}

        {!selected && !error && (
          <div style={{ textAlign: 'center', padding: 32, color: '#94a3b8', fontSize: 14 }}>
            Search and select a gene to view its essentiality prediction and feature explanation.
          </div>
        )}

        <section style={{ fontSize: 12, color: '#94a3b8', borderTop: '1px solid #e2e8f0', paddingTop: 14 }}>
          Data sources: DEG (essentiality), STRING v12.0 taxon 511145 (network, ≥700 confidence), NCBI RefSeq NC_000913.3 (operons), OrthoDB/eggNOG (phylogenetic profiles). Network centrality–essentiality link: Jeong et al. 2001.
        </section>
      </main>
    </div>
  )
}
