import { GenePrediction } from '../api/client'

export default function ExplanationPanel({ pred }: { pred: GenePrediction }) {
  const top = pred.explanation?.top_features || []
  if (top.length === 0) return <div style={{ color: '#475569', fontSize: 14 }} role="status">No explanation available.</div>
  const maxAbs = Math.max(...top.map(t => Math.abs(t.contribution)), 1e-9)
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 14, padding: 20, background: 'white' }} role="region" aria-label="Feature explanation">
      <div style={{ fontWeight: 700, marginBottom: 6 }}>Why this prediction?</div>
      <div style={{ fontSize: 13, color: '#475569', marginBottom: 14 }}>
        Gradient × input feature contributions — top drivers of the score.
      </div>
      <div role="list" aria-label="Top contributing features">
        {top.map(tf => (
          <div key={tf.feature} role="listitem" style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
            <span style={{ width: 180, minWidth: 120, fontSize: 13, fontFamily: 'monospace', color: '#1e293b' }}>{tf.feature}</span>
            <div style={{ flex: '1 1 120px', height: 8, background: '#f1f5f9', borderRadius: 999, overflow: 'hidden' }} aria-hidden="true">
              <div style={{
                height: '100%',
                width: `${Math.abs(tf.contribution)/maxAbs*100}%`,
                background: tf.contribution >= 0 ? '#0f766e' : '#b91c1c',
              }} />
            </div>
            <span style={{ width: 70, textAlign: 'right', fontSize: 13, fontVariantNumeric: 'tabular-nums', color: tf.contribution >= 0 ? '#0f766e' : '#b91c1c', fontWeight: 600 }}>
              {tf.contribution > 0 ? '+' : ''}{tf.contribution.toFixed(3)}
            </span>
          </div>
        ))}
      </div>
      <div style={{ marginTop: 12, fontSize: 12, color: '#64748b' }}>
        Positive → pushes toward essential; negative → toward non-essential.
      </div>
    </div>
  )
}
