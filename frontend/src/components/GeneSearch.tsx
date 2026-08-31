import { useState } from 'react'

export default function GeneSearch({ onSearch }: { onSearch: (q: string) => void }) {
  const [q, setQ] = useState('')
  function submit() {
    onSearch(q)
  }
  return (
    <form
      onSubmit={e => { e.preventDefault(); submit() }}
      style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}
      role="search"
      aria-label="Gene search"
    >
      <label htmlFor="gene-search-input" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0,0,0,0)', whiteSpace: 'nowrap' }}>
        Search gene by locus tag or gene name
      </label>
      <input
        id="gene-search-input"
        type="search"
        value={q}
        onChange={e => setQ(e.target.value)}
        placeholder="Search gene e.g. b0002, dnaK, thrA"
        aria-label="Search gene by locus tag or gene name"
        autoComplete="off"
        spellCheck={false}
        style={{
          flex: '1 1 200px', minWidth: 0, padding: '10px 14px', borderRadius: 10, border: '1px solid #d1d5db',
          fontSize: 15, outline: 'none'
        }}
        onFocus={e => (e.target.style.borderColor = '#0f766e')}
        onBlur={e => (e.target.style.borderColor = '#d1d5db')}
      />
      <button
        type="submit"
        aria-label="Search genes"
        style={{
          padding: '10px 18px', borderRadius: 10, border: 'none',
          background: '#0f766e', color: 'white', fontWeight: 600, cursor: 'pointer',
          flex: '0 0 auto', minHeight: 44
        }}
      >
        Search
      </button>
    </form>
  )
}
