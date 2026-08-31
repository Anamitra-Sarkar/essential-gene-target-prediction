import { GenePrediction } from '../api/client'

export default function ScoreCard({ pred }: { pred: GenePrediction }) {
  const pct = (pred.essentiality_score * 100).toFixed(1)
  const pctNum = Math.round(pred.essentiality_score * 100)
  const label = pred.predicted_label === 1 ? 'Essential' : 'Non-essential'
  const color = pred.predicted_label === 1 ? '#b91c1c' : '#0f766e'
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: 'white' }} role="region" aria-label={`Prediction for ${pred.gene_id}`}>
      <div style={{ fontSize: 13, color: '#475569', letterSpacing: 0.5, textTransform: 'uppercase' }}>Prediction — {pred.gene_id}</div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginTop: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 32, fontWeight: 800, color }} aria-label={`Essentiality score ${pct} percent`}>{pct}%</span>
        <span style={{ fontSize: 16, fontWeight: 600, color }}>{label}</span>
        <span style={{ fontSize: 13, color: '#475569' }}>confidence {(pred.confidence*100).toFixed(0)}%</span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={pctNum}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label="Essentiality score"
        style={{ marginTop: 12, height: 10, background: '#f1f5f9', borderRadius: 999, overflow: 'hidden' }}
      >
        <div style={{ height: '100%', width: `${pct}%`, background: color, transition: 'width 0.4s' }} />
      </div>
      <div style={{ marginTop: 10, fontSize: 13, color: '#475569' }}>
        Score is predicted probability of essentiality (lethal if inhibited) — threshold 0.5.
      </div>
    </div>
  )
}
