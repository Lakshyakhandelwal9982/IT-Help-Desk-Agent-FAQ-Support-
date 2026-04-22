import { useState, useRef, useEffect } from 'react'
import {
  Send, Star, CheckCircle, XCircle, AlertCircle,
  Zap, Clock, Sparkles, ThumbsUp,
} from 'lucide-react'
import api from '../lib/api'
import Layout from '../components/Layout'

function formatTime(date) {
  return new Date(date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

function renderContent(text) {
  if (!text) return null
  const lines = text.split('\n')
  return lines.map((line, i) => {
    const html = line
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/`(.*?)`/g, '<code class="bg-slate-100 text-slate-800 px-1 py-0.5 rounded text-xs font-mono">$1</code>')
    return (
      <p
        key={i}
        className={i > 0 && line ? 'mt-1.5' : i > 0 ? 'mt-0.5' : ''}
        dangerouslySetInnerHTML={{ __html: html || '&nbsp;' }}
      />
    )
  })
}

function TypingIndicator() {
  return (
    <div className="flex items-start gap-3 animate-fade-in">
      <div className="w-8 h-8 rounded-full gradient-brand flex items-center justify-center flex-shrink-0 shadow-soft">
        <Zap size={13} className="text-white" />
      </div>
      <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-sm px-4 py-3 shadow-soft">
        <div className="flex gap-1.5 items-center h-4">
          {[0, 1, 2].map(i => (
            <div
              key={i}
              className="w-2 h-2 bg-slate-400 rounded-full animate-bounce-dot"
              style={{ animationDelay: `${i * 0.16}s` }}
            />
          ))}
        </div>
      </div>
    </div>
  )
}

function Message({ msg }) {
  const isUser = msg.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end gap-2.5 animate-slide-up">
        <div className="max-w-[72%]">
          <div className="bg-brand-600 text-white rounded-2xl rounded-br-sm px-4 py-3 text-sm shadow-soft leading-relaxed">
            {renderContent(msg.content)}
          </div>
          <div className="text-right mt-1">
            <span className="text-xs text-slate-400">{formatTime(msg.time)}</span>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex items-start gap-3 animate-slide-up">
      <div className="w-8 h-8 rounded-full gradient-brand flex items-center justify-center flex-shrink-0 shadow-soft mt-0.5">
        <Zap size={13} className="text-white" />
      </div>
      <div className="max-w-[72%] space-y-1">
        <div className={`rounded-2xl rounded-tl-sm px-4 py-3 text-sm shadow-soft leading-relaxed ${
          msg.isEscalated
            ? 'bg-amber-50 border border-amber-200 text-slate-800'
            : 'bg-white border border-slate-200 text-slate-800'
        }`}>
          {renderContent(msg.content)}
          {msg.isEscalated && (
            <div className="mt-2.5 flex items-center gap-1.5 text-amber-700 text-xs font-medium bg-amber-100 rounded-lg px-2.5 py-1.5">
              <AlertCircle size={12} />
              Ticket raised — IT team will respond within 4 hours
            </div>
          )}
          {msg.sourceRefs?.length > 0 && (
            <div className="mt-2.5 pt-2 border-t border-slate-100">
              <span className="text-xs text-slate-400">Source: {msg.sourceRefs.join(', ')}</span>
            </div>
          )}
          {msg.confidence === 'HIGH' && !msg.isEscalated && (
            <div className="mt-2 flex items-center gap-1 text-xs text-emerald-600">
              <Sparkles size={10} /> High confidence answer
            </div>
          )}
        </div>
        <div>
          <span className="text-xs text-slate-400">{formatTime(msg.time)}</span>
        </div>
      </div>
    </div>
  )
}

