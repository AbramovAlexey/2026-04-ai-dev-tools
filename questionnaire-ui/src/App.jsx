import { useEffect, useState } from 'react'
import './App.css'

export default function App() {
  const [questions, setQuestions] = useState([])
  const [answers, setAnswers] = useState({})
  const [submitted, setSubmitted] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch('/questions')
      .then(res => {
        if (!res.ok) throw new Error('Failed to load questions')
        return res.json()
      })
      .then(data => {
        setQuestions(data)
        setAnswers(Object.fromEntries(data.map(q => [q.id, ''])))
      })
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  const handleChange = (id, value) => {
    setAnswers(prev => ({ ...prev, [id]: value }))
  }

  const handleSubmit = async e => {
    e.preventDefault()
    const body = Object.entries(answers).map(([questionId, answer]) => ({
      questionId: Number(questionId),
      answer,
    }))
    const res = await fetch('/answers', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (res.ok) setSubmitted(true)
  }

  if (loading) return <div className="container">Loading...</div>
  if (error) return <div className="container error">{error}</div>

  if (submitted) {
    return (
      <div className="container center">
        <h1>Thank you!</h1>
        <p>Your answers have been submitted.</p>
      </div>
    )
  }

  return (
    <div className="container">
      <h1>Questionnaire</h1>
      <form onSubmit={handleSubmit}>
        {questions.map(q => (
          <div key={q.id} className="question">
            <label htmlFor={`q${q.id}`}>{q.text}</label>
            <input
              id={`q${q.id}`}
              type="text"
              value={answers[q.id] ?? ''}
              onChange={e => handleChange(q.id, e.target.value)}
              required
            />
          </div>
        ))}
        <button type="submit">Submit</button>
      </form>
    </div>
  )
}
