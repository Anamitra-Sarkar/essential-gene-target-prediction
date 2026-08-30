import { GenePrediction } from '../api/client'

export default function ExplanationPanel({ pred }: { pred: GenePrediction }) {
  const top = pred.explanation?.top_features || []
  if (top.length === 0) return <div style={{ color: '#6b7280', fontSize: 14 }}>No explanation available.</div>
  const maxAbs = Math.max(...top.map(t => Math.abs(t.contribution)), 1e-9)
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: 'white' }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Why this prediction?</div>
      <div style={{ fontSize: 13, color: '#6b7280', marginBottom: 14 }}>
        Gradient × input feature contributions — top drivers of the score.
      </div>
      {top.map(tf => (
        <div key={tf.feature} style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
          <span style={{ width: 180, fontSize: 13, fontFamily: 'monospace' }}>{tf.feature}</span>
          <div style={{ flex: 1, height: 8, background: '#f3f4f6', borderRadius: 999, overflow: 'hidden' }}>
            <div style={{
              height: '100%',
              width: `${Math.abs(tf.contribution)/maxAbs*100}%`,
              background: tf.contribution >= 0 ? '#0f766e' : '#dc2626',
              marginLeft: tf.contribution >= 0 ? 0 : undefined,
            }} />
          </div>
          <span style={{ width: 70, textAlign: 'right', fontSize: 13, fontVariantNumeric: 'tabular-nums' }}>
            {tf.contribution > 0 ? '+' : ''}{tf.contribution.toFixed(3)}
          </span>
        </div>
      ))}
      <div style={{ marginTop: 12, fontSize: 12, color: '#9ca3af' }}>
        Positive → pushes toward essential; negative → toward non-essential.
      </div>
    </div>
  )
}
