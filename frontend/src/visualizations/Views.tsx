import { memo, useId, useState } from 'react';
import type { ReactNode } from 'react';
import { Copy } from 'lucide-react';
import type { Bars, Cells, Flow, Grid, Line, Matrix, Pair, Scatter, Tokens, Tree, View } from '../engine/types';

const color = (index = 0) => `var(--plot-${((index % 6) + 6) % 6 + 1})`;
const W = 600;
const H = 270;

export function show(value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'boolean') return value ? '是' : '否';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : Number(value.toPrecision(5)).toString();
  return String(value);
}

function Svg({children, title, height = H, width = W}: {children: ReactNode; title: string; height?: number; width?: number}) {
  return <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={title}>{children}</svg>;
}

export function BarChart({data, compact = false}: {data: Bars; compact?: boolean}) {
  const h = compact ? 155 : H;
  const [min,max] = data.domain ?? [Math.min(0, ...data.values),Math.max(0, ...data.values)];
  const y = (v: number) => 14 + (max - v) * (h - 42) / (max - min || 1);
  const band = (W - 28) / Math.max(data.values.length, 1);
  const stride = Math.max(1, Math.ceil(data.values.length/(compact?12:18)));
  return <Svg title={data.title} height={h}>
    {Array.from({length: 5}, (_, i) => <line key={i} className="chart-grid" x1="12" x2={W-12} y1={14 + (h-42)*i/4} y2={14+(h-42)*i/4}/>)}
    <line className="chart-baseline" x1="12" x2={W - 12} y1={y(0)} y2={y(0)}/>
    {data.values.map((value, index) => {
      const x = 14 + band * (index + 0.5);
      const active = data.active?.includes(index);
      const done = data.done?.includes(index);
      const label = String(data.labels?.[index] ?? index+1);
      const maxLabelLength = Math.max(2, Math.floor(band*stride/10));
      const shortLabel = label.length>maxLabelLength ? label.slice(0,maxLabelLength-1)+'…' : label;
      return <g key={index}>
        <title>{label} · {show(value)}{active ? ' · 当前项' : done ? ' · 已完成' : ''}</title>
        <rect x={x - band * .32} y={Math.min(y(value), y(0))} width={band * .64}
          height={Math.max(2, Math.abs(y(value) - y(0)))} rx="3"
          fill={active ? 'var(--highlight)' : done ? 'var(--accent)' : 'var(--bar)'}
          stroke={active ? 'var(--text)' : 'none'} strokeWidth={active ? 1.2 : 0}/>
        {!compact && data.values.length <= 16 && <text x={x} y={value >= 0 ? y(value) - 5 : y(value)+13} textAnchor="middle">{show(value)}</text>}
        {index % stride === 0 && <text className="plot-label" x={x} y={h-7} textAnchor="middle">{shortLabel}</text>}
      </g>;
    })}
  </Svg>;
}

function coordinate(points: Pair[], domain?: [number, number, number, number], equalAspect = false) {
  let [x0,x1,y0,y1] = domain ?? [
    Math.min(...points.map(p=>p[0])), Math.max(...points.map(p=>p[0])),
    Math.min(...points.map(p=>p[1])), Math.max(...points.map(p=>p[1])),
  ];
  if (!points.length && !domain) [x0,x1,y0,y1] = [0,1,0,1];
  if (x0 === x1) { x0 -= 1; x1 += 1; }
  if (y0 === y1) { y0 -= 1; y1 += 1; }
  if (equalAspect) {
    const ratio = (W-78)/(H-54);
    const oldWidth=x1-x0, oldHeight=y1-y0;
    if (oldWidth/oldHeight>ratio) {
      const extra=(oldWidth/ratio-oldHeight)/2;
      y0-=extra; y1+=extra;
    } else {
      const extra=(oldHeight*ratio-oldWidth)/2;
      x0-=extra; x1+=extra;
    }
  }
  return {x0,x1,y0,y1,x:(v:number)=>54+(v-x0)*(W-78)/(x1-x0),y:(v:number)=>H-40-(v-y0)*(H-54)/(y1-y0)};
}
type Coordinate = ReturnType<typeof coordinate>;
const tick = (value: number) => show(Number(value.toPrecision(3)));

