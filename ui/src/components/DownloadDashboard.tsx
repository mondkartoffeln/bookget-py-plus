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

  return (
    <div className="download-view">
      <section className="hero-block">
        <p className="hero-eyebrow">古籍数字资源 · 本机下载</p>
        <h2 className="hero-title">从馆藏地址开始。</h2>
        <p className="hero-copy">粘贴馆藏详情页、IIIF manifest 或 e-rara 的 zoom 页面，识别书目后选择下载内容。原图只保存在这台电脑上。</p>
      </section>

      {showUrlInput && (
        <section className="panel source-card">
          <div className="field-group">
            <label className="field-label" htmlFor="bookget-url">馆藏地址 / IIIF manifest</label>
            <div className="url-row">
              <input
                id="bookget-url"
                className="text-input url-input"
                type="text"
                value={url}
                onChange={e => {
                  setUrl(e.target.value);
                  setCurrentTaskId(null);
                  setCurrentBookDir(null);
                  if (error) setError(null);
                }}
                onKeyDown={e => { if (e.key === 'Enter') handleDiscover(); }}
                placeholder="例如 https://www.e-rara.ch/id/22444847"
                autoComplete="off"
                spellCheck={false}
              />
              <button className="btn btn-primary" onClick={handleDiscover} disabled={loading || !url.trim()}>
                {loading ? '正在识别…' : '识别这本书'}
              </button>
            </div>
            <p className="field-hint">支持 46 个站点，自动识别馆藏页、IIIF 清单和 e-rara zoom 单页。</p>
          </div>

          <div className="destination-grid">
            <div className="field-group">
              <label className="field-label" htmlFor="bookget-folder-name">文件夹名（可选）</label>
              <input
                id="bookget-folder-name"
                className="text-input"
                type="text"
                value={folderName}
                onChange={e => {
                  setFolderName(e.target.value);
                  setCurrentTaskId(null);
                  setCurrentBookDir(null);
                }}
                placeholder="留空使用书名"
                spellCheck={false}
              />
            </div>
            <div className="field-group">
              <label className="field-label" htmlFor="bookget-output">下载根目录</label>
              <input
                id="bookget-output"
                className="text-input path-input"
                type="text"
                value={outputDir}
                onChange={e => {
                  setOutputDir(e.target.value);
                  setCurrentTaskId(null);
                  setCurrentBookDir(null);
                }}
                spellCheck={false}
              />
            </div>
          </div>
          <p className="field-hint">识别后会按 Go版+ 的命名规则在根目录下为这套书建立独立文件夹；留空用书名，非法字符替换为 _，重名自动加 -02、-03。</p>

          {siteInfo && (
            <div className="source-site-row">
              <span className="source-site">已识别来源：<strong>{siteInfo.site_name}</strong></span>
              <span className="feature-chip">图片</span>
              {siteInfo.supports_text && <span className="feature-chip">文字</span>}
            </div>
          )}

          {error && (
            <div className="source-error" role="alert">
              <strong>没有识别成功</strong>
              <span>{error}</span>
            </div>
          )}
        </section>
      )}

      {tasks.length > 0 && (
        <section className="task-block">
          <TaskList tasks={tasks} onCancel={onCancelTask ?? cancelDownload} />
        </section>
      )}

      {currentManifest && (
        <section className="panel manifest-card">
          <div className="manifest-heading">
            <div className="manifest-heading-copy">
              <span className="eyebrow">{siteInfo?.site_name || currentManifest.source_site || '已识别'}</span>
              <h2>{currentManifest.title || currentManifest.book_id}</h2>
              {currentBookDir && <div className="book-folder-path" title={currentBookDir}>保存到：{currentBookDir}</div>}
            </div>
            <span className="status-pill">已识别</span>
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
