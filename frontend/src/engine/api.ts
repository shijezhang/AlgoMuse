import type { Catalog, CompareRequest, Comparison, Detail, ErrorResponse, Job, Knowledge, Params, Run, RunRequest, View } from './types';

export type PendingJobStatus = Extract<Job<unknown>['status'], 'queued' | 'running'>;
export type JobOptions = { signal: AbortSignal; onStatus: (value: PendingJobStatus) => void };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch('/api' + path, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error('连接不到实验服务，请确认本地服务已启动。');
  }
  if (!response.ok) {
    const payload: ErrorResponse | null = await response.json().catch(() => null);
    throw new Error(payload?.error?.message || `请求失败（${response.status}）。`);
  }
  return response.json();
}

const post = (body: unknown): RequestInit => ({
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body),
});

async function submitJob<T>(path: string, body: unknown, {signal, onStatus}: JobOptions): Promise<T> {
  // Keep the submission alive so cancellation can identify a job whose acknowledgement arrives later.
  let job = await request<Job<T>>(path, post(body));
  const jobPath = '/runs/' + job.run_id;
  const cancel = () => { void request<Job<unknown>>(jobPath, {method: 'DELETE'}).catch(() => {}); };

  signal.addEventListener('abort', cancel, {once: true});
  try {
    if (signal.aborted) cancel();
    signal.throwIfAborted();
    while (job.status === 'queued' || job.status === 'running') {
      onStatus(job.status);
      await new Promise<void>((resolve) => setTimeout(resolve, 100));
      signal.throwIfAborted();
      job = await request<Job<T>>(jobPath, {signal});
    }
    signal.throwIfAborted();
    if (job.status === 'completed' && job.result !== null) return job.result;
    throw new Error(job.error?.message || '实验已取消。');
  } finally {
    signal.removeEventListener('abort', cancel);
  }
}

export const api = {
  catalog: () => request<Catalog>('/catalog'),
  detail: (id: string) => request<Detail>('/exhibits/' + id),
  knowledge: (id: string) => request<Knowledge>(`/exhibits/${id}/knowledge`),
  previews: () => request<Record<string, View[]>>('/previews'),
  run: (id: string, params: Params, seed: number, options: JobOptions) =>
    submitJob<Run>(`/exhibits/${id}/runs`, {params, seed} satisfies RunRequest, options),
  compare: (id: string, variants: Params[], seed: number, options: JobOptions) =>
    submitJob<Comparison>(`/exhibits/${id}/compare`, {variants, seed} satisfies CompareRequest, options),
};
