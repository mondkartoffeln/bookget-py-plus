import React from 'react';
import { DownloadDashboard } from '../src/components/DownloadDashboard';
import { SearchPanel } from '../src/components/SearchPanel';
import { HttpTransport } from '../src/transport/http-transport';
import { MockTransport } from './mock-transport';
import { DirectoryPicker } from './DirectoryPicker';
import '../src/styles/components.css';
import './app.css';
import './go-theme.css';

// Use ?mock=1 in URL to use MockTransport (local dev without server).
const useMock = new URLSearchParams(location.search).has('mock');
const transport = useMock ? new MockTransport() : new HttpTransport('');

type View = 'download' | 'library' | 'settings' | 'search';

interface LibraryBook {
  name: string;
  kind: 'folder' | 'file';
  size: number;
  files: number;
  modTime: string;
}

interface LibraryData {
  root: string;
  books: LibraryBook[];
  total: number;
  shown: number;
  totalSize: number;
  scanMillis: number;
}

const ICONS: Record<string, string[]> = {
  plus: ['M12 5v14', 'M5 12h14'],
  download: ['M12 3v12m0 0 4.5-4.5M12 15l-4.5-4.5M4 17v2.5A1.5 1.5 0 0 0 5.5 21h13a1.5 1.5 0 0 0 1.5-1.5V17'],
  library: ['M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16.5H6.5A2.5 2.5 0 0 0 4 22V5.5Z', 'M4 19.5A2.5 2.5 0 0 1 6.5 17H20M8 7h7'],
  settings: ['M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z', 'M19 12a7 7 0 0 0-.1-1.2l1.7-1.3-1.8-3.1-2 .8a7 7 0 0 0-2.1-1.2L14.5 4h-3.6l-.2 2a7 7 0 0 0-2.1 1.2l-2-.8-1.8 3.1L6.5 10.8A7 7 0 0 0 6.4 12c0 .4 0 .8.1 1.2l-1.7 1.3 1.8 3.1 2-.8a7 7 0 0 0 2.1 1.2l.2 2h3.6l.2-2a7 7 0 0 0 2.1-1.2l2 .8 1.8-3.1-1.7-1.3c.1-.4.1-.8.1-1.2Z'],
  folder: ['M3 7.5A1.5 1.5 0 0 1 4.5 6H9l2 2.2h8.5A1.5 1.5 0 0 1 21 9.7v8.8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5v-11Z'],
  pencil: ['M4 20h4l10.5-10.5a2.8 2.8 0 0 0-4-4L4 16v4ZM13 7l4 4'],
  chevron: ['m9 6 6 6-6 6'],
  menu: ['M4 7h16M4 12h16M4 17h16'],
  lock: ['M5 10h14v10H5zM8 10V7a4 4 0 0 1 8 0v3'],
  github: ['M9 19c-4.3 1.3-4.3-2.2-6-2.7m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.7-1.4 5.7-6.2a4.8 4.8 0 0 0-1.3-3.3 4.5 4.5 0 0 0-.1-3.3s-1-.3-3.5 1.3a12 12 0 0 0-6.3 0C6.5 2.7 5.4 3 5.4 3a4.5 4.5 0 0 0-.1 3.3 4.8 4.8 0 0 0-1.3 3.3c0 4.8 2.9 5.9 5.7 6.2-.6.6-.6 1.2-.5 2V22'],
  arrow: ['M5 12h14m0 0-5-5m5 5-5 5'],
  shield: ['M12 3 4 6v6c0 5 3.4 7.8 8 9 4.6-1.2 8-4 8-9V6l-8-3Z', 'm8.5 12 2.3 2.3 4.7-4.7'],
  search: ['M21 21l-4.35-4.35', 'M10.8 18a7.2 7.2 0 1 1 0-14.4 7.2 7.2 0 0 1 0 14.4Z'],
  image: ['M4 5h16v14H4z', 'm8 15 2.7-3 2.1 2.1 1.5-1.6L18 15', 'M8.5 9.5h.01'],
  file: ['M6 3h8l4 4v14H6z', 'M14 3v4h4'],
};

