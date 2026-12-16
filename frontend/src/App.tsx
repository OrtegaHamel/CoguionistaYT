import { useEffect, useRef, useState, type FormEvent } from 'react'
import ReactMarkdown from 'react-markdown'
import './App.css'

type Citation = {
  numero: number
  fuente: string
  fragmento: string
}

type QueryMetrics = {
  tiempo_ms: Record<string, number>
  tiempo_total_ms: number
  tokens: { entrada: number; salida: number; total: number } | null
  costo_estimado_usd: number | null
  k: number
  chunks_descartados: number
  version_prompt: string
}

type QueryResponse = {
  respuesta: string
  fuentes: string[]
  citas: Citation[]
  metricas: QueryMetrics
  resumen_conversacion?: string | null
}

type ConversationTurn = {
  pregunta: string
  respuesta: string
}

type ApiError = {
  mensaje?: string
  campos?: { campo: string; problema: string }[]
}

type ApiStatus = 'checking' | 'online' | 'offline'

const API_URL = (
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')

const suggestions = [
  '¿Qué hace que un título de YouTube sea claro?',
  '¿Cómo puedo mejorar el gancho de mi video?',
  'Ayúdame a estructurar un guion que mantenga la atención.',
]

type IconName = 'menu' | 'search' | 'spark' | 'copy' | 'check' | 'arrow'

function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {name === 'menu' && (
        <>
          <path d="M4 7h16M4 12h16M4 17h16" />
        </>
      )}
      {name === 'search' && (
        <>
          <circle cx="10.8" cy="10.8" r="6.8" />
          <path d="m16 16 4.2 4.2" />
        </>
      )}
      {name === 'spark' && (
        <>
          <path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" />
          <path d="m19 15 .9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15Z" />
        </>
      )}
      {name === 'copy' && (
        <>
          <rect x="8" y="8" width="12" height="12" rx="2" />
          <path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3" />
        </>
      )}
      {name === 'check' && <path d="m5 12 4 4L19 6" />}
      {name === 'arrow' && (
        <>
          <path d="M7 17 17 7M7 7h10v10" />
        </>
      )}
    </svg>
  )
}

function BrandMark({ small = false }: { small?: boolean }) {
  return (
    <span className={`brand-mark${small ? ' brand-mark-small' : ''}`} aria-hidden="true">
      <svg viewBox="0 0 40 40" fill="none">
        <rect width="40" height="40" rx="13" fill="currentColor" />
        <path
          d="M25.8 13.8a9 9 0 1 0 0 12.4M28.5 11.5v5.8m-2.9-2.9h5.8"
          stroke="white"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </svg>
    </span>
  )
}

function formatDuration(milliseconds: number) {
  return milliseconds >= 1000
    ? `${(milliseconds / 1000).toFixed(1)} s`
    : `${Math.round(milliseconds)} ms`
}

