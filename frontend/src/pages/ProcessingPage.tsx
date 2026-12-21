import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../lib/api';
import type { StoryStatus } from '../types/story';

const stages: { status: StoryStatus; title: string; description: string }[] = [
  { status: 'UPLOADING', title: 'Upload received', description: 'Keeping Dadi’s voice safe' },
  { status: 'TRANSCRIBING', title: 'Transcribing voice', description: 'Listening carefully to every word' },
  { status: 'STRUCTURING', title: 'Structuring the story', description: 'Finding the scenes and memorable lines' },
  { status: 'ILLUSTRATING', title: 'Painting illustrations', description: 'Giving each memory a warm winter scene' },
  { status: 'NARRATING', title: 'Recording narration', description: 'Preparing the storybook to read aloud' },
  { status: 'READY', title: 'Ready', description: 'The keepsake is ready to share' },
];

export function ProcessingPage() {
  const { storyId } = useParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState<StoryStatus>('UPLOADING');
  const [error, setError] = useState('');
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const result = await api.getStatus(storyId!);
        if (!active) return;
        setStatus(result.status);
        setError(result.error || '');
        if (result.status === 'READY') {
          navigate(`/stories/${storyId}`, { replace: true });
          return;
        }
        if (result.status === 'FAILED') return;
        timerRef.current = window.setTimeout(poll, 5000);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Could not check processing status');
      }
    };
    poll();
    return () => {
      active = false;
      if (timerRef.current) window.clearTimeout(timerRef.current);
    };
  }, [storyId, navigate]);

  const retry = async () => {
    setError('');
    setStatus('TRANSCRIBING');
    await api.startProcessing(storyId!);
  };

  const currentIndex = stages.findIndex((stage) => stage.status === status);

  return (
    <section className="processing-page">
      <div className="processing-card">
        <p className="eyebrow">Please keep this page open</p>
        <h1>Making Dadi's storybook...</h1>
        <p className="processing-note">This can take a few minutes. You can keep this page open.</p>
        <div className="stepper">
          {stages.map((stage, index) => (
            <div key={stage.status} className={`step ${index < currentIndex ? 'complete' : ''} ${index === currentIndex ? 'current' : ''}`}>
              <div className="step-marker">{index < currentIndex ? '✓' : index + 1}</div>
              <div><strong>{stage.title}</strong><small>{stage.description}</small></div>
            </div>
          ))}
        </div>
        {status === 'FAILED' && (
          <div className="processing-error" role="alert">
            <strong>We could not finish this story.</strong>
            <p>{error || 'Please try processing again.'}</p>
            <div className="button-row">
              <button type="button" className="button primary" onClick={retry}>Retry processing</button>
              <Link className="button secondary" to="/">Try again</Link>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