const Icon: React.FC<{ name: string; className?: string }> = ({ name, className }) => (
  <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
    {(ICONS[name] || []).map((d) => <path key={d} d={d} />)}
  </svg>
);

const NAV: Array<{ id: 'download' | 'library' | 'settings'; label: string; icon: string }> = [
  { id: 'download', label: '下载任务', icon: 'download' },
  { id: 'library', label: '我的书库', icon: 'library' },
  { id: 'settings', label: '设置', icon: 'settings' },
];

const TITLES: Record<View, string> = {
  download: '新下载',
  library: '书库',
  settings: '设置',
  search: '搜索书目',
};

function formatBytes(bytes: number): string {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = n;
  let index = -1;
  do { value /= 1024; index += 1; } while (value >= 1024 && index < units.length - 1);
  return `${value >= 100 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
}

function relativeTime(value: string): string {
  if (!value) return '';
  const then = new Date(value).getTime();
  if (!Number.isFinite(then)) return '';
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 45) return '刚刚';
  if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))} 分钟前`;
  if (seconds < 86400) return `${Math.max(1, Math.round(seconds / 3600))} 小时前`;
  return new Date(value).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' });
}

function toneFor(text: string): string {
  let hash = 0;
  for (const char of String(text || '')) hash = (hash * 31 + char.charCodeAt(0)) % 9973;
  return `tone-${Math.abs(hash) % 6}`;
}

function basename(path: string): string {
  if (!path) return '我的书库';
  const parts = String(path).split(/[\\/]+/).filter(Boolean);
  return parts.length ? parts[parts.length - 1] : path;
}

type LibraryGlyphKind = 'folder' | 'pdf' | 'image' | 'file';

function libraryGlyphKind(book: LibraryBook): LibraryGlyphKind {
  if (book.kind === 'folder') return 'folder';
  const ext = book.name.toLowerCase().split('.').pop() || '';
  if (ext === 'pdf') return 'pdf';
  if (['jpg', 'jpeg', 'png', 'gif', 'tif', 'tiff', 'webp'].includes(ext)) return 'image';
  return 'file';
}

const LibraryGlyph: React.FC<{ kind: LibraryGlyphKind }> = ({ kind }) => {
  if (kind === 'folder') return <Icon name="folder" className="library-glyph" />;
  if (kind === 'image') return <Icon name="image" className="library-glyph" />;
  if (kind === 'file') return <Icon name="file" className="library-glyph" />;
  return (
    <svg className="library-glyph" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M6 2.7h7.4L18.5 8v13.3H6z" />
      <path d="M13 2.7V8h5.5" />
      <text x="12.2" y="17" textAnchor="middle">PDF</text>
    </svg>
  );
};

