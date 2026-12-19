import { useEffect, useRef, useState } from 'react'
import './App.css'

const ACCEPTED = ['image/png', 'image/jpeg']

function App() {
  const [file, setFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [resultUrl, setResultUrl] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)
  const [dragging, setDragging] = useState(false)

  const inputRef = useRef(null)

  // Revoke the previous result whenever a new one replaces it
  useEffect(() => {
    return () => {
      if (resultUrl) URL.revokeObjectURL(resultUrl)
    }
  }, [resultUrl])

  function chooseFile(f) {
    if (!f) return
    if (!ACCEPTED.includes(f.type)) {
      setError('Choose a PNG or JPEG image.')
      return
    }

    setError(null)
    setResultUrl(null)
    setFile(f)

    // Preview of the chosen photo; the previous one is released first
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setPreviewUrl(URL.createObjectURL(f))
  }

  function handleDrop(e) {
    e.preventDefault()
    setDragging(false)
    chooseFile(e.dataTransfer.files[0])
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (!file) return

    setLoading(true)
    setError(null)

    const formData = new FormData()
    formData.append('file', file)

    try {
      const res = await fetch('/api/watercolour', {
        method: 'POST',
        body: formData,
      })

      if (!res.ok) {
        const body = await res.json().catch(() => null)
        setError(body?.detail ?? `Error ${res.status}`)
        return
      }

      const blob = await res.blob()

      setResultUrl((previousUrl) => {
        if (previousUrl) URL.revokeObjectURL(previousUrl)
        return URL.createObjectURL(blob)
      })
    } catch {
      setError('Could not reach the server. Check it is running and try again.')
    } finally {
      setLoading(false)
    }
  }

  function resetPage() {
    window.location.href = '/'
  }

  return (
    <main className="app">
      <header className="intro">
        <h1>Turn a photo into a watercolour painting</h1>
        <p>Upload a PNG or JPEG and download the painted version.</p>
      </header>

      <form onSubmit={handleSubmit} className="form">
        <label
          className={`drop${dragging ? ' is-dragging' : ''}${previewUrl ? ' has-file' : ''}`}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          <input
            ref={inputRef}
            className="visually-hidden"
            type="file"
            accept="image/png, image/jpeg"
            onChange={(e) => chooseFile(e.target.files[0])}
          />

          {previewUrl ? (
            <>
              <img
                className="drop-preview"
                src={previewUrl}
                alt="Your chosen photo"
              />
              <span className="drop-name">{file.name}</span>
              <span className="drop-hint">
                Click or drop to choose a different image
              </span>
            </>
          ) : (
            <>
              <span className="drop-title">
                Drop an image here, or click to choose
              </span>
              <span className="drop-hint">PNG or JPEG</span>
            </>
          )}
        </label>

        <button
          type="submit"
          className="btn"
          disabled={!file || loading}
          aria-busy={loading}
        >
          {loading ? 'Painting…' : 'Make watercolour'}
        </button>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
      </form>

      {resultUrl && (
        <section className="result" aria-label="Your watercolour">
          <figure className="painting">
            <img src={resultUrl} alt="Watercolour version of your photo" />
          </figure>

          <div className="row-container">
            <a
              className="btn btn-quiet"
              href={resultUrl}
              download="watercolour.png"
            >
              Download PNG
            </a>

            <button
              className="btn btn-green"
              type="button"
              onClick={resetPage}
            >
              Try another!
            </button>
          </div>
        </section>
      )}
    </main>
  )
}

export default App