function App() {
  const [question, setQuestion] = useState('')
  const [submittedQuestion, setSubmittedQuestion] = useState('')
  const [result, setResult] = useState<QueryResponse | null>(null)
  const [conversationSummary, setConversationSummary] = useState('')
  const [history, setHistory] = useState<ConversationTurn[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copyState, setCopyState] = useState<'idle' | 'copied'>('idle')
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')
  const [menuOpen, setMenuOpen] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const controller = new AbortController()

    fetch(`${API_URL}/salud`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('API no disponible')
        setApiStatus('online')
      })
      .catch(() => {
        if (!controller.signal.aborted) setApiStatus('offline')
      })

    return () => controller.abort()
  }, [])

  async function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const cleanQuestion = question.trim()

    if (cleanQuestion.length < 3) {
      setError('Escribe una pregunta de al menos 3 caracteres.')
      inputRef.current?.focus()
      return
    }

    setError('')
    setLoading(true)
    setResult(null)
    setSubmittedQuestion(cleanQuestion)
    setQuestion('')
    inputRef.current?.focus()

    try {
      const response = await fetch(`${API_URL}/consulta`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          pregunta: cleanQuestion,
          k: 4,
          resumen: conversationSummary,
          historial: history,
        }),
      })
      const payload = (await response.json()) as QueryResponse | ApiError

      if (!response.ok) {
        const apiError = payload as ApiError
        const fieldErrors = apiError.campos
          ?.map((field) => `${field.campo}: ${field.problema}`)
          .join(' ')
        throw new Error(fieldErrors || apiError.mensaje || 'No se pudo completar la consulta.')
      }

      const queryResult = payload as QueryResponse
      setResult(queryResult)
      const nextHistory = [
        ...history,
        {
          pregunta: cleanQuestion,
          respuesta: queryResult.respuesta.slice(0, 4000),
        },
      ]
      if (queryResult.resumen_conversacion) {
        setConversationSummary(queryResult.resumen_conversacion)
        setHistory(nextHistory.slice(-10))
      } else {
        setHistory(nextHistory.slice(-15))
      }
      setApiStatus('online')
    } catch (requestError) {
      setQuestion((currentQuestion) => currentQuestion || cleanQuestion)
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'No se pudo conectar con el servicio.',
      )
      if (requestError instanceof TypeError) setApiStatus('offline')
    } finally {
      setLoading(false)
    }
  }

  async function copyAnswer() {
    if (!result) return
    try {
      await navigator.clipboard.writeText(result.respuesta)
      setCopyState('copied')
      window.setTimeout(() => setCopyState('idle'), 1800)
    } catch {
      setError('No se pudo copiar automáticamente. Selecciona y copia la respuesta.')
    }
  }

  function chooseSuggestion(suggestion: string) {
    setQuestion(suggestion)
    setError('')
    inputRef.current?.focus()
  }

  const statusText = {
    checking: 'Conectando',
    online: 'Servicio disponible',
    offline: 'API desconectada',
  }[apiStatus]

  return (
    <div className="app-shell" id="inicio">
      <header className="topbar">
        <div className="topbar-brand">
          <button
            className="icon-button menu-button"
            type="button"
            aria-label={menuOpen ? 'Cerrar menú' : 'Abrir menú'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <Icon name="menu" />
          </button>
          <a className="brand" href="#inicio" aria-label="Coguionista, inicio">
            <BrandMark />
            <span className="brand-copy">
              <strong>coguionista</strong>
              <small>Estudio de Ideas</small>
            </span>
          </a>
        </div>

        <form className="search-form" role="search" onSubmit={submitQuestion}>
          <label className="sr-only" htmlFor="question">
            Pregunta para tu copiloto
          </label>
          <input
            id="question"
            ref={inputRef}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Pregunta por una idea, un título o un guion"
            maxLength={500}
            autoComplete="off"
          />
          <button
            className="search-submit"
            type="submit"
            aria-label="Enviar pregunta"
            disabled={loading}
          >
            <Icon name="search" size={21} />
          </button>
        </form>

        <div className="topbar-status" aria-live="polite">
          <span className={`status-dot status-${apiStatus}`} />
          <span>{statusText}</span>
        </div>
      </header>

      {menuOpen && (
        <nav className="menu-popover" aria-label="Navegación">
          <a href="#respuesta" onClick={() => setMenuOpen(false)}>
            <Icon name="spark" size={18} />
            Tu espacio creativo
          </a>
          <a href="#fuentes" onClick={() => setMenuOpen(false)}>
            Fuentes de respuesta
          </a>
          <a href="#acerca" onClick={() => setMenuOpen(false)}>
            Cómo funciona
          </a>
        </nav>
      )}

      <main className="page-content">
        <div className="watch-grid">
          <section className="main-column" id="respuesta">
            <div className={`answer-player${result ? ' has-result' : ''}`}>
              <div className="player-glow player-glow-one" />
              <div className="player-glow player-glow-two" />
              <div className="player-grid" />

              <div className="player-topline">
                <span className="player-brand">
                  <BrandMark small />
                  <span>COGUIONISTA / RESPUESTA ASISTIDA</span>
                </span>
                <span className="player-chip">
                  <span className="player-chip-dot" />
                  {loading ? 'CONSULTANDO' : result ? 'BASADO EN TU CORPUS' : 'CREA CON INTENCIÓN'}
                </span>
              </div>

              {loading ? (
                <div className="player-state loading-state" role="status" aria-live="polite">
                  <span className="loading-spinner" />
                  <h1>Buscando el mejor enfoque…</h1>
                  <p>Revisando el conocimiento del proyecto y preparando una respuesta.</p>
                </div>
              ) : result ? (
                <div className="player-answer">
                  <div className="answer-kicker">
                    <Icon name="spark" size={17} />
                    <span>UNA IDEA PARA LLEVAR A PANTALLA</span>
                  </div>
                  <h1>Tu respuesta</h1>
                  <div className="answer-markdown">
                    <ReactMarkdown>{result.respuesta}</ReactMarkdown>
                  </div>
                  <div className="player-source-count">
                    {result.citas.length} {result.citas.length === 1 ? 'fragmento consultado' : 'fragmentos consultados'}
                  </div>
                </div>
              ) : (
                <div className="player-state empty-state">
                  <div className="orbit-art" aria-hidden="true">
                    <span className="orbit orbit-outer" />
                    <span className="orbit orbit-inner" />
                    <span className="orbit-core"><Icon name="spark" size={32} /></span>
                    <span className="orbit-tag orbit-tag-one">IDEA</span>
                    <span className="orbit-tag orbit-tag-two">GUION</span>
                    <span className="orbit-tag orbit-tag-three">SEO</span>
                  </div>
                  <p className="empty-eyebrow">IDEAS PARA MEJORAR TU GUION</p>
                  <h1>Comienza con una pregunta<br />y mejora tu guion.</h1>
                  <p className="empty-caption">
                    Escribe tu pregunta en el buscador para comenzar.
                  </p>
                </div>
              )}

              <div className="player-bottomline">
                <span>IDEA · GUIÓN · SEO</span>
                <span>01 / 01</span>
              </div>
            </div>

            {error && (
              <div className="error-banner" role="alert">
                <span className="error-mark">!</span>
                <span>{error}</span>
              </div>
            )}

            <div className="video-heading">
              <div>
                <p className="section-eyebrow">{result ? 'TU CONSULTA' : 'ESTUDIO DE IDEAS'}</p>
                <h2>
                  {result
                    ? submittedQuestion
                    : 'Ideas claras para videos que conectan'}
                </h2>
                <p className="video-subtitle">
                  {result
                    ? 'Respuesta generada con referencias al conocimiento del proyecto.'
                    : 'Un espacio para pensar títulos, guiones y estrategias de contenido.'}
                </p>
              </div>
              {result && (
                <button className="copy-button" type="button" onClick={copyAnswer}>
                  <Icon name={copyState === 'copied' ? 'check' : 'copy'} size={17} />
                  {copyState === 'copied' ? 'Copiado' : 'Copiar respuesta'}
                </button>
              )}
            </div>

            <div className="creator-row">
              <BrandMark />
              <div className="creator-info">
                <strong>Coguionista</strong>
                <span>Tu copiloto de escritura · Respuestas con fuentes</span>
              </div>
              <span className="grounded-badge">
                <span className="grounded-dot" />
                CONTEXTO VERIFICABLE
              </span>
            </div>

            {result && (
              <section className="sources-section" id="fuentes">
                <div className="section-heading">
                  <div>
                    <p className="section-eyebrow">REFERENCIAS</p>
                    <h3>Fuentes de la respuesta</h3>
                  </div>
                  <span className="source-count-badge">{result.citas.length} fragmentos</span>
                </div>
                {result.citas.length > 0 ? (
                  <div className="citation-list">
                    {result.citas.map((citation) => (
                      <article className="citation-card" key={`${citation.numero}-${citation.fuente}`}>
                        <div className="citation-number">[{citation.numero}]</div>
                        <div>
                          <h4>{citation.fuente}</h4>
                          <p>{citation.fragmento}</p>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="no-sources">No se recuperaron fragmentos para esta consulta.</p>
                )}
              </section>
            )}
          </section>

          <aside className="side-column">
            <section className="side-card suggestions-card">
              <div className="side-card-heading">
                <span className="side-icon"><Icon name="spark" size={18} /></span>
                <div>
                  <p className="section-eyebrow">PUNTO DE PARTIDA</p>
                  <h3>Prueba con una idea</h3>
                </div>
              </div>
              <div className="suggestion-list">
                {suggestions.map((suggestion, index) => (
                  <button
                    className="suggestion-button"
                    key={suggestion}
                    type="button"
                    onClick={() => chooseSuggestion(suggestion)}
                  >
                    <span className="suggestion-index">0{index + 1}</span>
                    <span>{suggestion}</span>
                    <Icon name="arrow" size={15} />
                  </button>
                ))}
              </div>
              <p className="side-footnote">Elige una sugerencia para cargarla en el buscador.</p>
            </section>

            {result ? (
              <section className="side-card metrics-card" aria-label="Métricas de consulta">
                <div className="side-card-heading">
                  <span className="side-icon side-icon-muted"><Icon name="check" size={18} /></span>
                  <div>
                    <p className="section-eyebrow">DETALLES</p>
                    <h3>Esta respuesta</h3>
                  </div>
                </div>
                <div className="metric-row">
                  <span>Tiempo total</span>
                  <strong>{formatDuration(result.metricas.tiempo_total_ms)}</strong>
                </div>
                <div className="metric-row">
                  <span>Tokens · entrada / salida</span>
                  <strong>
                    {result.metricas.tokens
                      ? `${result.metricas.tokens.entrada} / ${result.metricas.tokens.salida}`
                      : 'No disponible'}
                  </strong>
                </div>
                <div className="metric-row">
                  <span>Costo estimado*</span>
                  <strong>
                    {result.metricas.costo_estimado_usd === null
                      ? 'No disponible'
                      : `US$ ${result.metricas.costo_estimado_usd.toFixed(6)}`}
                  </strong>
                </div>
                <p className="side-footnote">* Estimación de generación; no incluye embeddings.</p>
              </section>
            ) : (
              <section className="side-card about-card" id="acerca">
                <p className="section-eyebrow">CÓMO TE AYUDA</p>
                <h3>De la idea al siguiente paso.</h3>
                <p>
                  El copiloto consulta el corpus del proyecto, organiza la respuesta
                  y muestra las fuentes para que puedas profundizar.
                </p>
                <div className="about-divider" />
                <div className="about-detail">
                  <span className="about-check"><Icon name="check" size={14} /></span>
                  Títulos y miniaturas
                </div>
                <div className="about-detail">
                  <span className="about-check"><Icon name="check" size={14} /></span>
                  Estructura y retención
                </div>
                <div className="about-detail">
                  <span className="about-check"><Icon name="check" size={14} /></span>
                  Planificación y descubrimiento
                </div>
              </section>
            )}
          </aside>
        </div>
      </main>

      <footer className="page-footer">
        <span>COGUIONISTA · ESTUDIO DE IDEAS</span>
        <span>Respuestas asistidas por IA; verifica las recomendaciones antes de publicar.</span>
      </footer>
    </div>
  )
}

export default App
