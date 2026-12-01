import type { Catalog, Comparison, Detail, Job, Knowledge, Params, Run, View } from './types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch('/api' + path, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error('连接不到实验服务，请确认本地服务已启动。');
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.error?.message || `请求失败（${response.status}）。`);
  }
  return response.json();
}

const post = (body: unknown): RequestInit => ({
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
});

export const api = {
  catalog: () => request<Catalog>('/catalog'),
  detail: (id: string) => request<Detail>('/exhibits/' + id),
  knowledge: (id: string) => request<Knowledge>(`/exhibits/${id}/knowledge`),
  previews: () => request<Record<string, View[]>>('/previews'),
  run: (id: string, params: Params, seed: number) => request<Job<Run>>(`/exhibits/${id}/runs`, post({params, seed})),
  compare: (id: string, variants: Params[], seed: number) => request<Job<Comparison>>(`/exhibits/${id}/compare`, post({variants, seed})),
  job: <T>(jobId: string, signal: AbortSignal) => request<Job<T>>('/runs/' + jobId, {signal,cache:'no-store'}),
  cancel: (jobId: string) => request<Job<unknown>>('/runs/' + jobId, {method: 'DELETE'}),
};

function pollDelay(signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    signal.throwIfAborted();
    const timer = window.setTimeout(() => {
      signal.removeEventListener('abort', abort);
      resolve();
    }, 100);
    function abort() {
      window.clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener('abort', abort, {once: true});
  });
}

export async function waitForRun<T>(job: Job<T>, signal: AbortSignal, onStatus: (value: Job<T>['status']) => void): Promise<T> {
  let current = job;
  try {
    signal.throwIfAborted();
    while (current.status === 'queued' || current.status === 'running') {
      onStatus(current.status);
      await pollDelay(signal);
      current = await api.job<T>(job.run_id, signal);
    }
    if (current.status === 'completed' && current.result) return current.result;
    throw new Error(current.error?.message || '实验已取消。');
  } finally {
    if (current.status === 'queued' || current.status === 'running') {
      void api.cancel(job.run_id).catch(() => {});
    }
  }
}
