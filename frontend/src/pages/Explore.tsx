import { useEffect, useState } from 'react'
import GeneSearch from '../components/GeneSearch'
import ScoreCard from '../components/ScoreCard'
import ExplanationPanel from '../components/ExplanationPanel'
import { fetchGene, fetchGenes, GenePrediction } from '../api/client'

export default function Explore() {
  const [genes, setGenes] = useState<{ gene_id: string }[]>([])
  const [selected, setSelected] = useState<GenePrediction | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [loadingList, setLoadingList] = useState(false)
  const [loadingPred, setLoadingPred] = useState(false)

  useEffect(() => {
    setLoadingList(true)
    fetchGenes().then(setGenes).catch(() => setError('Could not load the gene list. Please try again.')).finally(() => setLoadingList(false))
  }, [])

  async function handleSearch(q: string) {
    setQuery(q)
    setError(null)
    setLoadingList(true)
    try {
      const list = await fetchGenes(q.trim() || undefined)
      setGenes(list)
      if (list.length === 1) {
        await handleSelect(list[0].gene_id)
      }
    } catch {
      setError('Search failed. Please try again.')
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
      if (e.message === 'gene_not_found') {
        setError(`Gene ${geneId} not found.`)
      } else {
        setError('Could not load this prediction. Please try again.')
      }
    } finally {
      setLoadingPred(false)
    }
  }

  return (
    <main id="main-content" style={{ maxWidth: 980, margin: '0 auto', padding: '0 20px 24px', display: 'grid', gap: 20 }}>
      <div>
        <h1 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 28, margin: '12px 0 8px' }}>Explore genes</h1>
        <p style={{ color: '#475569', fontSize: 14, margin: 0 }}>Search any gene to see whether the model predicts it essential for survival, and why.</p>
      </div>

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
          {!loadingList && genes.length === 0 && <span style={{ fontSize: 13, color: '#64748b' }}>No genes found.</span>}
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
          Search and select a gene to view its essentiality prediction and explanation.
        </div>
      )}

      <section style={{ fontSize: 12, color: '#64748b', borderTop: '1px solid #e2e8f0', paddingTop: 14 }}>
        Built on published bacterial essentiality data and gene interaction networks.
      </section>
    </main>
  )
}
