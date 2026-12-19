import React from 'react';
import { TaskCard, type TaskCardProps } from './TaskCard';

export interface TaskListProps {
  tasks: TaskCardProps[];
  onCancel?: (taskId: string) => void;
}

const EMPTY_COPY = {
  all: ['还没有下载任务', '把馆藏页面交给上面的输入框。下载进度和结果都会留在这里。'],
  active: ['现在没有进行中的下载', '新的任务会出现在这里。也可以在上面粘贴一个地址开始。'],
  done: ['还没有已结束的任务', '下载完成后，可以在这里回看结果。'],
} as const;

export const TaskList: React.FC<TaskListProps> = ({ tasks, onCancel }) => {
  const [filter, setFilter] = React.useState<'all' | 'active' | 'done'>('all');
  const filtered = tasks.filter((task) => {
    if (filter === 'active') return task.status === 'downloading';
    if (filter === 'done') return task.status !== 'downloading';
    return true;
  });
  const copy = EMPTY_COPY[filter];

  return (
    <>
      <div className="section-head">
        <div className="section-title">
          <h2>下载任务</h2>
          <span className="section-count">{tasks.length}</span>
        </div>
        <div className="section-tools">
          <div className="filter-switch" role="group" aria-label="筛选任务">
            {([['all', '全部'], ['active', '进行中'], ['done', '已结束']] as const).map(([id, label]) => (
              <button key={id} type="button" className={filter === id ? 'is-active' : ''}
                      onClick={() => setFilter(id)}>{label}</button>
            ))}
          </div>
        </div>
      </div>
      <div className="task-list" aria-live="polite">
        {filtered.length === 0 ? (
          <div className="empty-state task-empty">
            <div className="empty-icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3v12" /><path d="m7.5 10.5 4.5 4.5 4.5-4.5" /><path d="M4 20h16" />
              </svg>
            </div>
            <strong>{copy[0]}</strong>
            <p>{copy[1]}</p>
          </div>
        ) : filtered.map((task) => (
          <TaskCard key={task.id} {...task} onCancel={onCancel} />
        ))}
      </div>
    </>
  );
};
