import { useEffect, useRef, useState } from 'react'
import Message from './Message.jsx'


const SUGGESTIONS = [
  'What does the Session class do?',
  'What files import adapters.py?',
  'How does authentication work end to end?',
  'What methods does PreparedRequest have?',
]


export default function ChatArea({ messages, currentRepo, isAsking, onAsk }) {
  const [input, setInput] = useState('')
  const messagesEndRef = useRef(null)
  const textareaRef = useRef(null)


  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])


  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }


  function submit() {
    const q = input.trim()
    if (!q || !currentRepo || isAsking) return
    setInput('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
    onAsk(q)
  }


  function useSuggestion(q) {
    if (!currentRepo) return
    onAsk(q)
  }


  function autoResize(e) {
    e.target.style.height = 'auto'
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'
  }


  const isEmpty = messages.length === 0


  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>


      {/* Messages */}
      <div style={{
        flex: 1, overflowY: 'auto',
        padding: '24px 28px',
        display: 'flex', flexDirection: 'column', gap: 20
      }}>


        {isEmpty ? (
          <EmptyState
            currentRepo={currentRepo}
            onSuggestion={useSuggestion}
          />
        ) : (
          messages.map(msg => <Message key={msg.id} message={msg} />)
        )}


        {/* Typing indicator */}
        {isAsking && messages[messages.length - 1]?.loading && (
          <div style={{ animation: 'fadeIn 0.2s ease' }}>
            <TypingDots />
          </div>
        )}


        <div ref={messagesEndRef} />
      </div>


      {/* Input bar */}
      <div style={{
        padding: '14px 20px',
        borderTop: '1px solid var(--border)',
        background: 'var(--surface)',
        display: 'flex', gap: 10, alignItems: 'flex-end'
      }}>
        <textarea
          ref={textareaRef}
          value={input}
          onChange={e => { setInput(e.target.value); autoResize(e) }}
          onKeyDown={handleKeyDown}
          placeholder={currentRepo ? `Ask about ${currentRepo}...` : 'Ingest a repo first...'}
          disabled={!currentRepo || isAsking}
          rows={1}
          style={{
            flex: 1,
            background: 'var(--bg)',
            border: '1px solid var(--border2)',
            borderRadius: 10,
            padding: '10px 14px',
            fontFamily: 'var(--font)',
            fontSize: 14,
            color: 'var(--text)',
            resize: 'none',
            outline: 'none',
            minHeight: 42,
            maxHeight: 120,
            lineHeight: 1.5,
            opacity: !currentRepo ? 0.5 : 1,
            transition: 'border-color 0.2s'
          }}
        />
        <button
          onClick={submit}
          disabled={!currentRepo || isAsking || !input.trim()}
          style={{
            width: 42, height: 42, borderRadius: 10,
            border: 'none', flexShrink: 0,
            background: !currentRepo || isAsking || !input.trim() ? 'var(--surface2)' : 'var(--accent)',
            color: !currentRepo || isAsking || !input.trim() ? 'var(--muted)' : '#0a0e1a',
            cursor: !currentRepo || isAsking || !input.trim() ? 'not-allowed' : 'pointer',
            fontSize: 16,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            transition: 'all 0.2s'
          }}
          title="Send"
        >
          ➤
        </button>
      </div>
    </div>
  )
}


function EmptyState({ currentRepo, onSuggestion }) {
  return (
    <div style={{
      flex: 1, display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      textAlign: 'center', gap: 12, color: 'var(--muted)',
      minHeight: 400
    }}>
      <div style={{ fontSize: 44, opacity: 0.25 }}>⌨</div>
      <div style={{ fontSize: 15, fontWeight: 500, color: 'var(--text)', opacity: 0.5 }}>
        {currentRepo ? `Ask anything about ${currentRepo}` : 'Ingest a GitHub repo to get started'}
      </div>
      <div style={{ fontSize: 13, maxWidth: 320, lineHeight: 1.6 }}>
        {currentRepo
          ? 'The agent routes your question to RAG search, the Neo4j graph, or both.'
          : 'Paste a GitHub URL in the sidebar and click Ingest.'
        }
      </div>
      {currentRepo && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'center', marginTop: 8 }}>
          {SUGGESTIONS.map(q => (
            <button
              key={q}
              onClick={() => onSuggestion(q)}
              style={{
                padding: '6px 12px',
                background: 'var(--surface)',
                border: '1px solid var(--border2)',
                borderRadius: 20, fontSize: 12,
                color: 'var(--muted)', cursor: 'pointer',
                fontFamily: 'var(--font)',
                transition: 'all 0.2s'
              }}
              onMouseEnter={e => {
                e.target.style.borderColor = 'var(--accent)'
                e.target.style.color = 'var(--accent)'
              }}
              onMouseLeave={e => {
                e.target.style.borderColor = 'var(--border2)'
                e.target.style.color = 'var(--muted)'
              }}
            >
              {q}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}


function TypingDots() {
  return (
    <div style={{ display: 'flex', alignSelf: 'flex-start' }}>
      <div style={{
        display: 'flex', alignItems: 'center', gap: 4,
        padding: '10px 14px',
        background: 'var(--surface)',
        border: '1px solid var(--border)',
        borderRadius: '12px 12px 12px 4px'
      }}>
        {[0, 1, 2].map(i => (
          <div key={i} style={{
            width: 6, height: 6, borderRadius: '50%',
            background: 'var(--muted)',
            animation: `bounce 1.2s infinite`,
            animationDelay: `${i * 0.2}s`
          }} />
        ))}
      </div>
    </div>
  )
}



