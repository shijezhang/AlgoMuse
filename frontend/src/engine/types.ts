import type { components, paths } from './openapi.generated';

type Schema<Name extends keyof components['schemas']> = components['schemas'][Name];

export type Parameter = Schema<'ParameterSchema'>;
export type ParamValue = Parameter['default'];
export type Params = Record<string, ParamValue>;
export type Pair = Schema<'Series'>['points'][number];
export type Cells = Schema<'Matrix'>['values'];
export type Bars = Schema<'Bars'>;
export type Matrix = Schema<'Matrix'>;
export type Line = Schema<'Line'>;
export type Scatter = Schema<'Scatter'>;
export type Grid = Schema<'Grid'>;
export type Tree = Schema<'Tree'>;
export type Tokens = Schema<'Tokens'>;
export type Flow = Schema<'Flow'>;
export type View = NonNullable<Schema<'TraceState'>['views']>[number];
export type Previews = paths['/api/previews']['get']['responses'][200]['content']['application/json'];

export type TraceEvent = Schema<'TraceEvent'>;
export type Run = Schema<'RunResponse'>;
export type Comparison = Schema<'ComparisonResponse'>;
export type Job<T> = Omit<Schema<'JobResponse'>, 'result'> & {result: T | null};
export type Exhibit = Schema<'ExhibitSummary'>;
export type Gallery = Schema<'GallerySummary'>;
export type Detail = Schema<'ExhibitDetail'>;
export type Knowledge = Schema<'KnowledgeResponse'>;
export type Catalog = Schema<'CatalogResponse'>;
export type ErrorResponse = Schema<'ErrorResponse'>;
export type RunRequest = Schema<'RunRequest'>;
export type CompareRequest = Schema<'CompareRequest'>;
