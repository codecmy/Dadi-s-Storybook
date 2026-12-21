import type { StoryStatus } from '../types/story';

const labels: Record<StoryStatus, string> = {
  CREATED: 'Created',
  UPLOADING: 'Uploading',
  TRANSCRIBING: 'Transcribing',
  STRUCTURING: 'Structuring',
  ILLUSTRATING: 'Illustrating',
  NARRATING: 'Recording',
  READY: 'Ready',
  FAILED: 'Failed',
};

export function StatusBadge({ status }: { status: StoryStatus }) {
  return <span className={`status-badge status-${status.toLowerCase()}`}>{labels[status]}</span>;
}
