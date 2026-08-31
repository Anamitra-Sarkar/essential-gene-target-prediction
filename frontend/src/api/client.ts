export interface HealthResponse {
  status: string
  model_loaded: boolean
  release_status: string
}

export interface GenePrediction {
  gene_id: string
  essentiality_score: number
  predicted_label: number
  confidence: number
  explanation?: {
    top_features: { feature: string; contribution: number }[]
    all_features?: Record<string, number>
  }
}

const BASE = (import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')

export async function fetchHealth(): Promise<HealthResponse> {
  const r = await fetch(`${BASE}/health`)
  return r.json()
}
export async function fetchReady(): Promise<HealthResponse> {
  const r = await fetch(`${BASE}/ready`)
  return r.json()
}
export async function fetchGenes(q?: string): Promise<{ gene_id: string }[]> {
  const url = q ? `${BASE}/genes?q=${encodeURIComponent(q)}` : `${BASE}/genes`
  const r = await fetch(url)
  if (!r.ok) throw new Error(`genes fetch failed ${r.status}`)
  return r.json()
}
export async function fetchGene(geneId: string): Promise<GenePrediction> {
  const r = await fetch(`${BASE}/genes/${encodeURIComponent(geneId)}`)
  if (r.status === 503) {
    const body = await r.json()
    const err: any = new Error('model_not_released')
    err.detail = body
    err.status = 503
    throw err
  }
  if (r.status === 404) throw new Error('gene_not_found')
  if (!r.ok) throw new Error(`gene fetch failed ${r.status}`)
  return r.json()
}
