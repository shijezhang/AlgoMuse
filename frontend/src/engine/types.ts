import type { components } from './openapi.generated';

type Schema<Name extends keyof components['schemas']> = components['schemas'][Name];

export type Parameter = Schema<'ParameterSchema'>;
export type ParamValue = Parameter['default'];
export type Params = Record<string, ParamValue>;
export type Metric = number | string | boolean | null;
export type Metrics = Record<string, Metric>;
export type Pair = [number, number];
export type Cells = (number | string | null)[][];
export type Series = { name: string; points: Pair[] };
type Chart = { title: string };
export type Bars = Chart & { kind: 'bars'; values: number[]; labels?: string[]; active?: number[]; done?: number[] };
export type Matrix = Chart & { kind: 'matrix'; values: Cells; rows?: string[]; columns?: string[]; active?: Pair[]; selectable?: boolean; scale?: 'probability' | 'diverging' };
export type Line = Chart & { kind: 'line'; series: Series[]; xLabel?: string; yLabel?: string; contours?: {path: Pair[]}[] };
export type Scatter = Chart & { kind: 'scatter'; points: { x: number; y: number; group?: number; label?: string; shape?: string }[]; lines?: Series[]; regions?: { x: number; y: number; width: number; height: number; group: number }[]; domain?: [number, number, number, number]; equalAspect?: boolean };
export type Grid = Chart & { kind: 'grid'; cells: string[][]; weights?: (number | null)[][] };
export type Tree = Chart & { kind: 'tree'; nodes: {id: string; label: string; detail?: string; active?: boolean; level?: number}[]; edges: {from: string; to: string; label?: string}[] };
export type Tokens = Chart & { kind: 'tokens'; items: {text: string; id?: number | string; active?: boolean}[] };
export type Table = Chart & { kind: 'table'; columns: string[]; rows: Cells; active?: number };
export type Flow = Chart & { kind: 'flow'; items: {label: string; detail?: string; active?: boolean}[] };
export type TextVisual = Chart & { kind: 'text'; text: string };
export type View = Bars | Matrix | Line | Scatter | Grid | Tree | Tokens | Table | Flow | TextVisual;

export type TraceEvent = Schema<'TraceEvent'> & {state: {views?: View[]}; metrics: Metrics};
export type Run = Schema<'RunResponse'> & {events: TraceEvent[]; result: {metrics?: Metrics}};
export type Comparison = Schema<'ComparisonResponse'> & {runs: Run[]};
export type Job<T> = Omit<Schema<'JobResponse'>, 'result'> & {result: T | null};
export type Exhibit = Schema<'ExhibitSummary'>;
export type Gallery = Schema<'GallerySummary'>;
export type Detail = Schema<'ExhibitDetail'>;
export type Knowledge = Schema<'KnowledgeResponse'>;
export type Catalog = Schema<'CatalogResponse'>;
export type ErrorResponse = Schema<'ErrorResponse'>;
export type RunRequest = Schema<'RunRequest'>;
export type CompareRequest = Schema<'CompareRequest'>;
