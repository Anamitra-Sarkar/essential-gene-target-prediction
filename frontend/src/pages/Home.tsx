import { Link } from 'react-router-dom'

export default function Home({ live }: { live: boolean }) {
  return (
    <>
      <section className="eg-hero" style={{ maxWidth: 980, margin: '0 auto', padding: '32px 20px 40px', display: 'grid', gridTemplateColumns: '1.1fr 0.9fr', gap: 40, alignItems: 'center' }}>
        <div>
          <div style={{ textTransform: 'uppercase', letterSpacing: '0.14em', fontSize: 12, fontWeight: 700, color: '#0e7490', marginBottom: 14 }}>Essential gene discovery</div>
          <h1 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 32, lineHeight: 1.15, margin: '0 0 18px' }}>
            Find the genes a genome <em style={{ fontStyle: 'italic', color: '#0e7490' }}>can't live without.</em>
          </h1>
          <p style={{ color: '#475569', fontSize: 16, lineHeight: 1.6, maxWidth: 480, margin: '0 0 26px' }}>
            Essential Gene Atlas predicts which genes are essential for bacterial survival by reading each gene's
            position in its wider interaction network — a promising starting point for identifying antibacterial targets.
          </p>
          <Link to="/explore" style={{ display: 'inline-block', padding: '12px 22px', borderRadius: 999, background: '#0e7490', color: 'white', fontWeight: 600, fontSize: 14, textDecoration: 'none' }}>
            Explore genes →
          </Link>
          {live && <span style={{ marginLeft: 12, fontSize: 12, color: '#0f766e' }}>✓ Live predictions</span>}
        </div>
        <figure style={{ margin: 0 }}>
          <img
            src="/hero.png"
            alt="Illustration of a bacterium with an overlaid gene interaction network for essential gene research"
            style={{ width: '100%', aspectRatio: '1 / 1', objectFit: 'cover', borderRadius: 18, border: '1px solid #e2e8f0', boxShadow: '0 24px 50px rgba(15,23,42,0.15)', display: 'block' }}
          />
        </figure>
      </section>

      <section className="eg-features" style={{ maxWidth: 980, margin: '0 auto 40px', padding: '0 20px', display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 18 }}>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>01</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Network-aware predictions</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>Each gene's role is read from its position in the broader interaction network, not in isolation.</p>
        </div>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>02</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Explained, not opaque</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>See which features drove a gene's essentiality prediction.</p>
        </div>
        <div style={{ background: 'white', border: '1px solid #e2e8f0', borderRadius: 14, padding: 22 }}>
          <span style={{ display: 'block', fontFamily: "'Fraunces', serif", fontSize: 13, color: '#0e7490', marginBottom: 8 }}>03</span>
          <h3 style={{ fontFamily: "'Fraunces', serif", fontWeight: 600, fontSize: 16, margin: '0 0 8px' }}>Built for exploration</h3>
          <p style={{ color: '#64748b', fontSize: 13, lineHeight: 1.55, margin: 0 }}>Search any gene to see its predicted essentiality at a glance.</p>
        </div>
      </section>
    </>
  )
}
