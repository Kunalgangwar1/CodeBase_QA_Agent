import { useState, useEffect, useRef } from 'react'
import Sidebar from './components/Sidebar.jsx'
import ChatArea from './components/ChatArea.jsx'


const API = 'http://localhost:8000'


export default function App() {
  const [serverOnline, setServerOnline] = useState(false)
  const [repos, setRepos] = useState([])
  const [currentRepo, setCurrentRepo] = useState(null)
  const [messages, setMessages] = useState([])
  const [isAsking, setIsAsking] = useState(false)
  const currentRepoRef = useRef(null)


  useEffect(() => {
    checkServer()
    const interval = setInterval(checkServer, 8000)
    return () => clearInterval(interval)
  }, [])


  async function checkServer() {
    try {
      const r = await fetch(`${API}/health`)
      if (r.ok) {
        setServerOnline(true)
        fetchRepos()
      }
    } catch {
      setServerOnline(false)
    }
  }


  async function fetchRepos() {
    try {
      const r = await fetch(`${API}/repos`)
      const data = await r.json()
      const list = data.ingested_repos || []
      setRepos(list)
      if (list.length > 0 && !currentRepoRef.current) {
        setCurrentRepo(list[0])
        currentRepoRef.current = list[0]
      }
    } catch {}
  }


  async function handleIngest(githubUrl) {
    const repo_name = githubUrl.replace('.git', '').split('/').pop()


    const r = await fetch(`${API}/ingest`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ github_url: githubUrl })
    })
    const data = await r.json()
    if (data.status !== 'pending') throw new Error(data.detail || 'Failed to start ingestion')


    return new Promise((resolve, reject) => {
      const interval = setInterval(async () => {
        try {
          const s = await fetch(`${API}/ingest/status/${repo_name}`)
          const status = await s.json()
          if (status.status === 'done') {
            clearInterval(interval)
            await fetchRepos()
            setCurrentRepo(repo_name)
            currentRepoRef.current = repo_name
            resolve({ status: 'success', repo_name })
          } else if (status.status.startsWith('error')) {
            clearInterval(interval)
            reject(new Error(status.status))
          }
        } catch (e) {
          clearInterval(interval)
          reject(e)
        }
      }, 3000)
    })
  }


  async function handleAsk(question) {
    if (!currentRepo || isAsking) return
    setIsAsking(true)


    const userMsg = { id: Date.now(), role: 'user', text: question }
    setMessages(prev => [...prev, userMsg])


    const assistantId = Date.now() + 1
    setMessages(prev => [...prev, { id: assistantId, role: 'assistant', text: '', loading: true, tool: null }])


    try {
      const r = await fetch(`${API}/ask`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo_name: currentRepo, question })
      })


      const tool = detectTool(question)
      setMessages(prev => prev.map(m =>
        m.id === assistantId ? { ...m, loading: false, tool } : m
      ))


      const reader = r.body.getReader()
      const decoder = new TextDecoder()
      let text = ''


      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        text += decoder.decode(value, { stream: true })
        const snapshot = text
        setMessages(prev => prev.map(m =>
          m.id === assistantId ? { ...m, text: snapshot } : m
        ))
      }
    } catch {
      setMessages(prev => prev.map(m =>
        m.id === assistantId
          ? { ...m, loading: false, text: '⚠ Could not reach server. Make sure uvicorn is running on port 8000.' }
          : m
      ))
    }


    setIsAsking(false)
  }


  function detectTool(question) {
    const q = question.toLowerCase()
    if (q.includes('import') || q.includes('depend') || q.includes('what files') || q.includes('break')) return 'graph'
    if ((q.includes('how does') && q.includes('work')) || q.includes('end to end') || q.includes('flow')) return 'both'
    return 'rag'
  }


  function selectRepo(name) {
    setCurrentRepo(name)
    currentRepoRef.current = name
    setMessages([])
  }


  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <Header serverOnline={serverOnline} currentRepo={currentRepo} />
      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        <Sidebar
          repos={repos}
          currentRepo={currentRepo}
          onSelectRepo={selectRepo}
          onIngest={handleIngest}
          serverOnline={serverOnline}
        />
        <ChatArea
          messages={messages}
          currentRepo={currentRepo}
          isAsking={isAsking}
          onAsk={handleAsk}
        />
      </div>
    </div>
  )
}


function Header({ serverOnline, currentRepo }) {
  return (
    <header style={{
      display: 'flex', alignItems: 'center', gap: 12,
      padding: '12px 20px',
      borderBottom: '1px solid var(--border)',
      background: 'var(--surface)',
      flexShrink: 0
    }}>
      <div style={{
        width: 32, height: 32, borderRadius: 8,
        background: 'linear-gradient(135deg, var(--accent), #a78bfa)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: 16
      }}>🧠</div>
      <div>
        <div style={{ fontSize: 14, fontWeight: 500, letterSpacing: '-0.2px' }}>Codebase Q&A Agent</div>
        <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 1 }}>
          LangGraph · RAG · Neo4j · GPT-4o-mini
        </div>
      </div>
      {currentRepo && (
        <div style={{
          marginLeft: 'auto', marginRight: 8,
          padding: '3px 10px', borderRadius: 20,
          background: 'rgba(108,143,255,0.1)',
          border: '1px solid rgba(108,143,255,0.25)',
          fontSize: 11, fontFamily: 'var(--mono)', color: 'var(--accent)'
        }}>
          {currentRepo}
        </div>
      )}
      <div style={{
        width: 7, height: 7, borderRadius: '50%',
        background: serverOnline ? 'var(--success)' : 'var(--muted)',
        boxShadow: serverOnline ? '0 0 6px var(--success)' : 'none',
        transition: 'all 0.3s',
        marginLeft: currentRepo ? 0 : 'auto'
      }} title={serverOnline ? 'Server online' : 'Server offline'} />
    </header>
  )
}