export const App: React.FC = () => {
  const [view, setView] = React.useState<View>('download');
  const [outputDir, setOutputDir] = React.useState<string | null>(null);
  const [appVersion, setAppVersion] = React.useState('');
  const [presetUrl, setPresetUrl] = React.useState<{ url: string; key: number } | undefined>();
  const [stopped, setStopped] = React.useState(false);
  const [draftDir, setDraftDir] = React.useState('');
  const [envOverride, setEnvOverride] = React.useState(false);
  const [configPath, setConfigPath] = React.useState('');
  const [savingSettings, setSavingSettings] = React.useState(false);
  const [settingsMessage, setSettingsMessage] = React.useState<{ ok: boolean; text: string } | null>(null);
  const [folderPickerOpen, setFolderPickerOpen] = React.useState(false);
  const [taskCount, setTaskCount] = React.useState(0);
  const [library, setLibrary] = React.useState<LibraryData | null>(null);
  const [libraryError, setLibraryError] = React.useState('');
  const [openingBook, setOpeningBook] = React.useState<string | null>(null);
  const [menuOpen, setMenuOpen] = React.useState(false);
  const [toast, setToast] = React.useState<{ text: string; error?: boolean; id: number } | null>(null);
  const toastTimer = React.useRef<number | undefined>(undefined);

  const notify = React.useCallback((text: string, error = false) => {
    const id = Date.now();
    setToast({ text, error, id });
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast((old) => old && old.id === id ? null : old), 3800);
  }, []);

  const pickFromSearch = React.useCallback((url: string) => {
    setPresetUrl({ url, key: Date.now() });
    setView('download');
  }, []);

  const loadLibrary = React.useCallback(async () => {
    if (useMock) return;
    try {
      const res = await fetch('/api/library');
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `读取书库失败（${res.status}）`);
      setLibrary(data);
      setLibraryError('');
    } catch (e) {
      setLibraryError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  const reconnect = React.useCallback(async (): Promise<boolean> => {
    try {
      const res = await fetch('/api/config');
      if (!res.ok) return false;
      const cfg = await res.json().catch(() => ({}));
      if (cfg?.defaultOutputDir) {
        setOutputDir(cfg.defaultOutputDir);
        setDraftDir(cfg.defaultOutputDir);
      }
      setEnvOverride(Boolean(cfg?.envOverride));
      setConfigPath(String(cfg?.configPath || ''));
      setAppVersion(String(cfg?.version || ''));
      setStopped(false);
      setSettingsMessage(null);
      void loadLibrary();
      return true;
    } catch {
      return false;
    }
  }, [loadLibrary]);

  React.useEffect(() => {
    if (useMock) {
      setOutputDir('./downloads');
      setDraftDir('./downloads');
      return undefined;
    }
    let cancelled = false;
    fetch('/api/config')
      .then((r) => (r.ok ? r.json() : null))
      .then((cfg) => {
        if (cancelled) return;
        if (!cfg) {
          setStopped(true);
          return;
        }
        if (cfg?.defaultOutputDir) {
          setOutputDir(cfg.defaultOutputDir);
          setDraftDir(cfg.defaultOutputDir);
        }
        setEnvOverride(Boolean(cfg?.envOverride));
        setConfigPath(String(cfg?.configPath || ''));
        setAppVersion(String(cfg?.version || ''));
      })
      .catch(() => { if (!cancelled) setStopped(true); });
    return () => { cancelled = true; };
  }, []);

  React.useEffect(() => { void loadLibrary(); }, [outputDir, loadLibrary]);

  React.useEffect(() => {
    if (!stopped) return undefined;
    // Do not retry immediately: the shutdown request has just been accepted,
    // and the local server may still be finishing its cleanup. Otherwise the
    // first retry can succeed against the dying server and stop the loop.
    const timer = window.setInterval(() => { void reconnect(); }, 2000);
    return () => window.clearInterval(timer);
  }, [stopped, reconnect]);

  React.useEffect(() => {
    document.body.classList.toggle('menu-open', menuOpen);
    return () => document.body.classList.remove('menu-open');
  }, [menuOpen]);

  const switchView = React.useCallback((next: View) => {
    setView(next);
    setMenuOpen(false);
    if (next === 'settings') {
      setDraftDir(outputDir || '');
      setSettingsMessage(null);
    }
    if (next === 'library') void loadLibrary();
  }, [outputDir, loadLibrary]);

  const saveDefaultDir = async () => {
    setSavingSettings(true);
    setSettingsMessage(null);
    try {
      const res = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ defaultOutputDir: draftDir }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `保存失败（${res.status}）`);
      setOutputDir(data.defaultOutputDir);
      setDraftDir(data.defaultOutputDir);
      setSettingsMessage({ ok: true, text: '设置已保存' });
    } catch (e) {
      setSettingsMessage({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setSavingSettings(false);
    }
  };

  const openLibraryItem = async (name?: string) => {
    setOpeningBook(name || '__root__');
    try {
      const res = await fetch('/api/library/open', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(name ? { name } : {}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `无法打开目录（${res.status}）`);
      if (!name) notify('已在文件管理器中打开下载目录');
    } catch (e) {
      notify(e instanceof Error ? e.message : String(e), true);
    } finally {
      setOpeningBook(null);
    }
  };

  const shutdownService = async () => {
    if (!window.confirm('退出界面服务？正在运行的下载任务会停止，已下载的文件会保留。')) return;
    try {
      await fetch('/api/shutdown', { method: 'POST' });
      setStopped(true);
    } catch {
      notify('界面服务暂时没有响应，请再试一次。', true);
    }
  };

  const rootName = basename(outputDir || '');
  const localState = stopped ? '界面服务暂时离线' : outputDir ? '本地服务已就绪' : '正在连接本地服务';
  const librarySubtitle = !library
    ? (libraryError || '正在读取书库…')
    : library.total
      ? `${library.total} 项内容，最近更新的排在前面${library.total > library.shown ? `，这里显示前 ${library.shown} 项` : ''}。`
      : '已经下载的书籍和文件会出现在这里。';

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="主导航">
        <div className="brand">
          <span
            className="brand-mark"
            aria-hidden="true"
            style={{
              background: 'linear-gradient(145deg, #fca326 0%, #fc6d26 52%, #e24329 100%)',
              color: '#fff7ed',
              boxShadow: '0 4px 10px rgba(226, 67, 41, .22)',
            }}
          >
            <svg viewBox="0 0 32 32"><path d="M7 8.2c3.4-.7 6.4.1 9 2.4 2.6-2.3 5.6-3.1 9-2.4v15.2c-3.4-.7-6.4.1-9 2.4-2.6-2.3-5.6-3.1-9-2.4V8.2Z" /><path d="M16 10.6v15.2" /></svg>
          </span>
          <span className="brand-name">bookget</span>
          <span className="brand-badge">PY+</span>
        </div>

        <button className="new-task-button" type="button" onClick={() => switchView('download')}>
          <span className="new-task-icon"><Icon name="plus" /></span>
          <span>新下载</span>
        </button>

        <nav className="primary-nav" aria-label="功能">
          {NAV.map((item) => {
            const count = item.id === 'download' ? taskCount : item.id === 'library' ? (library?.total || 0) : 0;
            return (
              <button key={item.id} type="button"
                      className={`nav-item${view === item.id ? ' is-active' : ''}`}
                      aria-current={view === item.id ? 'page' : undefined}
                      onClick={() => switchView(item.id)}>
                <Icon name={item.icon} />
                <span>{item.label}</span>
                {count > 0 && <span className="nav-count">{count}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-section">
          <div className="section-caption">
            <span>当前书库</span>
            <button className="icon-button subtle" type="button" aria-label="更改下载目录" title="更改下载目录"
                    onClick={(event) => { event.stopPropagation(); switchView('settings'); }}>
              <Icon name="pencil" />
            </button>
          </div>
          <button className="library-root-card" type="button" onClick={() => switchView('library')}>
            <span className="folder-orb"><Icon name="folder" /></span>
            <span className="root-card-copy">
              <strong>{rootName === '.' || rootName === '/' ? '我的书库' : rootName}</strong>
              <small title={outputDir || ''}>{outputDir || '正在读取目录…'}</small>
            </span>
            <Icon name="chevron" className="chevron" />
          </button>
        </div>

        <div className="sidebar-grow" />
        <div className="sidebar-foot">
          <div className="local-badge">
            <span className={`pulse-dot${stopped ? ' is-offline' : ''}`} />
            <span>{localState}</span>
          </div>
          <p>地址和文件只在本机流转。</p>
        </div>
      </aside>

      <div className="sidebar-scrim" onClick={() => setMenuOpen(false)} />
      <main className="main">
        <header className="topbar">
          <button className="mobile-menu" type="button" aria-label="打开导航" onClick={() => setMenuOpen(true)}>
            <Icon name="menu" />
          </button>
          <div className="topbar-title">{TITLES[view]}</div>
          <div className="topbar-right">
            <span className="top-chip">
              <span className="chip-lock"><Icon name="lock" /></span>
              仅本机
            </span>
            <a className="top-link" href="https://github.com/mondkartoffeln/bookget-py-plus"
               target="_blank" rel="noreferrer" aria-label="源码仓库">
              <Icon name="github" />
            </a>
          </div>
        </header>

        {stopped && (
          <div className="offline-banner" role="alert">
            <span className="offline-mark" aria-hidden="true">!</span>
            <span><strong>界面服务暂时停止了。</strong> 点击任务栏或桌面上的程序图标即可恢复；这个页面会自动重连。</span>
            <button type="button" onClick={() => void reconnect()}>立即重试</button>
          </div>
        )}

        <div className="content-scroll">
          <>
              <section className={`view${view === 'download' ? ' is-active' : ''}`} id="view-download">
                {outputDir === null ? (
                  <div className="empty-state"><strong>正在连接本地下载服务…</strong></div>
                ) : (
                  <DownloadDashboard
                    transport={transport}
                    showUrlInput={true}
                    defaultOutputDir={outputDir}
                    presetUrl={presetUrl}
                    onTaskCountChange={setTaskCount}
                  />
                )}
              </section>

              <section className={`view${view === 'library' ? ' is-active' : ''}`} id="view-library">
                <div className="page-heading">
                  <div>
                    <div className="eyebrow"><span />已下载的书</div>
                    <h1>我的书库</h1>
                    <p>{librarySubtitle}</p>
                  </div>
                  <div className="page-heading-actions">
                    <button className="outline-button" type="button" onClick={() => switchView('search')}>
                      <Icon name="search" />
                      搜索馆藏
                    </button>
                    <button className="outline-button" type="button" disabled={openingBook === '__root__'}
                            onClick={() => void openLibraryItem()}>
                      <Icon name="folder" />
                      打开下载目录
                    </button>
                  </div>
                </div>
                {library && (
                  <>
                    <div className="stats-row" aria-label="书库概览">
                      <div className="stat-card">
                        <span className="stat-label">已收纳</span>
                        <strong>{library.total}</strong>
                        <span className="stat-unit">本 / 项</span>
                      </div>
                      <div className="stat-card">
                        <span className="stat-label">占用空间</span>
                        <strong>{formatBytes(library.totalSize)}</strong>
                      </div>
                      <div className="stat-card stat-card-path">
                        <span className="stat-label">所在目录</span>
                        <span className="stat-path" title={library.root}>{library.root}</span>
                      </div>
                    </div>
                    <div className="book-grid">
                      {library.books.length === 0 ? (
                        <div className="empty-state library-empty">
                          <strong>书库还是空的</strong>
                          <p>完成一次下载后，原图和书籍会按文件夹出现在这里。也可以点击右上角打开下载目录。</p>
                        </div>
                      ) : library.books.map((book) => {
                        const isFolder = book.kind === 'folder';
                        const glyphKind = libraryGlyphKind(book);
                        const typeLabel = glyphKind === 'folder' ? '文件夹' : glyphKind === 'pdf' ? 'PDF' : glyphKind === 'image' ? '图片' : '文件';
                        const busy = openingBook === book.name;
                        const openItem = () => { if (!busy) void openLibraryItem(book.name); };
                        return (
                          <article key={book.name}
                                   className={`book-card is-openable${busy ? ' is-opening' : ''}`}
                                   role="button"
                                   tabIndex={0}
                                   aria-label={`${isFolder ? '打开文件夹' : '打开文件'} ${book.name}`}
                                   aria-busy={busy ? 'true' : undefined}
                                   onClick={openItem}
                                   onKeyDown={(event) => {
                                     if (event.target === event.currentTarget && (event.key === 'Enter' || event.key === ' ')) {
                                       event.preventDefault();
                                       openItem();
                                     }
                                   }}>
                            <div className={`book-cover ${toneFor(book.name)}`}>
                              <span className="book-type">{typeLabel}</span>
                              <span className="book-glyph"><LibraryGlyph kind={glyphKind} /></span>
                            </div>
                            <div className="book-body">
                              <h3 className="book-name" title={book.name}>{book.name}</h3>
                              <div className="book-meta">
                                <span>{isFolder ? `${book.files} 个文件` : '单独文件'}</span>
                                <span>·</span><span>{formatBytes(book.size)}</span>
                                <span>·</span><span>{relativeTime(book.modTime)}</span>
                              </div>
                              <span className="book-open">
                                {isFolder ? '单击打开文件夹' : '用默认应用打开'}<Icon name="arrow" />
                              </span>
                            </div>
                          </article>
                        );
                      })}
                    </div>
                  </>
                )}
              </section>

              <section className={`view${view === 'settings' ? ' is-active' : ''}`} id="view-settings">
                <div className="page-heading">
                  <div>
                    <div className="eyebrow"><span />下载习惯</div>
                    <h1>设置</h1>
                    <p>下载习惯都在本机保存，不需要账号，也不会上传。</p>
                  </div>
                </div>
                <div className="settings-stack">
                  <section className="settings-card">
                    <div className="settings-lead">
                      <span className="settings-icon"><Icon name="folder" /></span>
                      <div>
                        <h2>默认下载目录</h2>
                        <p>每本新书会在该目录下新建自己的文件夹。更改只影响之后的任务。</p>
                      </div>
                    </div>
                    <label className="field-label" htmlFor="settingsDir">保存位置</label>
                    <div className="path-row">
                      <input className="path-input" id="settingsDir" type="text"
                             value={draftDir} disabled={envOverride || savingSettings}
                             title={configPath} spellCheck={false} autoComplete="off"
                             aria-describedby="settingsHint"
                             onChange={(event) => { setDraftDir(event.target.value); setSettingsMessage(null); }} />
                      <button className="outline-button compact" type="button"
                              disabled={envOverride || savingSettings}
                              onClick={() => setFolderPickerOpen(true)}>
                        <Icon name="folder" />
                        浏览…
                      </button>
                      <button className="primary-button compact" type="button"
                              disabled={envOverride || savingSettings || !draftDir.trim()}
                              onClick={() => void saveDefaultDir()}>
                        保存设置
                      </button>
                    </div>
                    <div className="settings-hint" id="settingsHint">
                      {envOverride
                        ? '环境变量 GUJI_OUTPUT_DIR 正在覆盖界面设置。取消该变量后，才能在界面修改保存位置。'
                        : '支持中文、空格和较深的目录；绝对路径可以直接粘贴。'}
                    </div>
                    {settingsMessage && (
                      <div className={`settings-message${settingsMessage.ok ? '' : ' is-error'}`} role="status">
                        {settingsMessage.text}
                      </div>
                    )}
                  </section>

                  <section className="settings-card">
                    <div className="settings-lead">
                      <span className="settings-icon"><Icon name="download" /></span>
                      <div>
                        <h2>下载引擎</h2>
                        <p>下载、自动目录与无损 PDF 合成引擎都内置在图形版中，不需要单独启动命令行程序。</p>
                      </div>
                    </div>
                    <div className="engine-card">
                      <div className="engine-state"><span className="pulse-dot" /><span>引擎在线，可以开始下载</span></div>
                      <code>{configPath || 'bookget PY+'}</code>
                    </div>
                  </section>

                  <section className="settings-card quiet-card">
                    <div className="settings-lead">
                      <span className="settings-icon"><Icon name="shield" /></span>
                      <div>
                        <h2>只在本机运行</h2>
                        <p>界面只接受本机地址访问，不需要账号，不会把地址、书名或下载内容上传到别处。</p>
                      </div>
                    </div>
                    <div className="settings-actions">
                      <span className="version-label">bookget PY+ · 界面 {appVersion}</span>
                      <button className="danger-link" type="button" disabled={stopped} onClick={() => void shutdownService()}>
                        {stopped ? '界面服务已退出' : '退出界面服务'}
                      </button>
                    </div>
                  </section>
                </div>
              </section>

              <section className={`view${view === 'search' ? ' is-active' : ''}`} id="view-search">
                <div className="page-heading">
                  <div>
                    <div className="eyebrow"><span />馆藏搜索</div>
                    <h1>搜索书目</h1>
                    <p>在接入搜索的馆藏目录里查找书名，找到后点“下载这本”。</p>
                  </div>
                  <button className="outline-button" type="button" onClick={() => switchView('library')}>
                    <Icon name="library" />
                    返回我的书库
                  </button>
                </div>
                {!useMock && <SearchPanel onPick={pickFromSearch} />}
              </section>
          </>
        </div>
      </main>

      <DirectoryPicker
        open={folderPickerOpen && view === 'settings'}
        initialPath={draftDir}
        fallbackPath={outputDir || ''}
        onClose={() => setFolderPickerOpen(false)}
        onSelect={(path) => {
          setDraftDir(path);
          setFolderPickerOpen(false);
          setSettingsMessage({ ok: true, text: '已选择文件夹，点击“保存设置”后生效。' });
        }}
      />

      {toast && <div className="toast-region"><div className={`toast${toast.error ? ' is-error' : ''}`}>{toast.text}</div></div>}
    </div>
  );
};
