import { useEffect, useState } from 'react';
import type { StoryPage } from '../types/story';

export function PageViewer({ pages, initialPage = 0 }: { pages: StoryPage[]; initialPage?: number }) {
  const [index, setIndex] = useState(initialPage);

  useEffect(() => setIndex(initialPage), [initialPage, pages]);
  if (!pages.length) return null;

  const page = pages[index];
  const move = (next: number) => setIndex(Math.max(0, Math.min(pages.length - 1, next)));

  return (
    <section className="page-viewer" aria-label="Story pages">
      <div className="book-page">
        <div className="page-art">
          {page.imageUrl
            ? <img src={page.imageUrl} alt={`Illustration for page ${page.pageNum}: ${page.sceneTitle || ''}`} />
            : <div className="placeholder-art"><span>❄</span><small>Illustration coming soon</small></div>}
        </div>
        <div className="page-copy">
          {page.sceneTitle && <p className="eyebrow">Chapter {page.pageNum}</p>}
          {page.sceneTitle && <h3>{page.sceneTitle}</h3>}
          <p className="story-text">{page.text}</p>
          {page.audioUrl && (
            <div className="narration-player">
              <span>Page narration</span>
              <audio controls preload="metadata" src={page.audioUrl} />
            </div>
          )}
        </div>
      </div>
      <div className="page-controls">
        <button type="button" onClick={() => move(index - 1)} disabled={index === 0} aria-label="Previous page">←</button>
        <div className="page-dots" aria-label={`Page ${index + 1} of ${pages.length}`}>
          {pages.map((_, dot) => (
            <button key={dot} type="button" className={dot === index ? 'active' : ''} onClick={() => move(dot)} aria-label={`Go to page ${dot + 1}`} />
          ))}
        </div>
        <button type="button" onClick={() => move(index + 1)} disabled={index === pages.length - 1} aria-label="Next page">→</button>
      </div>
    </section>
  );
}
