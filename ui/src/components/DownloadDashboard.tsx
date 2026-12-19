import React, { useState, useCallback, useEffect } from 'react';
import type { ManifestData, SiteInfo } from '../types';
import type { TransportAdapter } from '../transport/types';
import { useDownloadManager } from '../hooks/useDownloadManager';
import { ManifestTree } from './ManifestTree';
import { TaskList } from './TaskList';
import type { TaskCardProps } from './TaskCard';

export interface DownloadDashboardProps {
  /** The transport adapter for backend communication */
  transport: TransportAdapter;
  /** Default output directory (optional) */
  defaultOutputDir?: string;
  /** External task items for the TaskList (optional, e.g. from VS Code extension) */
  externalTasks?: TaskCardProps[];
  /** Whether to show the URL input form (default: true) */
  showUrlInput?: boolean;
  /** Callback when cancel is requested */
  onCancelTask?: (taskId: string) => void;
  /** Put a URL into the input from outside (e.g. a search result). Change key to set it again. */
  presetUrl?: { url: string; key: number };
  /** Number of tasks currently shown in the download-task list (for the sidebar badge). */
  onTaskCountChange?: (count: number) => void;
}

/**
 * Main download workflow: enter a catalogue URL, discover its manifest, then
 * choose whole-book or individual volumes to download. All network work stays
 * in the local Python backend; the browser only talks to 127.0.0.1.
 */