function Axes({c, xLabel, yLabel}: {c: Coordinate; xLabel?: string; yLabel?: string}) {
  return <>
    {Array.from({length: 6}, (_, i) => {
      const x = c.x0 + (c.x1-c.x0)*i/5;
      const y = c.y0 + (c.y1-c.y0)*i/5;
      return <g key={i}>
        <line className="chart-grid" x1={c.x(x)} x2={c.x(x)} y1={c.y(c.y0)} y2={c.y(c.y1)}/>
        <line className="chart-grid" x1={c.x(c.x0)} x2={c.x(c.x1)} y1={c.y(y)} y2={c.y(y)}/>
        <text className="axis-value" x={c.x(x)} y={H-21} textAnchor="middle">{tick(x)}</text>
        <text className="axis-value" x={48} y={c.y(y)+4} textAnchor="end">{tick(y)}</text>
      </g>;
    })}
    {xLabel && <text className="plot-label" x={W-24} y={H-3} textAnchor="end">{xLabel}</text>}
    {yLabel && <text className="plot-label" x={54} y={10}>{yLabel}</text>}
  </>;
}

const polyline = (points: Pair[], c: Coordinate) => points.map(([x,y]) => `${c.x(x)},${c.y(y)}`).join(' ');

function LineChart({data, compact}: {data: Line; compact?: boolean}) {
  const c = coordinate([...data.series.flatMap(s=>s.points), ...(data.contours ?? []).flatMap(s=>s.path)], data.domain);
  return <>
    <Svg title={data.title}>
      <Axes c={c} xLabel={data.xLabel} yLabel={data.yLabel}/>
      {data.contours?.map((contour,i)=><polyline key={i} points={polyline(contour.path,c)} fill="none" stroke="var(--contour)" strokeWidth="1.4" />)}
      {data.series.map((series,i) => <g key={series.name}>
        <title>{series.name}</title>
        <polyline points={polyline(series.points,c)} stroke={color(i)} strokeWidth="2.5" fill="none" />
        {series.points.slice(-1).map(([x,y]) => <circle key="last" cx={c.x(x)} cy={c.y(y)} r="4.5" fill={color(i)} stroke="var(--text)">
          <title>{series.name} · {show(x)}, {show(y)}</title>
        </circle>)}
      </g>)}
    </Svg>
    {!compact && <div className="legend">{data.series.map((s,i)=><span key={s.name}><i style={{background:color(i)}}/>{s.name}</span>)}</div>}
  </>;
}

function RegionGrid({grid,c}: {grid:NonNullable<Scatter['regionGrid']>;c:Coordinate}) {
  const [x0,y0] = grid.origin;
  const [dx,dy] = grid.step;
  const paths = new Map<number,string>();
  grid.groups.forEach((row,j)=>row.forEach((group,i)=>{
    const x1 = c.x(x0+i*dx), x2 = c.x(x0+(i+1)*dx);
    const y1 = c.y(y0+j*dy), y2 = c.y(y0+(j+1)*dy);
    paths.set(group,(paths.get(group)??'')+`M${x1} ${y1}H${x2}V${y2}H${x1}Z`);
  }));
  return <>{[...paths].map(([group,path])=><path key={group} d={path} fill={color(group)} fillOpacity=".14"/>)}</>;
}

