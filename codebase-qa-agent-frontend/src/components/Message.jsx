const TOOL_STYLES = {
  rag:   { bg: 'rgba(56,189,248,0.1)',  color: '#38bdf8', label: 'RAG' },
  graph: { bg: 'rgba(167,139,250,0.1)', color: '#a78bfa', label: 'GRAPH' },
  both:  { bg: 'rgba(251,146,60,0.1)',  color: '#fb923c', label: 'BOTH' },
}


export default function Message({ message }) {
  const isUser = message.role === 'user'
  const tool = message.tool ? TOOL_STYLES[message.tool] : null
  const time = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })


  return (
    <div style={{
      display: 'flex', flexDirection: 'column',
      alignItems: isUser ? 'flex-end' : 'flex-start',
      gap: 5, maxWidth: 760,
      alignSelf: isUser ? 'flex-end' : 'flex-start',
      animation: 'fadeIn 0.2s ease'
    }}>


      {/* Meta row */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 8,
        fontSize: 11, color: 'var(--muted)'
      }}>
        {!isUser && tool && (
          <span style={{
            padding: '2px 8px', borderRadius: 10,
            fontFamily: 'var(--mono)', fontSize: 10,
            fontWeight: 500, letterSpacing: '0.3px',
            background: tool.bg, color: tool.color
          }}>
            {tool.label}
          </span>
        )}
        <span>{time}</span>
      </div>


      {/* Bubble */}
      <div style={{
        padding: '10px 14px',
        borderRadius: isUser ? '12px 12px 4px 12px' : '12px 12px 12px 4px',
        fontSize: 14, lineHeight: 1.65, maxWidth: 680,
        background: isUser ? 'var(--accent)' : 'var(--surface)',
        color: isUser ? '#0a0e1a' : 'var(--text)',
        border: isUser ? 'none' : '1px solid var(--border)',
        whiteSpace: 'pre-wrap', wordBreak: 'break-word',
      }}>
        {message.loading
          ? <LoadingPulse />
          : message.text || <span style={{ opacity: 0.4 }}>Thinking...</span>
        }
      </div>
    </div>
  )
}


function LoadingPulse() {
  return (
    <div style={{ display: 'flex', gap: 4, alignItems: 'center', padding: '2px 0' }}>
      {[0, 1, 2].map(i => (
        <div key={i} style={{
          width: 6, height: 6, borderRadius: '50%',
          background: 'var(--muted)',
          animation: 'bounce 1.2s infinite',
          animationDelay: `${i * 0.2}s`
        }} />
      ))}
    </div>
  )
}