export const DownloadDashboard: React.FC<DownloadDashboardProps> = ({
  transport,
  defaultOutputDir = './downloads',
  externalTasks,
  showUrlInput = true,
  onCancelTask,
  presetUrl,
  onTaskCountChange,
}) => {
  const {
    manifests, activeDownloads, taskStates, loading,
    discover, startDownload, cancelDownload, expandNode, deleteNodes, setManifest,
  } = useDownloadManager(transport);

  const [url, setUrl] = useState('');
  const [outputDir, setOutputDir] = useState(defaultOutputDir);
  const [folderName, setFolderName] = useState('');
  const [currentBookDir, setCurrentBookDir] = useState<string | null>(null);
  const [currentTaskId, setCurrentTaskId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [siteInfo, setSiteInfo] = useState<SiteInfo | null>(null);
  const [outlineTsv, setOutlineTsv] = useState('');
  const [outlineName, setOutlineName] = useState('');
  const [outlineError, setOutlineError] = useState<string | null>(null);

  useEffect(() => {
    setOutputDir(defaultOutputDir);
    setCurrentBookDir(null);
    setCurrentTaskId(null);
  }, [defaultOutputDir]);

  useEffect(() => {
    if (presetUrl?.url) {
      setUrl(presetUrl.url);
      setError(null);
      setCurrentTaskId(null);
      setCurrentBookDir(null);
    }
  }, [presetUrl]);

  const handleDiscover = useCallback(async () => {
    const trimmed = url.trim();
    if (!trimmed) {
      setError('请先粘贴馆藏地址或 IIIF 清单地址。');
      return;
    }
    setError(null);
    setCurrentTaskId(null);
    setCurrentBookDir(null);
    try {
      const check = await transport.checkUrl(trimmed);
      if (!check.supported) {
        setSiteInfo(null);
        setError('暂时没有适配这个网址。可换成馆藏详情页或 IIIF manifest 地址再试。');
        return;
      }
      setSiteInfo(check.site ?? null);
      const manifest = await discover({ url: trimmed, outputDir, depth: 1, name: folderName.trim() });
      setManifest(manifest.book_id || trimmed, manifest);
      setCurrentTaskId(manifest.book_id || trimmed);
      setCurrentBookDir(manifest.output_dir || null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [url, outputDir, folderName, transport, discover, setManifest]);

  const currentManifest = currentTaskId ? manifests[currentTaskId] : null;
  const isCurrentDownloading = currentTaskId ? activeDownloads.has(currentTaskId) : false;
  const bookDir = currentBookDir || outputDir;

  const handleDownloadSelected = useCallback((nodeIds: string[], concurrency: number) => {
    if (!currentTaskId) return;
    startDownload({ taskId: currentTaskId, url, outputDir: bookDir, nodeIds, concurrency });
  }, [currentTaskId, url, bookDir, startDownload]);

  const handleDownloadAll = useCallback((concurrency: number) => {
    if (!currentTaskId) return;
    startDownload({ taskId: currentTaskId, url, outputDir: bookDir, concurrency });
  }, [currentTaskId, url, bookDir, startDownload]);

  const handleDownloadWithPdf = useCallback(() => {
    if (!currentTaskId) return;
    startDownload({
      taskId: currentTaskId,
      url,
      outputDir: bookDir,
      concurrency: 1,
      buildPdf: true,
      outlineTsv: outlineTsv.trim() ? outlineTsv : undefined,
    });
  }, [currentTaskId, url, bookDir, outlineTsv, startDownload]);

  const handleOutlineFile = useCallback(async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    setOutlineError(null);
    if (!file) {
      setOutlineTsv('');
      setOutlineName('');
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setOutlineError('章级 TSV 不能超过 2 MB。');
      return;
    }
    try {
      setOutlineTsv(await file.text());
      setOutlineName(file.name);
    } catch (e) {
      setOutlineError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  const clearOutlineFile = useCallback(() => {
    setOutlineTsv('');
    setOutlineName('');
    setOutlineError(null);
  }, []);

  const handleExpandNode = useCallback((nodeId: string) => {
    if (!currentTaskId) return;
    expandNode({ taskId: currentTaskId, url, outputDir: bookDir, nodeId });
  }, [currentTaskId, url, bookDir, expandNode]);

  const handleCancelDownload = useCallback(() => {
    if (!currentTaskId) return;
    cancelDownload(currentTaskId);
    onCancelTask?.(currentTaskId);
  }, [currentTaskId, cancelDownload, onCancelTask]);

  const handleDeleteNodes = useCallback((nodeIds: string[]) => {
    if (!currentTaskId) return;
    deleteNodes({ taskId: currentTaskId, nodeIds, outputDir: bookDir });
  }, [currentTaskId, bookDir, deleteNodes]);

  const tasks: TaskCardProps[] = externalTasks ?? Object.entries(manifests)
    .filter(([id]) => taskStates[id] || activeDownloads.has(id))
    .map(([id, m]) => {
      const state = taskStates[id];
      const completed = state?.completed ?? m.progress?.completed ?? 0;
      const total = state?.total ?? m.progress?.total ?? 0;
      return {
        id,
        name: m.title || id,
        progress: state?.status === 'completed' ? 100 : (state?.percent ?? m.progress?.percent ?? 0),
        status: state?.status ?? 'downloading',
        message: state?.message ?? `${completed}/${total}`,
      };
    });

  useEffect(() => {
    onTaskCountChange?.(tasks.length);
  }, [tasks.length, onTaskCountChange]);

  return (
    <div className="download-view">
      <div className="hero">
        <div className="eyebrow"><span />本地古籍下载</div>
        <h1>把馆藏页面，<span>收进书库。</span></h1>
      </div>

      {showUrlInput && (
        <>
          <form className={`composer${error ? ' has-error' : ''}`}
                onSubmit={(event) => { event.preventDefault(); void handleDiscover(); }}>
            <label className="sr-only" htmlFor="urlInput">馆藏页面或 IIIF 清单地址</label>
            <textarea
              id="urlInput"
              name="url"
              rows={2}
              spellCheck={false}
              value={url}
              placeholder="粘贴馆藏页面或 IIIF 清单地址…"
              aria-describedby="formError"
              onChange={e => {
                setUrl(e.target.value);
                setCurrentTaskId(null);
                setCurrentBookDir(null);
                setSiteInfo(null);
                if (error) setError(null);
              }}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void handleDiscover();
                }
              }}
            />
            <div className="composer-bottom">
              <div className="composer-options">
                <label className="name-field">
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 4h11A2.5 2.5 0 0 1 20 6.5v13l-5-2.6-5 2.6-3.5-1.8V6.5A2.5 2.5 0 0 1 6.5 4Z" /></svg>
                  <span className="sr-only">书名</span>
                  <input
                    id="bookget-folder-name"
                    name="name"
                    type="text"
                    maxLength={120}
                    value={folderName}
                    onChange={e => {
                      setFolderName(e.target.value);
                      setCurrentTaskId(null);
                      setCurrentBookDir(null);
                    }}
                    placeholder="书名（可选）"
                    spellCheck={false}
                    autoComplete="off"
                  />
                </label>
              </div>
              <button className="primary-button" type="submit" disabled={loading || !url.trim()}>
                <span>{loading ? '正在识别…' : '识别这本书'}</span>
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m0 0-5.5-5.5M19 12l-5.5 5.5" /></svg>
              </button>
            </div>
            {error && <div className="composer-error" id="formError" role="alert">{error}</div>}
          </form>
          {siteInfo && (
            <div className="source-site-row">
              <span className="source-site">已识别来源：<strong>{siteInfo.site_name}</strong></span>
              <span className="feature-chip">图片</span>
              {siteInfo.supports_text && <span className="feature-chip">文字</span>}
            </div>
          )}
        </>
      )}

      <TaskList tasks={tasks} onCancel={onCancelTask ?? cancelDownload} />

      {currentManifest && (
        <section className="panel manifest-card">
          <div className="manifest-heading">
            <div className="manifest-heading-copy">
              <span className="eyebrow">{siteInfo?.site_name || currentManifest.source_site || '已识别'}</span>
              <h2>{currentManifest.title || currentManifest.book_id}</h2>
              {currentBookDir && <div className="book-folder-path" title={currentBookDir}>保存到：{currentBookDir}</div>}
            </div>
            <span className="status-pill status-completed">已识别</span>
          </div>
          <div className="oneclick-bar">
            <div className="oneclick-copy">
              <strong>一步生成归档 PDF</strong>
              <span>下载全书原图，自动取 IIIF 卷级目录并无损合成 PDF。PDF 存为 年份.文件夹名.主标题；可附加章级 TSV，用完后自动校验。</span>
            </div>
            <div className="oneclick-actions">
              <label className="tsv-pick" title={outlineName || '选择 id / parent / title / start_canvas 四列 TSV'}>
                <input type="file" accept=".tsv,.txt,text/tab-separated-values,text/plain"
                       onChange={handleOutlineFile} />
                <span>{outlineName || '选择章级 TSV（可选）'}</span>
              </label>
              {outlineName && (
                <button type="button" className="tsv-clear" onClick={clearOutlineFile}>清除</button>
              )}
              <button type="button" className="btn btn-primary oneclick-button"
                      disabled={isCurrentDownloading}
                      onClick={handleDownloadWithPdf}>
                {isCurrentDownloading ? '下载中…' : '一键下载并合成 PDF'}
              </button>
            </div>
          </div>
          {outlineError && <div className="oneclick-error">{outlineError}</div>}
          <ManifestTree
            manifest={currentManifest}
            isDownloading={isCurrentDownloading}
            onDownloadSelected={handleDownloadSelected}
            onDownloadAll={handleDownloadAll}
            onExpandNode={handleExpandNode}
            onCancelDownload={handleCancelDownload}
            onDeleteNodes={handleDeleteNodes}
          />
        </section>
      )}
    </div>
  );
};