function ScatterChart({data, compact}: {data: Scatter; compact?: boolean}) {
  const c = coordinate([...data.points.map(p=>[p.x,p.y] as Pair), ...(data.lines ?? []).flatMap(s=>s.points)], data.domain, data.equalAspect);
  const legend = new Map(data.lines?.flatMap((line, i) => line.legend === false ? [] : [[line.name, {ink:color(line.group ?? i), dashed:line.dash}] as const]));
  return <><Svg title={data.title}>
    {data.regionGrid && <RegionGrid grid={data.regionGrid} c={c}/>}
    {data.regions?.map((region,i)=><rect key={i} x={c.x(region.x)} y={c.y(region.y+region.height)}
      width={c.x(region.x+region.width)-c.x(region.x)} height={c.y(region.y)-c.y(region.y+region.height)}
      fill={color(region.group)} fillOpacity=".14"/>)}
    <Axes c={c}/>
    {data.lines?.map((s,i)=><polyline key={i} points={polyline(s.points,c)} fill="none" stroke={color(s.group ?? i)} strokeWidth="2.5" strokeDasharray={s.dash ? "5 3" : undefined}>
      <title>{s.name}</title></polyline>)}
    {data.points.map((p,i) => {
      const x = c.x(p.x), y = c.y(p.y);
      const label = p.label || `${show(p.x)}, ${show(p.y)} · 组 ${(p.group ?? 0) + 1}`;
      return p.shape === 'square' || p.shape === 'centroid'
        ? <rect key={i} x={x-4.5} y={y-4.5} width="9" height="9" fill={color(p.group)} stroke="var(--text)"><title>{label}</title></rect>
        : <circle key={i} cx={x} cy={y} r={compact ? 5 : 4} fill={color(p.group)} stroke={p.group === 1 ? 'var(--text)' : 'var(--surface)'}><title>{label}</title></circle>;
    })}
  </Svg>{data.legend && !compact && <div className="legend">{[...legend].map(([name, {ink,dashed}]) => <span key={name}><i className={dashed?"legend-dashed":undefined} style={{background:dashed?undefined:ink,borderColor:ink}}/>{name}</span>)}</div>}</>;
}

function Heatmap({data, compact}: {data: Matrix; compact?: boolean}) {
  const [selected,setSelected] = useState(0);
  const row = Math.min(selected, data.values.length-1);
  const numbers = data.values.flat().filter((v): v is number => typeof v === 'number');
  const limit = data.scale === 'probability' ? 1 : Math.max(1e-9, ...numbers.map(Math.abs));
  if (compact) {
    const r = data.values.length || 1, c = data.values[0]?.length || 1;
    const size = Math.min(530 / c, 133 / r);
    return <Svg title={data.title} height={150}>{data.values.map((items,i)=>items.map((v,j)=><rect key={`${i},${j}`}
      x={W/2-c*size/2+j*size} y={8+i*size} width={Math.max(1,size-3)} height={Math.max(1,size-3)} rx="3"
      fill={typeof v === 'number' && v < 0 ? 'var(--highlight)' : 'var(--accent)'} opacity={typeof v === 'number' ? .12+.8*Math.abs(v)/limit : .08}/>))}</Svg>;
  }
  return <>
    <div className="data-scroll">
      <table className="heatmap" aria-label={data.title}>
        {(data.rowLabel||data.columnLabel) && <caption>{data.rowLabel && `行 · ${data.rowLabel}`}{data.columnLabel && `　列 · ${data.columnLabel}`}</caption>}
        <thead><tr><th scope="col"/><>{(data.columns ?? data.values[0]?.map((_,i)=>String(i+1)) ?? []).map((label,i)=><th key={i} scope="col">{label}</th>)}</></tr></thead>
        <tbody>{data.values.map((items,i)=><tr key={i} className={data.selectable && i===row ? 'selected-row' : ''}>
          <th scope="row">{data.selectable ? <button type="button" className="row-select" onClick={()=>setSelected(i)} aria-pressed={i===row}>{data.rows?.[i] ?? i+1}</button> : data.rows?.[i] ?? i+1}</th>
          {items.map((v,j) => {
            const marked = data.active?.some(([r,c])=>r===i && c===j);
            const masked = data.masked?.[i]?.[j];
            const location = `${data.rows?.[i]??i+1} / ${data.columns?.[j]??j+1}`;
            return <td key={j} className={`${marked?'marked-cell':''} ${masked?'masked-cell':''}`} title={`${location} · ${show(v)}${masked?' · 因果遮罩':v===null?' · 无值':''}`}
              style={{background:typeof v === 'number' ? `color-mix(in srgb, var(--${v<0?'highlight':'accent'}) ${10+65*Math.abs(v)/limit}%, var(--surface))` : 'var(--surface)'}}>
              {show(v)}</td>;
          })}
        </tr>)}</tbody>
      </table>
    </div>
    {data.selectable && row >= 0 && <div className="matrix-selection">
      <span>选中 {data.rowLabel??'行'} · {data.rows?.[row] ?? row+1} {data.scale==='probability' && ` · 概率和 ${show(data.values[row].reduce<number>((sum,value)=>sum+(typeof value==='number'?value:0),0))}`}</span>
      <BarChart compact data={{kind:'bars', title:'所选行分布', values:data.values[row].map(v=>typeof v==='number'?v:0),labels:data.columns}}/>
    </div>}
  </>;
}

