import React from 'react';
import { DownloadDashboard } from '../src/components/DownloadDashboard';
import { SearchPanel } from '../src/components/SearchPanel';
import { HttpTransport } from '../src/transport/http-transport';
import { MockTransport } from './mock-transport';
import '../src/styles/components.css';
import './app.css';

// Use ?mock=1 in URL to use MockTransport (local dev without server).
const useMock = new URLSearchParams(location.search).has('mock');
const transport = useMock ? new MockTransport() : new HttpTransport('');

type View = 'download' | 'search';

const NAV: Array<{ id: View; label: string; icon: string[] }> = [
  { id: 'download', label: '新下载', icon: ['M12 5v14', 'M5 12h14'] },
  { id: 'search', label: '搜索书目', icon: ['M21 21l-4.35-4.35', 'M10.8 18a7.2 7.2 0 1 1 0-14.4 7.2 7.2 0 0 1 0 14.4Z'] },
];

const Icon: React.FC<{ paths: string[] }> = ({ paths }) => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    {paths.map(d => <path key={d} d={d} />)}
  </svg>
);

export const App: React.FC = () => {
  // Ask the server where it will actually write files. A relative default
  // would resolve against the bookget-ui process directory.
  const [outputDir, setOutputDir] = React.useState<string | null>(null);
  const [view, setView] = React.useState<View>('download');
  const [siteCount, setSiteCount] = React.useState<number | null>(null);
  const [presetUrl, setPresetUrl] = React.useState<{ url: string; key: number } | undefined>();
  const [stopped, setStopped] = React.useState(false);

  const pickFromSearch = React.useCallback((url: string) => {
    setPresetUrl({ url, key: Date.now() });
    setView('download');
  }, []);

  React.useEffect(() => {
    if (useMock) {
      setOutputDir('./downloads');
      return undefined;
    }
    let cancelled = false;
    fetch('/api/config')
      .then((r) => (r.ok ? r.json() : null))
      .then((cfg) => {
        if (!cancelled && cfg?.defaultOutputDir) setOutputDir(cfg.defaultOutputDir);
      })
      .catch(() => { /* the dashboard shows its loading state */ });
    fetch('/api/sites')
      .then((r) => (r.ok ? r.json() : []))
      .then((rows) => {
        if (!cancelled && Array.isArray(rows)) setSiteCount(rows.length);
      })
      .catch(() => { /* status line falls back to local only */ });
    return () => { cancelled = true; };
  }, []);

  const title = view === 'download' ? '新下载' : '搜索书目';

  const shutdownService = async () => {
    if (!window.confirm('只停止本机界面服务，不会删除已下载文件。要退出吗？')) return;
    try {
      await fetch('/api/shutdown', { method: 'POST' });
      setStopped(true);
    } catch {
      window.alert('界面服务暂时没有响应，请再试一次。');
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-row">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32"><path d="M7 8.2c3.4-.7 6.4.1 9 2.4 2.6-2.3 5.6-3.1 9-2.4v15.2c-3.4-.7-6.4.1-9 2.4-2.6-2.3-5.6-3.1-9-2.4V8.2Z" /><path d="M16 10.6v15.2" /></svg>
          </span>
          <span className="brand-name">bookget</span>
          <span className="brand-badge">PY+</span>
        </div>
        <div className="brand-caption">古籍数字资源下载</div>

        <nav className="nav-list" aria-label="主导航">
          {NAV.map(item => (
            <button key={item.id} type="button"
              className={`nav-item${view === item.id ? ' is-active' : ''}`}
              onClick={() => setView(item.id)}>
              <Icon paths={item.icon} />
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <strong>IIIF 原图</strong>
          <span>按清单下载原尺寸图片，不重编码。</span>
        </div>
        <div className="sidebar-spacer" />
        <div className="service-state">
          <span className="service-dot" />
          <span>{useMock ? 'Mock 演示模式' : '本地服务已连接'}</span>
        </div>
        <div className="service-meta">
          {siteCount === null ? '只在本机运行' : `${siteCount} 个站点适配器 · 只在本机运行`}
        </div>
        {!useMock && !stopped && (
          <button type="button" className="shutdown-link" onClick={shutdownService}>退出界面服务</button>
        )}
      </aside>

      <main className="main">
        <header className="topbar">
          <h1>{title}</h1>
          <span className="topbar-chip"><span className="topbar-chip-dot" />仅本机</span>
        </header>
        <div className="content">
          {stopped ? (
            <div className="loading-card">
              界面服务已退出，可以关闭这个页面。已下载的文件保持不变；再次点击桌面快捷方式即可重新打开。
            </div>
          ) : view === 'download' ? (
            outputDir === null ? (
              <div className="loading-card">正在连接本地下载服务…</div>
            ) : (
              <DownloadDashboard
                transport={transport}
                showUrlInput={true}
                defaultOutputDir={outputDir}
                presetUrl={presetUrl}
              />
            )
          ) : (
            <section className="panel search-panel">
              <div className="panel-intro">
                <h2>搜索书目</h2>
                <p>在接入搜索的馆藏目录里查找书名，找到后点“下载这本”。</p>
              </div>
              {!useMock && <SearchPanel onPick={pickFromSearch} />}
            </section>
          )}
        </div>
      </main>
    </div>
  );
};
