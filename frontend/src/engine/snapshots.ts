import { create } from 'zustand';
import type { Detail, Metric, Metrics, Params, Run } from './types';

const key = 'algorithm-museum-snapshots-v1';
const limit = 50;

export type ExperimentSnapshot = {
  id: string;
  version: 1;
  schemaVersion: string;
  algorithmId: string;
  name: string;
  createdAt: string;
  seed: number;
  params: Params;
  metrics: Metrics;
  outcome: Record<string, Metric | Metric[]>;
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  Boolean(value) && typeof value==='object' && !Array.isArray(value);
const isMetric = (value: unknown): value is Metric =>
  value===null || typeof value==='string' || typeof value==='boolean' || (typeof value==='number' && Number.isFinite(value));
const isOutcome = (value: unknown): value is Metric | Metric[] =>
  isMetric(value) || (Array.isArray(value) && value.length<=24 && value.every(isMetric));

function isSnapshot(value: unknown): value is ExperimentSnapshot {
  if (!isRecord(value)) return false;
  const {id, version, schemaVersion, algorithmId, name, createdAt, seed, params, metrics, outcome} = value;
  return version===1 && typeof id==='string' && typeof schemaVersion==='string' && typeof algorithmId==='string'
    && typeof name==='string' && name.trim().length>0 && typeof createdAt==='string' && Number.isFinite(Date.parse(createdAt))
    && typeof seed==='number' && Number.isInteger(seed) && seed>=0 && seed<=4294967295
    && isRecord(params) && Object.values(params).every(entry=>entry!==null && isMetric(entry))
    && isRecord(metrics) && Object.values(metrics).every(isMetric)
    && isRecord(outcome) && Object.values(outcome).every(isOutcome);
}

function read(): ExperimentSnapshot[] {
  const raw = localStorage.getItem(key);
  if (raw===null) return [];
  const data: unknown = JSON.parse(raw);
  if (!Array.isArray(data) || !data.every(isSnapshot)) throw new Error('实验快照数据版本无法读取。');
  return data;
}

function load() {
  try { return {items:read(), error:''}; }
  catch { return {items:[] as ExperimentSnapshot[], error:'无法读取本地实验快照。请检查浏览器存储权限或数据版本。'}; }
}

export const useSnapshots = create(load);
window.addEventListener('storage', event=>{
  if (event.key===key || event.key===null) useSnapshots.setState(load());
});

function write(transact: (items: ExperimentSnapshot[])=>ExperimentSnapshot[]) {
  let updated: ExperimentSnapshot[];
  try { updated = transact(read()); }
  catch (error) {
    if (error instanceof SnapshotLimit) throw error;
    throw new Error('无法读取本地实验快照。');
  }
  try { localStorage.setItem(key, JSON.stringify(updated)); }
  catch { throw new Error('保存失败。请检查浏览器存储权限或清理历史快照。'); }
  useSnapshots.setState({items:updated, error:''});
}

class SnapshotLimit extends Error {}

export function saveSnapshot(run: Run, name: string) {
  const cleanName=name.trim();
  if (!cleanName || cleanName.length>80) throw new Error('实验名称需要 1–80 个字符。');
  const outcome = Object.fromEntries(Object.entries(run.result).filter(
    ([name,value])=>name!=='metrics' && isOutcome(value) && JSON.stringify(value).length<=1200,
  )) as ExperimentSnapshot['outcome'];
  const entry: ExperimentSnapshot = {
    id:crypto.randomUUID(), version:1, schemaVersion:run.schema_version, algorithmId:run.algorithm_id,
    name:cleanName, createdAt:new Date().toISOString(), seed:run.seed,
    params:run.params, metrics:run.result.metrics ?? {}, outcome,
  };
  write(items=>{
    if (items.length>=limit) throw new SnapshotLimit('已保存 50 份实验，请先删除不需要的快照。');
    return [entry,...items];
  });
}

export function deleteSnapshot(id: string) {
  write(items=>items.filter(item=>item.id!==id));
}

export function canonicalParams(detail: Detail, stored?: Params): Params {
  return Object.fromEntries(detail.params.map(({key,default:value})=>[key,stored?.[key]??value]));
}

export function snapshotUrl(entry: ExperimentSnapshot) {
  return `/exhibits/${encodeURIComponent(entry.algorithmId)}?snapshot=${encodeURIComponent(entry.id)}`;
}