const stateLabels: Record<string,string> = {empty:'空地',wall:'障碍',start:'起点',goal:'终点',frontier:'待访问',visited:'已访问',active:'当前',path:'路径'};
const stateSymbols: Record<string,string> = {empty:'',wall:'×',start:'S',goal:'G',frontier:'·',visited:'▪',active:'◆',path:'•'};

function GridChart({data,compact}: {data:Grid;compact?:boolean}) {
  return <div className={compact ? 'grid-wrap compact' : 'grid-wrap'}>
    <div className="algo-grid" role="img" aria-label={data.title}
      style={{gridTemplateColumns:`repeat(${data.cells[0]?.length || 1}, minmax(${compact ? '3px' : '19px'}, 1fr))`}}>
      {data.cells.flatMap((row,r)=>row.map((state,c)=><span className={`tile tile-${state}`} key={`${r}-${c}`}
        title={`${r}, ${c} · ${stateLabels[state] ?? state}${data.weights?.[r]?.[c] != null ? ' · '+(data.weightLabel ?? '权重')+' '+show(data.weights[r][c]) : ''}`}>
        {!compact && (data.labels ? data.labels[r]?.[c] || stateSymbols[state] : (stateSymbols[state] || (data.weights?.[r]?.[c] != null && data.weights[r][c] !== 1 ? data.weights[r][c] : '')))}
      </span>))}
    </div>
    {!compact && <div className="legend grid-legend">{Object.entries(stateLabels).filter(([key])=>key!=='empty').map(([key,label])=><span key={key}><i className={`tile tile-${key}`}>{stateSymbols[key]}</i>{label}</span>)}</div>}
  </div>;
}

