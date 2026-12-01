import { useEffect, useRef, useState } from 'react';
import { Columns2, FlaskConical } from 'lucide-react';
import { api, waitForRun } from '../engine/api';
import { canonicalParams, useSnapshots } from '../engine/snapshots';
import type { Bars, Detail, Line, Parameter, Params, ParamValue, Run, View } from '../engine/types';
import { show, Visualization } from '../visualizations/Views';

function optionsFor(field: Parameter) {
  return field.kind==='boolean' ? [['true','开启'],['false','关闭']] : Object.entries(field.options);
}

function initialChoices(field: Parameter, params: Params) {
  const initial = params[field.key] ?? field.default;
  const numeric = field.kind==='number'||field.kind==='integer';
  const other = numeric && Number.isFinite(Number(initial))
    ? Math.max(field.min ?? -Infinity, Math.min(field.max ?? Infinity,
      Number((Number(initial) + (Number(initial)===(field.max??Infinity)?-1:1)*(field.step??1)).toPrecision(12))))
    : initial;
  return [String(initial),optionsFor(field).find(([value])=>value!==String(initial))?.[0]??String(other)];
}

function sharedScale(visuals: (View|undefined)[]): (View|undefined)[] {
  const title = visuals[0]?.title;
  if (!visuals.every(v=>v?.title===title)) return visuals;
  if (visuals.every((v): v is Bars=>v?.kind==='bars')) {
    const values = visuals.flatMap(v=>v.values);
    const domain: Bars['domain'] = [Math.min(0, ...values), Math.max(0, ...values)];
    return visuals.map(v=>({...v,domain}));
  }
  if (visuals.every((v): v is Line=>v?.kind==='line')) {
    const points = visuals.flatMap(v=>[...v.series.flatMap(s=>s.points),...(v.contours??[]).flatMap(s=>s.path)]);
    if (!points.length) return visuals;
    const x = points.map(p=>p[0]), y = points.map(p=>p[1]);
    const domain: Line['domain'] = [Math.min(...x),Math.max(...x),Math.min(...y),Math.max(...y)];
    return visuals.map(v=>({...v,domain}));
  }
  return visuals;
}

type Compared = {run:Run; label:string};

function ComparisonResults({entries,detail}: {entries:Compared[];detail:Detail}) {
  const [progress,setProgress] = useState(100);
  const [viewTitle,setViewTitle] = useState('');
  const frames = entries.map(({run})=>run.events[Math.round((run.events.length-1)*progress/100)]);
  const viewLists = frames.map(frame=>frame?.state.views??[]);
  const common = viewLists[0].filter(visual=>viewLists.every(list=>list.some(v=>v.title===visual.title)));
  const selected = common.find(v=>v.title===viewTitle) ?? common.find(v=>v.kind===detail.preview) ?? common[0];
  const visuals = sharedScale(viewLists.map(list=>list.find(v=>v.title===selected?.title) ?? list.find(v=>v.kind===detail.preview) ?? list[0]));
  const metrics = [...new Set(entries.flatMap(({run})=>Object.keys(run.result.metrics??{})))];
  const differences = detail.params.filter(param=>new Set(entries.map(({run})=>run.params[param.key])).size>1);
  return <>
    <div className="comparison-view-controls">
      <label className="compare-timeline">同步进度 <input type="range" min="0" max="100" value={progress} onChange={e=>setProgress(Number(e.target.value))}/><span>{progress}%</span></label>
      {common.length>1 && <label>并排图表 <select value={selected?.title} onChange={e=>setViewTitle(e.target.value)}>
        {common.map(view=><option key={view.title}>{view.title}</option>)}
      </select></label>}
    </div>
    <div className="compare-views">{entries.map(({run,label},i)=><div className="compare-visual" key={i}>
      <h4>{label}</h4><small>{frames[i] ? frames[i].step+1 : 0} / {run.events.length} · {frames[i]?.phase}</small>
      {visuals[i] && <Visualization data={visuals[i]} compact={!["text","table"].includes(visuals[i].kind)}/>}
    </div>)}</div>
    <div className="data-scroll"><table className="data-table"><thead><tr><th>最终指标</th>{entries.map(({label},i)=><th key={i}>{label}</th>)}</tr></thead>
    <tbody>{metrics.map(metric=><tr key={metric}><th scope="row">{metric}</th>{entries.map(({run},i)=><td key={i}>{show(run.result.metrics?.[metric])}</td>)}</tr>)}
      <tr><th scope="row">单次计算与轨迹记录 / ms</th>{entries.map(({run},i)=><td key={i}>{show(run.elapsed_ms)}</td>)}</tr></tbody></table></div>
    <details className="comparison-config">
      <summary>对比配置 · 共同种子 {entries[0].run.seed}</summary>
      {differences.length ? <div className="data-scroll"><table className="data-table"><thead><tr><th>差异参数</th>
        {entries.map(({label},i)=><th key={i}>{label}</th>)}</tr></thead><tbody>{differences.map(param=><tr key={param.key}>
          <th scope="row">{param.label}</th>{entries.map(({run},i)=><td key={i}>{param.options[String(run.params[param.key])]??show(run.params[param.key])}</td>)}
        </tr>)}</tbody></table></div> : <p>两组使用相同配置。</p>}
    </details>
  </>;
}

