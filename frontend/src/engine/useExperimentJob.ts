import { useEffect, useRef, useState } from 'react';
import type { JobOptions, PendingJobStatus } from './api';

type JobStage = 'submitting' | PendingJobStatus;

export function useExperimentJob() {
  const active = useRef<AbortController | null>(null);
  const [stage, setStage] = useState<JobStage | null>(null);
  const [error, setError] = useState('');

  useEffect(() => () => active.current?.abort(), []);

  function cancel() {
    active.current?.abort();
    active.current = null;
    setStage(null);
  }

  async function execute<T>(start: (options: JobOptions) => Promise<T>, onSuccess: (result: T) => void) {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setStage('submitting');
    setError('');

    const isCurrent = () => active.current === controller && !controller.signal.aborted;
    try {
      const result = await start({
        signal: controller.signal,
        onStatus: (status) => { if (isCurrent()) setStage(status); },
      });
      if (isCurrent()) onSuccess(result);
    } catch (failure) {
      if (isCurrent()) setError(failure instanceof Error ? failure.message : String(failure));
    } finally {
      if (isCurrent()) {
        active.current = null;
        setStage(null);
      }
    }
  }

  return {stage, error, execute, cancel, clearError: () => setError('')};
}
