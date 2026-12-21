import { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { Loader } from '../components/Loader';
import { PageViewer } from '../components/PageViewer';
import type { Story } from '../types/story';

interface StorybookPageProps {
  mode?: 'owner' | 'public';
}

export function StorybookPage({ mode = 'owner' }: StorybookPageProps) {
  const { storyId, shareId } = useParams();
  const isPublic = mode === 'public';
  const storyKey = isPublic ? shareId : storyId;
  const [story, setStory] = useState<Story | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const originalRef = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    let active = true;
    if (!storyKey) {
      setError(`Missing ${isPublic ? 'share' : 'story'} ID`);
      setLoading(false);
      return () => { active = false; };
    }

    const loader = isPublic ? api.getPublicStory(storyKey) : api.getStory(storyKey);
    loader
      .then((result) => active && setStory(result))
      .catch((err) => active && setError(err instanceof Error ? err.message : 'Could not load the story'))
      .finally(() => active && setLoading(false));

    return () => { active = false; };
  }, [isPublic, storyKey]);

  const copyShareLink = async () => {
    try {
      const link = isPublic
        ? window.location.href
        : `${window.location.origin}/share/${story?.shareId || story?.storyId || ''}`;
      await navigator.clipboard.writeText(link);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setError('Could not copy the share link. Copy the URL from your browser instead.');
    }
  };

  const playSnippet = async () => {
    const audio = originalRef.current;
    if (!audio) return;
    audio.currentTime = 0;
    await audio.play();
    window.setTimeout(() => audio.pause(), 20000);
  };

  if (loading) return <section className="center-state"><Loader label="Opening Dadi's keepsake..." /></section>;
  if (error) return <section className="center-state"><h1>Could not open this story</h1><p>{error}</p><Link className="button primary" to={isPublic ? '/login' : '/'}>{isPublic ? 'Sign in' : 'Return home'}</Link></section>;
  if (!story) return null;
  if (story.status !== 'READY') {
    return (
      <section className="center-state">
        <p className="eyebrow">{story.status === 'FAILED' ? 'Story unavailable' : 'Story in progress'}</p>
        <h1>{story.status === 'FAILED' ? 'This story could not be finished' : 'This storybook is still being made'}</h1>
        {story.error && <p>{story.error}</p>}
        {!isPublic && (
          <Link className="button primary" to={story.status === 'FAILED' ? '/' : `/stories/${storyId}/processing`}>
            {story.status === 'FAILED' ? 'Create a new story' : 'View progress'}
          </Link>
        )}
        {isPublic && <p>Please check back soon.</p>}
      </section>
    );
  }

  const cover = story.pages[0];
  return (
    <div className="storybook-page">
      <div className="story-toolbar">
        <Link className="back-link" to={isPublic ? '/login' : '/'}>
          {isPublic ? 'Create your own story' : '← Home'}
        </Link>
        <button type="button" className="share-button" onClick={copyShareLink}>
          {copied ? 'Copied!' : 'Share story'} <span aria-hidden="true">↗</span>
        </button>
      </div>

      <section className="storybook-hero">
        <div className="cover-copy">
          <p className="eyebrow">A winter story by {story.grandmotherName || 'Dadi'}</p>
          <h1>{story.title || 'Dadi’s Winter Tales'}</h1>
          <p>Made with love, and kept for the family.</p>
        </div>
        <div className="cover-art">
          {cover?.imageUrl
            ? <img src={cover.imageUrl} alt={`Cover illustration: ${cover.sceneTitle || story.title || 'Winter story'}`} />
            : <div className="placeholder-art"><span>❄</span><small>A story for the family</small></div>}
        </div>
      </section>

      {story.originalAudioUrl && (
        <section className="original-recording">
          <div className="voice-icon" aria-hidden="true">▶</div>
          <div className="original-copy">
            <p className="eyebrow">The original memory</p>
            <h2>Dadi's original voice</h2>
          </div>
          <audio ref={originalRef} controls preload="metadata" src={story.originalAudioUrl} />
          <button type="button" className="button primary snippet-button" onClick={playSnippet}>
            <span aria-hidden="true">▶</span> Play first 20 seconds
          </button>
        </section>
      )}

      <section className="pages-section">
        <div className="section-heading">
          <p className="eyebrow">The storybook</p>
          <h2>Turn the pages</h2>
        </div>
        <PageViewer pages={story.pages} />
      </section>

      <footer className="storybook-footer">
        <span>Preserved with Kahaani Wala Winter</span>
        {story.createdAt && <span>Created {formatDate(story.createdAt)}</span>}
      </footer>
    </div>
  );
}