function TreeChart({data,compact}: {data:Tree;compact?:boolean}) {
  const marker = useId();
  const level = new Map(data.nodes.map(n=>[n.id,n.level ?? 0]));
  for (let pass=0;pass<data.nodes.length;pass++) {
    for (const edge of data.edges) {
      const source = level.get(edge.from);
      const target = data.nodes.find(n=>n.id===edge.to);
      if (source !== undefined && target && target.level === undefined) level.set(target.id,Math.max(level.get(target.id) ?? 0, Math.min(source+1,data.nodes.length-1)));
    }
  }
  const levels = [...new Set(level.values())].sort((a,b)=>a-b);
  const groups = levels.map(depth=>data.nodes.filter(n=>level.get(n.id)===depth));
  const width = Math.max(W, ...groups.map(group=>group.length*143));
  const height = Math.max(compact?150:H, groups.length * 80 + 20);
  const loc = new Map(groups.flatMap((group,row)=>group.map((n,i)=>[n.id,{x:width*(i+1)/(group.length+1),y:31+row*80}] as const)));
  return <div className="data-scroll"><Svg title={data.title} width={width} height={height}>
    <defs><marker id={marker} markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0L7 3L0 6Z" fill="var(--muted)"/></marker></defs>
    {data.edges.map((edge,i)=>{
      const from = loc.get(edge.from), to = loc.get(edge.to);
      if (!from || !to) return null;
      return <g key={i}><line x1={from.x} y1={from.y+15} x2={to.x} y2={to.y-18} stroke="var(--muted)" markerEnd={`url(#${marker})`}/>
        {edge.label && <text x={(from.x+to.x)/2+4} y={(from.y+to.y)/2}>{edge.label}</text>}</g>;
    })}
    {data.nodes.map(n=>{
      const p = loc.get(n.id);
      if (!p) return null;
      return <g key={n.id} transform={`translate(${p.x}, ${p.y})`}>
        <title>{n.label} {n.detail}</title>
        <rect x="-64" y="-17" width="128" height={n.detail ? 39 : 34} rx="6" fill="var(--surface-raised)" stroke={n.active?'var(--accent)':'var(--border)'}/>
        <text textAnchor="middle" className="node-label" y={n.detail ? -1 : 4}>{n.label.length > 16 ? n.label.slice(0,15)+'…':n.label}</text>
        {n.detail && <text textAnchor="middle" y="14">{n.detail.length > 19 ? n.detail.slice(0,18)+'…' : n.detail}</text>}
      </g>;
    })}
  </Svg></div>;
}

function DataTable({title, columns, rows, active}: {title: string; columns: string[]; rows: Cells; active?: number}) {
  return <div className="data-scroll"><table className="data-table" aria-label={title}>
    <thead><tr>{columns.map((value,i)=><th key={i} scope="col">{value}</th>)}</tr></thead>
    <tbody>{rows.map((row,i)=><tr key={i} className={active===i?'active-table-row':''}>{row.map((v,j)=><td key={j}>{show(v)}</td>)}</tr>)}</tbody>
  </table></div>;
}

function TokensView({data}: {data:Tokens}) {
  return <div className="tokens">{data.items.map((item,i)=><span className={item.active?'active-token':''} key={i}>{item.text}{item.id !== undefined && <small>#{item.id}</small>}</span>)}</div>;
}

function FlowView({data}: {data:Flow}) {
  return <ol className="flow">{data.items.map((item,i)=><li key={i} className={item.active?'active-flow':''}><strong>{item.label}</strong>{item.detail && <span>{item.detail}</span>}</li>)}</ol>;
}

function PlainText({text,compact}: {text:string;compact:boolean}) {
  const [feedback,setFeedback] = useState('');
  async function copy() {
    try {await navigator.clipboard.writeText(text);setFeedback('已复制');}
    catch {setFeedback('请选中文本复制');}
  }
  return <div className="plain-view">
    {!compact && <button className="button secondary small" onClick={()=>void copy()}><Copy size={14}/> {feedback||'复制文本'}</button>}
    <pre tabIndex={compact?undefined:0}>{compact?text.slice(0,120):text}</pre>
  </div>;
}

export const Visualization = memo(function Visualization({data,compact=false}: {data:View;compact?:boolean}) {
  switch (data.kind) {
    case 'bars': return <BarChart data={data} compact={compact}/>;
    case 'matrix': return <Heatmap data={data} compact={compact}/>;
    case 'line': return <LineChart data={data} compact={compact}/>;
    case 'scatter': return <ScatterChart data={data} compact={compact}/>;
    case 'grid': return <GridChart data={data} compact={compact}/>;
    case 'tree': return <TreeChart data={data} compact={compact}/>;
    case 'tokens': return <TokensView data={data}/>;
    case 'table': return <DataTable {...data} rows={compact ? data.rows.slice(0,4) : data.rows}/>;
    case 'text': return <PlainText text={data.text} compact={compact}/>;
    case 'flow': return <FlowView data={compact ? {...data,items:data.items.slice(0,3)} : data}/>;
  }
});
