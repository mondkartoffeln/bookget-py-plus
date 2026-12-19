import React from 'react';

export interface TaskCardProps {
  id: string;
  name: string;
  progress: number;
  status: 'downloading' | 'completed' | 'error';
  message?: string;
  onCancel?: (id: string) => void;
}

const STATUS: Record<TaskCardProps['status'], { cls: string; label: string }> = {
  downloading: { cls: 'running', label: '下载中' },
  completed: { cls: 'completed', label: '已完成' },
  error: { cls: 'failed', label: '失败' },
};

function firstGlyph(text: string): string {
  const trimmed = String(text || '书').trim();
  return Array.from(trimmed)[0]?.toUpperCase() || '书';
}

function toneFor(text: string): string {
  let hash = 0;
  for (const char of String(text || '')) hash = (hash * 31 + char.charCodeAt(0)) % 9973;
  return `tone-${Math.abs(hash) % 6}`;
}

/** One task card in the GO+-style download-task list. */
export const TaskCard: React.FC<TaskCardProps> = ({
  id, name, progress, status, message, onCancel,
}) => {
  const state = STATUS[status];
  const percent = Math.max(0, Math.min(100, Number(progress) || 0));
  const detail = message || state.label;
  const waiting = status === 'downloading' && percent === 0;

  return (
    <article className={`task-card is-${state.cls}`} data-id={id}>
      <div className={`task-avatar ${toneFor(id)}`}>{firstGlyph(name)}</div>
      <div className="task-main">
        <div className="task-top">
          <h3 className="task-name" title={name}>{name}</h3>
          <span className={`status-pill status-${state.cls}`}>
            <span className="status-dot" />{state.label}
          </span>
        </div>
        <div className="task-meta"><span>Python版+</span></div>
        <div className="task-progress-block">
          <div className="task-progress-row">
            <span className="task-progress-label">{detail}</span>
            <strong className="task-progress-percent">{percent}%</strong>
          </div>
          <div className={`task-progress${waiting ? ' is-waiting' : ''}`} role="progressbar"
               aria-label={`${name} 下载进度`} aria-valuemin={0} aria-valuemax={100}
               aria-valuenow={percent} aria-valuetext={`${detail} ${percent}%`}>
            <span className="task-progress-fill" style={{ width: `${percent}%` }} />
          </div>
        </div>
        {status === 'downloading' && onCancel && (
          <div className="task-actions">
            <button className="task-action stop" type="button" onClick={() => onCancel(id)}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 8h8v8H8z" /></svg>
              停止
            </button>
          </div>
        )}
      </div>
    </article>
  );
};
