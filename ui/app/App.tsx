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

type View = 'download' | 'search' | 'settings';

const NAV: Array<{ id: View; label: string; icon: string[] }> = [
  { id: 'download', label: '新下载', icon: ['M12 5v14', 'M5 12h14'] },
  { id: 'search', label: '搜索书目', icon: ['M21 21l-4.35-4.35', 'M10.8 18a7.2 7.2 0 1 1 0-14.4 7.2 7.2 0 0 1 0 14.4Z'] },
  { id: 'settings', label: '设置', icon: ['M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z', 'M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.86 2.86-.06-.06a1.7 1.7 0 0 0-1.88-.34 1.7 1.7 0 0 0-1 1.55V21h-4v-.09a1.7 1.7 0 0 0-1-1.55 1.7 1.7 0 0 0-1.88.34l-.06.06-2.86-2.86.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.55-1H3v-4h.09a1.7 1.7 0 0 0 1.55-1 1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.86-2.86.06.06a1.7 1.7 0 0 0 1.88.34 1.7 1.7 0 0 0 1-1.55V3h4v.09a1.7 1.7 0 0 0 1 1.55 1.7 1.7 0 0 0 1.88-.34l.06-.06 2.86 2.86-.06.06A1.7 1.7 0 0 0 19.4 9a1.7 1.7 0 0 0 1.55 1H21v4h-.09a1.7 1.7 0 0 0-1.51 1Z'] },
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
  const [draftDir, setDraftDir] = React.useState('');
  const [envOverride, setEnvOverride] = React.useState(false);
  const [configPath, setConfigPath] = React.useState('');
  const [savingSettings, setSavingSettings] = React.useState(false);
  const [settingsMessage, setSettingsMessage] = React.useState<{ ok: boolean; text: string } | null>(null);

  const pickFromSearch = React.useCallback((url: string) => {
    setPresetUrl({ url, key: Date.now() });
    setView('download');
  }, []);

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
        if (cfg?.defaultOutputDir) {
          setOutputDir(cfg.defaultOutputDir);
          setDraftDir(cfg.defaultOutputDir);
        }
        setEnvOverride(Boolean(cfg?.envOverride));
        setConfigPath(String(cfg?.configPath || ''));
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

  const title = view === 'download' ? '新下载' : view === 'search' ? '搜索书目' : '设置';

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
      setSettingsMessage({ ok: true, text: '已保存。下次打开图形版仍使用这个默认位置。' });
    } catch (e) {
      setSettingsMessage({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setSavingSettings(false);
    }
  };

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
          ) : view === 'search' ? (
            <section className="panel search-panel">
              <div className="panel-intro">
                <h2>搜索书目</h2>
                <p>在接入搜索的馆藏目录里查找书名，找到后点“下载这本”。</p>
              </div>
              {!useMock && <SearchPanel onPick={pickFromSearch} />}
            </section>
          ) : (
            <section className="panel settings-panel">
              <div className="panel-intro">
                <h2>默认保存位置</h2>
                <p>新下载默认保存到这里。单个任务仍可在“保存到”里临时修改，不会改默认值。</p>
              </div>
              <div className="default-dir-row">
                <input
                  id="default-output-dir"
                  className="text-input path-input"
                  type="text"
                  value={draftDir}
                  disabled={envOverride || savingSettings}
                  onChange={e => setDraftDir(e.target.value)}
                  spellCheck={false}
                  placeholder="D:\中华古籍"
                />
                <button type="button" className="btn btn-primary"
                        disabled={envOverride || savingSettings || !draftDir.trim()}
                        onClick={saveDefaultDir}>
                  {savingSettings ? '正在保存…' : '保存默认位置'}
                </button>
              </div>
              {envOverride && (
                <div className="settings-note">
                  环境变量 <code>GUJI_OUTPUT_DIR</code> 正在覆盖界面设置。取消这个环境变量后，界面才能保存默认位置。
                </div>
              )}
              {configPath && (
                <p className="field-hint">设置保存在：<code>{configPath}</code>。也可以设置环境变量 <code>GUJI_OUTPUT_DIR</code>，它优先于这里的默认值。</p>
              )}
              {settingsMessage && (
                <div className={`settings-result ${settingsMessage.ok ? 'is-ok' : 'is-error'}`}>{settingsMessage.text}</div>
              )}
            </section>
          )}
        </div>
      </main>
    </div>
  );
};
