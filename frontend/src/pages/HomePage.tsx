import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { config } from '../lib/config';
import { formatDuration } from '../lib/format';
import { useRecorder } from '../hooks/useRecorder';

export function HomePage() {
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const recorder = useRecorder();
  const [grandmotherName, setGrandmotherName] = useState('Dadi');
  const [languageHint, setLanguageHint] = useState('hi-IN');
  const [titleHint, setTitleHint] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [inputMode, setInputMode] = useState<'upload' | 'record'>('upload');
  const [fileUrl, setFileUrl] = useState('');

  const selectedBlob = inputMode === 'record' ? recorder.audioBlob : file;
  const selectedUrl = inputMode === 'record' ? recorder.audioUrl : fileUrl;

  useEffect(() => {
    if (!file) {
      setFileUrl('');
      return;
    }
    const url = URL.createObjectURL(file);
    setFileUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const handleFile = (selected: File | undefined) => {
    if (!selected) return;
    if (selected.size > 50 * 1024 * 1024) {
      setError('Please choose an audio file smaller than 50 MB.');
      return;
    }
    setError('');
    setFile(selected);
  };

  const handleCreate = async () => {
    if (!selectedBlob) {
      setError('Please upload or record an audio story first.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const contentType = selectedBlob.type || (inputMode === 'record' ? 'audio/webm' : 'audio/mpeg');
      const { storyId, uploadUrl } = await api.createStory({
        grandmotherName,
        languageHint,
        titleHint,
        audioContentType: contentType,
      });
      await api.uploadAudio(uploadUrl, selectedBlob, contentType);
      await api.startProcessing(storyId);
      navigate(`/stories/${storyId}/processing`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="home-page">
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">A keepsake for every family</p>
          <h1>Kahaani Wala Winter</h1>
          <p className="hero-lead">Turn Dadi's winter stories into an illustrated storybook your family can keep forever.</p>
          <div className="hero-motif" aria-hidden="true">
            <span>✦</span><span>❄</span><span>✦</span>
          </div>
        </div>
        <div className="hero-illustration" aria-hidden="true">
          <div className="moon">☾</div>
          <div className="house"><span className="roof" /><span className="door" /><span className="window" /></div>
          <div className="pine pine-one">♟</div>
          <div className="pine pine-two">♟</div>
          <div className="snow-ground" />
        </div>
      </section>

      <section className="create-section">
        <div className="create-card">
          <div className="card-heading">
            <p className="eyebrow">Begin a new story</p>
            <h2>What did Dadi remember?</h2>
          </div>
          <div className="form-grid">
            <label>
              Grandmother's name
              <input value={grandmotherName} onChange={(event) => setGrandmotherName(event.target.value)} placeholder="Dadi" />
            </label>
            <label>
              Language
              <select value={languageHint} onChange={(event) => setLanguageHint(event.target.value)}>
                <option value="hi-IN">Hindi (hi-IN)</option>
                <option value="en-IN">English (en-IN)</option>
                <option value="auto">Auto-detect (auto)</option>
              </select>
            </label>
            <label className="full-field">
              Story title hint <span>Optional</span>
              <input value={titleHint} onChange={(event) => setTitleHint(event.target.value)} placeholder="Sardi ki kahaani" />
            </label>
          </div>

          <div className="input-tabs" role="tablist" aria-label="Audio input method">
            <button type="button" role="tab" aria-selected={inputMode === 'upload'} className={inputMode === 'upload' ? 'active' : ''} onClick={() => setInputMode('upload')}>
              Upload audio
            </button>
            <button type="button" role="tab" aria-selected={inputMode === 'record'} className={inputMode === 'record' ? 'active' : ''} onClick={() => setInputMode('record')}>
              Record audio
            </button>
          </div>

          {inputMode === 'upload' ? (
            <div className="upload-box">
              <input ref={fileRef} type="file" accept="audio/*" onChange={(event) => handleFile(event.target.files?.[0])} />
              <button type="button" className="upload-button" onClick={() => fileRef.current?.click()}>
                <span className="upload-icon" aria-hidden="true">＋</span>
                <span><strong>{file ? file.name : 'Choose an audio file'}</strong><small>MP3, WAV, M4A or OGG · up to 50 MB</small></span>
              </button>
            </div>
          ) : (
            <div className="recorder-box">
              <div className={`record-orb ${recorder.isRecording ? 'recording' : ''}`} aria-hidden="true">
                <span />
              </div>
              <div>
                <strong>{recorder.isRecording ? 'Listening...' : "Record Dadi's voice"}</strong>
                <small>{formatDuration(recorder.duration)}</small>
              </div>
              <button type="button" className="button secondary" onClick={recorder.isRecording ? recorder.stop : recorder.start}>
                {recorder.isRecording ? 'Stop' : recorder.audioBlob ? 'Record again' : 'Record'}
              </button>
              {recorder.audioUrl && <button type="button" className="text-button" onClick={recorder.reset}>Reset</button>}
              {recorder.error && <p className="inline-error">{recorder.error}</p>}
            </div>
          )}

          {selectedUrl && (
            <div className="audio-preview">
              <span>Preview</span>
              <audio controls src={selectedUrl} />
            </div>
          )}
          {error && <p className="form-error" role="alert">{error}</p>}
          <button type="button" className="button primary make-button" onClick={handleCreate} disabled={busy}>
            {busy ? 'Preparing your story...' : 'Make Storybook'}
            <span aria-hidden="true">→</span>
          </button>
        </div>
      </section>

      {config.demoStoryId && (
        <div className="demo-link">
          <Link to={`/stories/${config.demoStoryId}`}>See a sample storybook →</Link>
        </div>
      )}
    </div>
  );
}