function StepConfirm({ onYes, onNo, stepNum, totalSteps }) {
  return (
    <div className="flex flex-col gap-2.5 animate-slide-up pl-11">
      {stepNum != null && totalSteps && (
        <div className="flex items-center gap-2">
          <div className="h-1 flex-1 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-brand-500 rounded-full transition-all duration-500"
              style={{ width: `${((stepNum + 1) / totalSteps) * 100}%` }}
            />
          </div>
          <span className="text-xs text-slate-400 flex-shrink-0">Step {stepNum + 1}/{totalSteps}</span>
        </div>
      )}
      <div className="flex gap-2">
        <button
          onClick={onYes}
          className="btn-success text-sm px-5 py-2.5"
        >
          <CheckCircle size={14} /> Yes, it worked!
        </button>
        <button
          onClick={onNo}
          className="btn-danger text-sm px-5 py-2.5"
        >
          <XCircle size={14} /> No, still an issue
        </button>
      </div>
    </div>
  )
}

function RatingPrompt({ onRate }) {
  const [hovered, setHovered] = useState(0)
  const [selected, setSelected] = useState(0)
  const labels = ['', 'Poor', 'Fair', 'Good', 'Great', 'Excellent']

  const handleRate = (n) => {
    setSelected(n)
    setTimeout(() => onRate(n), 300)
  }

  return (
    <div className="flex flex-col gap-3 animate-slide-up pl-11">
      <div className="bg-white border border-slate-200 rounded-xl px-4 py-4 shadow-soft inline-flex flex-col gap-2">
        <div className="flex items-center gap-1.5 text-sm text-slate-600">
          <ThumbsUp size={14} className="text-brand-500" />
          <span className="font-medium">How was this interaction?</span>
        </div>
        <div className="flex items-center gap-1">
          {[1, 2, 3, 4, 5].map(n => (
            <button
              key={n}
              onMouseEnter={() => setHovered(n)}
              onMouseLeave={() => setHovered(0)}
              onClick={() => handleRate(n)}
              className="transition-all duration-150 hover:scale-110"
            >
              <Star
                size={28}
                className={`transition-colors ${
                  n <= (hovered || selected)
                    ? 'text-amber-400 fill-amber-400'
                    : 'text-slate-200 fill-slate-200'
                }`}
              />
            </button>
          ))}
        </div>
        {(hovered > 0 || selected > 0) && (
          <p className="text-xs text-slate-500 animate-fade-in">
            {labels[hovered || selected]}
          </p>
        )}
      </div>
    </div>
  )
}

function WelcomeBanner() {
  return (
    <div className="flex flex-col items-center justify-center h-full text-center px-8 py-16 animate-fade-in">
      <div className="w-14 h-14 rounded-2xl gradient-brand flex items-center justify-center shadow-lift mb-4">
        <Zap size={22} className="text-white" />
      </div>
      <h2 className="text-xl font-bold text-slate-900 mb-2">IT Help Desk Agent</h2>
      <p className="text-slate-500 max-w-md text-sm leading-relaxed mb-8">
        Ask me anything about IT — Wi-Fi, VPN, assets, software, policies, or troubleshooting. I'll guide you step by step.
      </p>
      <div className="grid grid-cols-2 gap-2 w-full max-w-sm text-left">
        {[
          'How do I connect to the office Wi-Fi?',
          'I need VPN access for remote work',
          'My laptop won\'t turn on',
          'Where is the IT helpdesk?',
        ].map(q => (
          <div key={q} className="bg-white border border-slate-200 rounded-lg px-3 py-2.5 text-xs text-slate-600 hover:border-brand-300 hover:text-brand-600 cursor-pointer transition-all shadow-soft">
            {q}
          </div>
        ))}
      </div>
    </div>
  )
}

