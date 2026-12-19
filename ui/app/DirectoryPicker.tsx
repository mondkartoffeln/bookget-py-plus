import React from 'react';

interface FolderItem {
  name: string;
  path: string;
}

interface FolderListing {
  path: string;
  parent: string;
  entries: FolderItem[];
  crumbs: FolderItem[];
  places: FolderItem[];
}

interface Props {
  open: boolean;
  initialPath: string;
  fallbackPath?: string;
  onClose: () => void;
  onSelect: (path: string) => void;
}

const FOLDER_ICON = 'M3 7.5A1.5 1.5 0 0 1 4.5 6H9l2 2.2h8.5A1.5 1.5 0 0 1 21 9.7v8.8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5v-11Z';
const DRIVE_ICON = 'M4 5h16v11H4zM8 20h8M12 16v4';

/** The in-page directory chooser, matching Bookget GO+'s "选择下载目录" dialog. */
export const DirectoryPicker: React.FC<Props> = ({ open, initialPath, fallbackPath, onClose, onSelect }) => {
  const [listing, setListing] = React.useState<FolderListing | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState('');
  const [newOpen, setNewOpen] = React.useState(false);
  const [newName, setNewName] = React.useState('');
  const [creating, setCreating] = React.useState(false);
  const ticket = React.useRef(0);

  const loadFolder = React.useCallback(async (path: string, fallback = '') => {
    const mine = ++ticket.current;
    setLoading(true);
    setError('');
    try {
      const res = await fetch(`/api/folders?path=${encodeURIComponent(path || '')}`);
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `无法读取文件夹（${res.status}）`);
      if (mine !== ticket.current) return;
      setListing(data as FolderListing);
      setLoading(false);
      setNewOpen(false);
      setNewName('');
    } catch (e) {
      if (mine !== ticket.current) return;
      setLoading(false);
      const message = e instanceof Error ? e.message : String(e);
      if (path && (!fallback || path.toLowerCase() !== fallback.toLowerCase())) {
        await loadFolder(fallback);
        return;
      }
      setError(message);
    }
  }, []);

  React.useEffect(() => {
    if (!open) return undefined;
    setListing(null);
    setError('');
    setNewOpen(false);
    setNewName('');
    setCreating(false);
    void loadFolder(initialPath || '', fallbackPath || '');
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, initialPath, fallbackPath, loadFolder, onClose]);

  if (!open) return null;

  const choose = () => {
    if (listing?.path && !loading) onSelect(listing.path);
  };

  const create = async (event?: React.FormEvent) => {
    event?.preventDefault();
    const name = newName.trim();
    if (!listing?.path || creating) return;
    if (!name) {
      setError('请输入新文件夹名称');
      return;
    }
    setCreating(true);
    try {
      const res = await fetch('/api/folders/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ parent: listing.path, name }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `新建文件夹失败（${res.status}）`);
      setNewOpen(false);
      setNewName('');
      await loadFolder(data.path);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCreating(false);
    }
  };

  const atRoot = !listing?.path;

  return (
    <div className="folder-modal" role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
      <section className="folder-dialog" role="dialog" aria-modal="true" aria-labelledby="folderDialogTitle">
        <header className="folder-dialog-head">
          <div>
            <div className="eyebrow"><span />保存位置</div>
            <h2 id="folderDialogTitle">选择下载目录</h2>
          </div>
          <button className="folder-close" type="button" aria-label="关闭目录选择" onClick={onClose}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18" /></svg>
          </button>
        </header>
        <div className="folder-dialog-body">
          <aside className="folder-places" aria-label="快速位置">
            <div className="folder-side-title">快速位置</div>
            <div className="folder-places-list">
              {(listing?.places || []).map(place => (
                <button key={place.path || 'computer'} type="button"
                        className={`folder-place${(place.path || '') === (listing?.path || '') ? ' is-active' : ''}`}
                        onClick={() => void loadFolder(place.path)}>
                  <span className="folder-place-icon">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d={place.path ? FOLDER_ICON : DRIVE_ICON} /></svg>
                  </span>
                  <span>{place.name}</span>
                </button>
              ))}
            </div>
          </aside>
          <div className="folder-browser">
            <div className="folder-toolbar">
              <button className="folder-up" type="button" disabled={loading || !listing || atRoot}
                      onClick={() => void loadFolder(listing?.parent || '')}>
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m14 6-6 6 6 6" /></svg>
                上一级
              </button>
              <nav className="folder-crumbs" aria-label="当前位置">
                {(listing?.crumbs || []).map((crumb, index, all) => (
                  <React.Fragment key={`${crumb.path || 'computer'}-${index}`}>
                    {index > 0 && <span className="folder-crumb-sep">›</span>}
                    <button type="button"
                            className={`folder-crumb${index === all.length - 1 ? ' is-current' : ''}`}
                            aria-current={index === all.length - 1 ? 'page' : undefined}
                            onClick={() => void loadFolder(crumb.path)}>
                      {crumb.name}
                    </button>
                  </React.Fragment>
                ))}
              </nav>
            </div>
            <div className="folder-actions">
              {!newOpen ? (
                <button className="folder-new-button" type="button" disabled={loading || !listing || atRoot}
                        onClick={() => { setNewOpen(true); setNewName(''); setError(''); }}>
                  ＋ 新建文件夹
                </button>
              ) : (
                <form className="folder-new-row" onSubmit={create}>
                  <input id="folderNewName" type="text" maxLength={120} value={newName}
                         placeholder="新文件夹名称" spellCheck={false} autoComplete="off"
                         autoFocus onChange={e => setNewName(e.target.value)} disabled={creating} />
                  <button className="primary-button compact" type="submit" disabled={creating}>
                    {creating ? '创建中…' : '创建'}
                  </button>
                  <button className="outline-button compact" type="button" disabled={creating}
                          onClick={() => { setNewOpen(false); setNewName(''); setError(''); }}>
                    取消
                  </button>
                </form>
              )}
            </div>
            {error && <div className="folder-error" role="alert">{error}</div>}
            <div className="folder-list">
              {loading ? (
                <div className="folder-loading">正在读取文件夹…</div>
              ) : listing && listing.entries.length === 0 ? (
                <div className="folder-empty">
                  <strong>{listing.path ? '这里没有子文件夹' : '没有可访问的磁盘'}</strong>
                  <span>{listing.path ? '可以直接选择当前文件夹' : '请确认磁盘已经连接'}</span>
                </div>
              ) : (
                (listing?.entries || []).map(entry => (
                  <button className="folder-entry" type="button" key={entry.path}
                          onClick={() => void loadFolder(entry.path)}>
                    <span className="folder-entry-icon">
                      <svg viewBox="0 0 24 24" aria-hidden="true"><path d={listing?.path ? FOLDER_ICON : DRIVE_ICON} /></svg>
                    </span>
                    <span className="folder-entry-name">{entry.name}</span>
                    <span className="folder-entry-arrow">›</span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
        <footer className="folder-dialog-foot">
          <div className="folder-chosen">
            <span>当前目录</span>
            <strong title={listing?.path || ''}>{listing?.path || '此电脑'}</strong>
          </div>
          <div className="folder-dialog-buttons">
            <button className="outline-button" type="button" onClick={onClose}>取消</button>
            <button className="primary-button compact" type="button" disabled={loading || !listing?.path} onClick={choose}>
              选择此文件夹
            </button>
          </div>
        </footer>
      </section>
    </div>
  );
};
