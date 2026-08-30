import { GenePrediction } from '../api/client'

export default function ScoreCard({ pred }: { pred: GenePrediction }) {
  const pct = (pred.essentiality_score * 100).toFixed(1)
  const label = pred.predicted_label === 1 ? 'Essential' : 'Non-essential'
  const color = pred.predicted_label === 1 ? '#dc2626' : '#0f766e'
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: 'white' }}>
      <div style={{ fontSize: 13, color: '#6b7280', letterSpacing: 0.5, textTransform: 'uppercase' }}>Prediction — {pred.gene_id}</div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginTop: 8 }}>
        <span style={{ fontSize: 32, fontWeight: 800, color }}>{pct}%</span>
        <span style={{ fontSize: 16, fontWeight: 600, color }}>{label}</span>
        <span style={{ fontSize: 13, color: '#6b7280' }}>confidence {(pred.confidence*100).toFixed(0)}%</span>
      </div>
      <div style={{ marginTop: 12, height: 10, background: '#f3f4f6', borderRadius: 999, overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${pct}%`, background: color, transition: 'width 0.4s' }} />
      </div>
      <div style={{ marginTop: 10, fontSize: 13, color: '#6b7280' }}>
        Score is predicted probability of essentiality (lethal if inhibited) — threshold 0.5.
      </div>
    </div>
  )
}