export default function Chat() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState(null)
  const [awaitingStep, setAwaitingStep] = useState(false)
  const [stepInfo, setStepInfo] = useState(null)
  const [showRating, setShowRating] = useState(false)
  const [ratedSession, setRatedSession] = useState(null)
  const bottomRef = useRef(null)
  const inputRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, awaitingStep, showRating, loading])

  const sendMessage = async (text, stepResolved = undefined) => {
    if (!text?.trim() && stepResolved === undefined) return

    const userContent = text || (stepResolved ? '✓ Yes, that resolved it' : '✗ No, still not working')

    setMessages(prev => [...prev, { role: 'user', content: userContent, time: new Date() }])
    setInput('')
    setLoading(true)
    setAwaitingStep(false)
    setStepInfo(null)
    setShowRating(false)

    try {
      const res = await api.post('/chat/query', {
        message: text || 'step_response',
        session_id: sessionId,
        step_resolved: stepResolved !== undefined ? stepResolved : null,
      })
      const d = res.data
      setSessionId(d.session_id)

      setMessages(prev => [...prev, {
        role: 'assistant',
        content: d.answer,
        time: new Date(),
        isEscalated: d.is_escalated,
        sourceRefs: d.source_references,
        confidence: d.confidence,
      }])

      if (d.is_troubleshooting && !d.is_resolved && !d.is_escalated) {
        setAwaitingStep(true)
        setStepInfo({ current: d.current_step, total: d.total_steps })
      }
      if (d.show_rating) {
        setShowRating(true)
        setRatedSession(d.session_id)
      }
      if (d.is_resolved || d.is_escalated) setSessionId(null)
    } catch {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Something went wrong. Please try again or contact IT support directly.',
        time: new Date(),
      }])
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 100)
    }
  }

  const handleRate = async (rating) => {
    setShowRating(false)
    try {
      await api.post('/chat/rate', { session_id: ratedSession, rating })
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Thank you for the ${rating}-star rating! Is there anything else I can help you with?`,
        time: new Date(),
      }])
    } catch {}
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!loading && !awaitingStep && input.trim()) sendMessage(input)
    }
  }

  return (
    <Layout>
      <div className="flex flex-col h-full">
        {/* Header */}
        <div className="bg-white border-b border-slate-200 px-6 py-4 flex items-center gap-3 flex-shrink-0">
          <div className="w-8 h-8 rounded-lg gradient-brand flex items-center justify-center shadow-soft">
            <Zap size={14} className="text-white" />
          </div>
          <div>
            <h2 className="font-semibold text-slate-900 text-sm">IT Support Chat</h2>
            <div className="flex items-center gap-1.5 mt-0.5">
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
              <span className="text-xs text-slate-400">Agent online</span>
            </div>
          </div>
          <div className="ml-auto flex items-center gap-1.5 text-xs text-slate-400">
            <Clock size={12} />
            <span>Response in seconds</span>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto scrollbar-thin px-6 py-6">
          {messages.length === 0 ? (
            <WelcomeBanner />
          ) : (
            <div className="space-y-5 max-w-3xl mx-auto">
              {messages.map((msg, i) => <Message key={i} msg={msg} />)}
              {awaitingStep && (
                <StepConfirm
                  onYes={() => sendMessage('', true)}
                  onNo={() => sendMessage('', false)}
                  stepNum={stepInfo?.current}
                  totalSteps={stepInfo?.total}
                />
              )}
              {showRating && <RatingPrompt onRate={handleRate} />}
              {loading && <TypingIndicator />}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="bg-white border-t border-slate-200 px-6 py-4 flex-shrink-0">
          <div className="max-w-3xl mx-auto">
            <div className={`flex items-end gap-3 bg-slate-50 border rounded-xl px-4 py-3 transition-all ${
              loading || awaitingStep
                ? 'border-slate-200 opacity-60'
                : 'border-slate-200 focus-within:border-brand-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-brand-100'
            }`}>
              <textarea
                ref={inputRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder={awaitingStep ? 'Use the buttons above to respond…' : 'Ask your IT question… (Enter to send)'}
                rows={1}
                disabled={loading || awaitingStep}
                className="flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 resize-none focus:outline-none leading-relaxed max-h-32 scrollbar-thin"
                style={{ minHeight: '24px' }}
                onInput={e => {
                  e.target.style.height = 'auto'
                  e.target.style.height = Math.min(e.target.scrollHeight, 128) + 'px'
                }}
              />
              <button
                onClick={() => sendMessage(input)}
                disabled={loading || !input.trim() || awaitingStep}
                className="flex-shrink-0 w-8 h-8 bg-brand-600 hover:bg-brand-700 disabled:opacity-30 disabled:cursor-not-allowed text-white rounded-lg flex items-center justify-center transition-all duration-150 active:scale-95"
              >
                <Send size={14} />
              </button>
            </div>
            <p className="text-center text-xs text-slate-400 mt-2">
              Powered by Claude · Answers based on your IT knowledge base
            </p>
          </div>
        </div>
      </div>
    </Layout>
  )
}
