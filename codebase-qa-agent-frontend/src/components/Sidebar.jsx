import { useState } from 'react'


export default function Sidebar({ repos, currentRepo, onSelectRepo, onIngest, serverOnline }) {
  const [url, setUrl] = useState('')
  const [status, setStatus] = useState(null)
  const [loading, setLoading] = useState(false)
  const [progress, setProgress] = useState(0)


  async function handleIngest() {
    if (!url.trim() || loading) return
    setLoading(true)
    setStatus({ type: 'loading', text: 'Starting ingestion...' })
    setProgress(10)


    const progressInterval = setInterval(() => {
      setProgress(p => Math.min(p + Math.random() * 4, 90))
      setStatus({ type: 'loading', text: 'Cloning, parsing, embedding... ~1 min' })
    }, 3000)


    try {
      const data = await onIngest(url.trim())
      clearInterval(progressInterval)
      setProgress(100)
      setStatus({ type: 'success', text: `✓ ${data.repo_name} ready — start chatting!` })
      setUrl('')
    } catch (e) {
      clearInterval(progressInterval)
      setStatus({ type: 'error', text: '✗ ' + e.message })
    }


    setLoading(false)
    setTimeout(() => setProgress(0), 2000)
  }


  function handleKeyDown(e) {
    if (e.key === 'Enter') handleIngest()
  }


  const statusColors = {
    loading: { bg: 'rgba(108,143,255,0.08)', color: 'var(--accent)' },
    success: { bg: 'rgba(74,222,128,0.08)', color: 'var(--success)' },
    error:   { bg: 'rgba(248,113,113,0.08)', color: 'var(--danger)' }
  }


  return (
    <aside style={{
      width: 280, flexShrink: 0,
      borderRight: '1px solid var(--border)',
      background: 'var(--surface)',
      display: 'flex', flexDirection: 'column',
      overflowY: 'auto'
    }}>


      <Section title="Ingest repository">
        <input
          type="url"
          value={url}
          onChange={e => setUrl(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="https://github.com/user/repo"
          disabled={loading}
          style={inputStyle}
        />
        <button
          onClick={handleIngest}
          disabled={loading || !url.trim() || !serverOnline}
          style={{
            ...btnStyle,
            background: loading || !url.trim() || !serverOnline ? 'var(--surface2)' : 'var(--accent)',
            color: loading || !url.trim() || !serverOnline ? 'var(--muted)' : '#0a0e1a',
            cursor: loading || !url.trim() || !serverOnline ? 'not-allowed' : 'pointer'
          }}
        >
          {loading ? <Spinner /> : '⬇'}
          {loading ? 'Ingesting...' : 'Ingest repo'}
        </button>


        {progress > 0 && (
          <div style={{ height: 2, background: 'var(--border)', borderRadius: 2, overflow: 'hidden' }}>
            <div style={{
              height: '100%', width: `${progress}%`,
              background: 'var(--accent)', borderRadius: 2,
              transition: 'width 0.5s ease'
            }} />
          </div>
        )}


        {status && (
          <div style={{
            padding: '7px 10px', borderRadius: 6, fontSize: 12,
            lineHeight: 1.4,
            ...statusColors[status.type]
          }}>
            {status.text}
          </div>
        )}
      </Section>


      <Section title="Ingested repos">
        {repos.length === 0 ? (
          <span style={{ fontSize: 12, color: 'var(--muted)' }}>No repos ingested yet</span>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {repos.map(repo => (
              <RepoItem
                key={repo}
                name={repo}
                active={currentRepo === repo}
                onClick={() => onSelectRepo(repo)}
              />
            ))}
          </div>
        )}
      </Section>


      <Section title="Routing legend">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <LegendItem color="var(--rag-color)"   label="RAG"   desc="Hybrid semantic + keyword search" />
          <LegendItem color="var(--graph-color)" label="Graph" desc="Neo4j dependency query" />
          <LegendItem color="var(--both-color)"  label="Both"  desc="RAG + graph combined" />
        </div>
      </Section>


      <Section title="Example questions">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {[
            'What does the Session class do?',
            'What files import adapters.py?',
            'How does auth work end to end?',
            'What methods does PreparedRequest have?'
          ].map(q => (
            <div key={q} style={{
              fontSize: 11, color: 'var(--muted)',
              fontStyle: 'italic', lineHeight: 1.4,
              paddingLeft: 8, borderLeft: '2px solid var(--border2)'
            }}>
              "{q}"
            </div>
          ))}
        </div>
      </Section>


    </aside>
  )
}


function Section({ title, children }) {
  return (
    <div style={{ padding: '16px', borderBottom: '1px solid var(--border)' }}>
      <div style={{
        fontSize: 10, fontWeight: 500, color: 'var(--muted)',
        textTransform: 'uppercase', letterSpacing: '0.8px', marginBottom: 10
      }}>
        {title}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {children}
      </div>
    </div>
  )
}


function RepoItem({ name, active, onClick }) {
  return (
    <div
      onClick={onClick}
      style={{
        display: 'flex', alignItems: 'center', gap: 8,
        padding: '6px 10px', borderRadius: 6, cursor: 'pointer',
        background: active ? 'rgba(108,143,255,0.1)' : 'var(--bg)',
        border: `1px solid ${active ? 'rgba(108,143,255,0.3)' : 'var(--border2)'}`,
        transition: 'all 0.15s'
      }}
    >
      <div style={{
        width: 6, height: 6, borderRadius: '50%',
        background: 'var(--success)', flexShrink: 0
      }} />
      <span style={{
        fontFamily: 'var(--mono)', fontSize: 11,
        color: active ? 'var(--accent)' : 'var(--text)',
        overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'
      }}>
        {name}
      </span>
    </div>
  )
}


function LegendItem({ color, label, desc }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12 }}>
      <div style={{ width: 8, height: 8, borderRadius: '50%', background: color, flexShrink: 0 }} />
      <span style={{ color, fontWeight: 500, minWidth: 36 }}>{label}</span>
      <span style={{ color: 'var(--muted)' }}>{desc}</span>
    </div>
  )
}


function Spinner() {
  return (
    <div style={{
      width: 12, height: 12, borderRadius: '50%',
      border: '2px solid rgba(0,0,0,0.2)',
      borderTopColor: '#0a0e1a',
      animation: 'spin 0.7s linear infinite'
    }} />
  )
}


const inputStyle = {
  background: 'var(--bg)',
  border: '1px solid var(--border2)',
  borderRadius: 8,
  padding: '8px 10px',
  fontFamily: 'var(--mono)',
  fontSize: 11,
  color: 'var(--text)',
  outline: 'none',
  width: '100%'
}


const btnStyle = {
  padding: '8px 14px',
  borderRadius: 8,
  border: 'none',
  fontFamily: 'var(--font)',
  fontSize: 13,
  fontWeight: 500,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: 6,
  transition: 'all 0.2s',
  width: '100%'
}



