import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <section className="center-state">
      <p className="eyebrow">404</p>
      <h1>This page wandered away</h1>
      <p>The story you are looking for may have moved or does not exist.</p>
      <Link className="button primary" to="/">Return home</Link>
    </section>
  );
}