export function Compare({detail,params,seed}: {detail:Detail;params:Params;seed:number|string}) {
  const keys = [detail.compare_key,...(detail.compare_options??[])];
  const fields = keys.flatMap(key=>detail.params.filter(item=>item.key===key));
  const fallback = detail.params.find(item=>item.kind==='select'||item.kind==='number');
  const [parameter,setParameter] = useState(fields[0]?.key ?? fallback?.key);
  const field = detail.params.find(item=>item.key===parameter);
  const options = field ? optionsFor(field) : [];
  const [choices,setChoices] = useState<string[]>(()=>field ? initialChoices(field,params) : []);
  const snapshots = useSnapshots(state=>state.items).filter(item=>item.algorithmId===detail.id);
  const [mode,setMode] = useState<'param'|'snapshots'>('param');
  const [selection,setSelection] = useState(['','']);
  const selected = selection.map(id=>snapshots.find(item=>item.id===id));
  const [overrideSeed,setOverrideSeed] = useState<number|string>();
  const sharedSeed = mode==='param' ? seed : overrideSeed ?? selected[0]?.seed ?? seed;
  const [results,setResults] = useState<Compared[]>([]);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const abort = useRef<AbortController|null>(null);
  useEffect(()=>()=>abort.current?.abort(),[]);
  if (!field) return <p className="empty-inline">此展品没有可并排比较的参数。</p>;

  function resetResults() {setResults([]);setError('');}
  const label=(value:ParamValue)=>options.find(([key])=>key===String(value))?.[1]??String(value);

  async function execute() {
    if (busy || !field) return;
    resetResults();
    setBusy(true);
    const controller = new AbortController();
    abort.current = controller;
    try {
      const numericSeed=Number(sharedSeed);
      if (sharedSeed==='' || !Number.isInteger(numericSeed) || numericSeed<0 || numericSeed>4294967295) {
        throw new Error('随机种子必须为 0 至 4294967295 的整数。');
      }
      let variants: Params[], labels: string[];
      if (mode==='snapshots') {
        const [a,b] = selected;
        if (!a || !b || a.id===b.id) throw new Error('请选择同一算法的两份不同快照。');
        variants = [a,b].map(item=>canonicalParams(detail,item.params));
        labels = [a.name,b.name];
      } else {
        variants = choices.map(value=>{
          let parsed: ParamValue = value;
          if (field.kind==='boolean') parsed=value==='true';
          if (field.kind==='number'||field.kind==='integer') parsed=value.trim()===''?'':Number(value);
          return {...params,[field.key]:parsed};
        });
        if (new Set(variants.map(item=>item[field.key])).size!==variants.length) throw new Error('请为每组实验选择不同的参数值。');
        labels = variants.map(item=>label(item[field.key]));
      }
      const result = await waitForRun(await api.compare(detail.id,variants,numericSeed),controller.signal,()=>{});
      if (!controller.signal.aborted) setResults(result.runs.map((run,i)=>({run,label:labels[i]})));
    } catch (failure) { if (!controller.signal.aborted) setError((failure as Error).message); }
    finally { if (abort.current===controller) {abort.current=null;setBusy(false);} }
  }

  return <div className="comparison">
    <div className="comparison-controls">
      <h3><Columns2 size={17}/> 实验对比</h3>
      {detail.compare_key && <label className="compare-mode">比较方式 <select value={mode} disabled={busy} onChange={event=>{
        setMode(event.target.value==='snapshots'?'snapshots':'param');resetResults();
      }}><option value="param">调整一个参数</option><option value="snapshots">比较两份快照</option></select></label>}
      {mode==='param' ? <>
        <p>各组共用当前其余参数和种子 {seed || '—'}。</p>
        {fields.length>1 ? <label className="compare-mode">对比参数 <select value={parameter} disabled={busy} onChange={event=>{
          const next = fields.find(item=>item.key===event.target.value);
          if (!next) return;
          setParameter(next.key);setChoices(initialChoices(next,params));resetResults();
        }}>{fields.map(item=><option key={item.key} value={item.key}>{item.label}</option>)}</select></label> : <strong>{field.label}</strong>}
        <small className="compare-hint">{field.help}</small>
      </> : <p>两组共用同一随机种子，并保留各快照的输入与参数。</p>}
      <div className="variant-row">
        {mode==='param' ? <>
          {choices.map((value,i)=><label key={i}>实验 {i+1}{options.length
            ? <select value={value} disabled={busy} aria-label={`实验 ${i+1} 参数`} onChange={event=>{setChoices(prev=>prev.map((v,j)=>i===j?event.target.value:v));resetResults();}}>{options.map(([value,name])=><option value={value} key={value}>{name}</option>)}</select>
            : <input type="number" disabled={busy} min={field.min??undefined} max={field.max??undefined} step={field.step??'any'} aria-label={`实验 ${i+1} 参数`} value={value}
                onChange={event=>{setChoices(prev=>prev.map((v,j)=>i===j?event.target.value:v));resetResults();}}/>}</label>)}
          {choices.length===2 && (options.length===0||options.length>=3) && <button disabled={busy} className="button secondary small" onClick={()=>setChoices([...choices,options.find(([value])=>!choices.includes(value))?.[0]??choices[0]])}>添加第三组</button>}
          {choices.length===3 && <button disabled={busy} className="button secondary small" onClick={()=>setChoices(choices.slice(0,2))}>移除第三组</button>}
        </> : <>
          {selection.map((id,index)=><label key={index}>快照 {index+1}<select disabled={busy} value={id} onChange={event=>{
            setSelection(prev=>prev.map((value,i)=>i===index?event.target.value:value));resetResults();
          }}><option value="">选择快照</option>{snapshots.map(item=><option key={item.id} value={item.id}>{item.name} · 种子 {item.seed}</option>)}</select></label>)}
          <label>对比随机种子<input type="number" min="0" max="4294967295" step="1" value={sharedSeed} disabled={busy}
            onChange={event=>{setOverrideSeed(event.target.value===''?'':Number(event.target.value));resetResults();}}/></label>
        </>}
        {busy ? <button className="button secondary small" onClick={()=>abort.current?.abort()}>取消比较</button>
          : <button className="button primary small" disabled={mode==='snapshots' && (!selected[0]||!selected[1])} onClick={()=>void execute()}><FlaskConical size={15}/> 运行比较</button>}
      </div>
      {mode==='snapshots' && snapshots.length<2 && <small className="compare-hint">先在「实验快照」中保存该算法的两份配置。</small>}
    </div>
    {busy && <p role="status">正在运行实验组…</p>}{error && <p className="notice error" role="alert">{error}</p>}
    {!!results.length && <ComparisonResults entries={results} detail={detail}/>}
  </div>;
}
