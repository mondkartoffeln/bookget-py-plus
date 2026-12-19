import { useState, useEffect, useCallback, useRef } from 'react';
import type { ManifestData, DownloadEvent } from '../types';
import type { TransportAdapter, DiscoverRequest, DownloadRequest, ExpandRequest, DeleteNodesRequest } from '../transport/types';

export interface DownloadManagerState {
  /** Manifest data keyed by taskId */
  manifests: Record<string, ManifestData>;
  /** Set of currently downloading taskIds */
  activeDownloads: Set<string>;
  /** Result state for tasks started during this page session. */
  taskStates: Record<string, TaskState>;
  /** Loading state for async operations */
  loading: boolean;
}

export interface TaskState {
  status: 'downloading' | 'completed' | 'error';
  message?: string;
  percent?: number;
  completed?: number;
  total?: number;
}

export interface DownloadManagerActions {
  discover: (req: DiscoverRequest) => Promise<ManifestData>;
  startDownload: (req: DownloadRequest) => Promise<void>;
  cancelDownload: (taskId: string) => Promise<void>;
  expandNode: (req: ExpandRequest) => Promise<ManifestData>;
  deleteNodes: (req: DeleteNodesRequest) => Promise<void>;
  /** Manually set/update a manifest (e.g. from external state) */
  setManifest: (taskId: string, manifest: ManifestData) => void;
}

/**
 * Core hook for managing download state via a TransportAdapter.
 */
export function useDownloadManager(
  transport: TransportAdapter,
): DownloadManagerState & DownloadManagerActions {
  const [manifests, setManifests] = useState<Record<string, ManifestData>>({});
  const [activeDownloads, setActiveDownloads] = useState<Set<string>>(new Set());
  const [taskStates, setTaskStates] = useState<Record<string, TaskState>>({});
  const [loading, setLoading] = useState(false);
  const transportRef = useRef(transport);
  transportRef.current = transport;

  // Subscribe to transport events
  useEffect(() => {
    const unsub = transport.subscribe((event: DownloadEvent) => {
      switch (event.type) {
        case 'manifest_updated': {
          const manifest = event.data.manifest as ManifestData;
          if (manifest) {
            setManifests(prev => ({ ...prev, [event.taskId]: manifest }));
          }
          break;
        }
        case 'progress': {
          const n = (key: string) => Number(event.data[key] ?? 0) || 0;
          setTaskStates(prev => ({
            ...prev,
            [event.taskId]: {
              ...prev[event.taskId],
              status: 'downloading',
              percent: n('percent'),
              completed: n('completed'),
              total: n('total'),
            },
          }));
          setActiveDownloads(prev => {
            if (!prev.has(event.taskId)) {
              const next = new Set(prev);
              next.add(event.taskId);
              return next;
            }
            return prev;
          });
          break;
        }
        case 'task_completed': {
          const manifest = event.data.manifest as ManifestData | undefined;
          if (manifest) {
            setManifests(prev => ({ ...prev, [event.taskId]: manifest }));
          }
          setTaskStates(prev => ({
            ...prev,
            [event.taskId]: { ...prev[event.taskId], status: 'completed', percent: 100, message: '已完成' },
          }));
          setActiveDownloads(prev => {
            const next = new Set(prev);
            next.delete(event.taskId);
            return next;
          });
          break;
        }
        case 'task_error': {
          setTaskStates(prev => ({
            ...prev,
            [event.taskId]: { ...prev[event.taskId], status: 'error', message: String(event.data.message || '下载没有完成') },
          }));
          setActiveDownloads(prev => {
            const next = new Set(prev);
            next.delete(event.taskId);
            return next;
          });
          break;
        }
      }
    });
    return unsub;
  }, [transport]);

  const discover = useCallback(async (req: DiscoverRequest): Promise<ManifestData> => {
    setLoading(true);
    try {
      const manifest = await transportRef.current.discover(req);
      return manifest;
    } finally {
      setLoading(false);
    }
  }, []);

  const startDownload = useCallback(async (req: DownloadRequest): Promise<void> => {
    setTaskStates(prev => ({
      ...prev,
      [req.taskId]: { status: 'downloading', percent: 0, completed: 0, total: prev[req.taskId]?.total },
    }));
    setActiveDownloads(prev => new Set(prev).add(req.taskId));
    try {
      await transportRef.current.startDownload(req);
    } catch (e) {
      setTaskStates(prev => ({
        ...prev,
        [req.taskId]: { ...prev[req.taskId], status: 'error', message: e instanceof Error ? e.message : String(e) },
      }));
      setActiveDownloads(prev => {
        const next = new Set(prev);
        next.delete(req.taskId);
        return next;
      });
    }
  }, []);

  const cancelDownload = useCallback(async (taskId: string): Promise<void> => {
    await transportRef.current.cancelDownload(taskId);
    setActiveDownloads(prev => {
      const next = new Set(prev);
      next.delete(taskId);
      return next;
    });
  }, []);

  const expandNode = useCallback(async (req: ExpandRequest): Promise<ManifestData> => {
    setLoading(true);
    try {
      const manifest = await transportRef.current.expandNode(req);
      setManifests(prev => ({ ...prev, [req.taskId]: manifest }));
      return manifest;
    } finally {
      setLoading(false);
    }
  }, []);

  const deleteNodes = useCallback(async (req: DeleteNodesRequest): Promise<void> => {
    await transportRef.current.deleteNodes(req);
  }, []);

  const setManifest = useCallback((taskId: string, manifest: ManifestData) => {
    setManifests(prev => ({ ...prev, [taskId]: manifest }));
  }, []);

  return {
    manifests,
    activeDownloads,
    taskStates,
    loading,
    discover,
    startDownload,
    cancelDownload,
    expandNode,
    deleteNodes,
    setManifest,
  };
}
