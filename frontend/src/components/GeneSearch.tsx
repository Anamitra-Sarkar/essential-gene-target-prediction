import { useState } from 'react'

export default function GeneSearch({ onSearch }: { onSearch: (q: string) => void }) {
  const [q, setQ] = useState('')
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <input
        value={q}
        onChange={e => setQ(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter') onSearch(q) }}
        placeholder="Search gene e.g. b0002, dnaK, thrA"
        style={{
          flex: 1, padding: '10px 14px', borderRadius: 10, border: '1px solid #d1d5db',
          fontSize: 15, outline: 'none'
        }}
      />
      <button
        onClick={() => onSearch(q)}
        style={{
          padding: '10px 18px', borderRadius: 10, border: 'none',
          background: '#0f766e', color: 'white', fontWeight: 600, cursor: 'pointer'
        }}
      >
        Search
      </button>
    </div>
  )
}
