import { useEffect, useRef, useState } from 'react';
import { Columns2, FlaskConical } from 'lucide-react';
import { api, waitForRun } from '../engine/api';
import type { Detail, Params, ParamValue, Run } from '../engine/types';
import { show, Visualization } from '../visualizations/Views';

export function Compare({detail,params,seed}: {detail:Detail;params:Params;seed:number|string}) {
  const field = detail.params.find(item=>item.key===detail.compare_key) ?? detail.params.find(item=>item.kind==='select'||item.kind==='number');
  const initial = field ? params[field.key] ?? field.default : '';
  const options: [string,string][] = field?.kind==='boolean' ? [['true','开启'],['false','关闭']] : Object.entries(field?.options??{});
  const numeric = field?.kind==='number'||field?.kind==='integer';
  const different = numeric && Number.isFinite(Number(initial))
    ? Math.max(field?.min ?? -Infinity, Math.min(field?.max ?? Infinity,
      Number(initial) + (Number(initial)===(field?.max??Infinity)?-1:1)*(field?.step??1)))
    : initial;
  const [choices,setChoices] = useState<string[]>(()=>[String(initial),options.find(([value])=>value!==String(initial))?.[0]??String(different)]);
  const [runs,setRuns] = useState<Run[]>([]);
  const [progress,setProgress] = useState(100);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const abort = useRef<AbortController|null>(null);
  useEffect(()=>()=>abort.current?.abort(),[]);
  if (!field) return <p className="empty-inline">可在知识区阅读此展品的适用条件和替代方法。</p>;
  const selected = field;
  async function execute() {
    if (busy) return;
    setError('');
    setRuns([]);
    setBusy(true);
    const controller = new AbortController();
    abort.current = controller;
    try {
      if (seed==='') throw new Error('请输入随机种子。');
      const variants = choices.map(value=>{
        let parsed: ParamValue = value;
        if (selected.kind==='boolean') parsed=value==='true';
        if (selected.kind==='number'||selected.kind==='integer') parsed=value.trim()===''?'':Number(value);
        return {...params,[selected.key]:parsed};
      });
      if (new Set(variants.map(item=>item[selected.key])).size!==variants.length) throw new Error('请为每组实验选择不同的参数值。');
      const result = await waitForRun(await api.compare(detail.id,variants,Number(seed)),controller.signal,()=>{});
      if (!controller.signal.aborted) {setRuns(result.runs);setProgress(100);}
    } catch (error) {if (!controller.signal.aborted) setError((error as Error).message);}
    finally {if (abort.current===controller) {abort.current=null;setBusy(false);}}
  }
  const metrics = [...new Set(runs.flatMap(run=>Object.keys(run.result.metrics??{})))];
  const label=(value:ParamValue)=>options.find(([key])=>key===String(value))?.[1]??String(value);
  return <div className="comparison">
    <div className="comparison-controls"><div><h3><Columns2 size={17}/> {field.label}</h3><p>各组使用当前其他参数和相同的种子。</p></div>
      <div className="variant-row">{choices.map((value,i)=><label key={i}>实验 {i+1}{options.length
        ? <select value={value} aria-label={`实验 ${i+1} 参数`} onChange={event=>setChoices(prev=>prev.map((v,j)=>i===j?event.target.value:v))}>{options.map(([value,name])=><option value={value} key={value}>{name}</option>)}</select>
        : <input type="number" min={field.min??undefined} max={field.max??undefined} step={field.step??'any'} aria-label={`实验 ${i+1} 参数`} value={value}
          onChange={event=>setChoices(prev=>prev.map((v,j)=>i===j?event.target.value:v))}/>}</label>)}
        {choices.length===2 && (options.length===0||options.length>=3) && <button className="button secondary small" onClick={()=>setChoices([...choices,options.find(([value])=>!choices.includes(value))?.[0]??String(initial)])}>添加第三组</button>}
        {choices.length===3 && <button className="button secondary small" onClick={()=>setChoices(choices.slice(0,2))}>移除第三组</button>}
        {busy ? <button className="button secondary small" onClick={()=>abort.current?.abort()}>取消比较</button>
          : <button className="button primary small" onClick={()=>void execute()}><FlaskConical size={15}/> 运行比较</button>}
      </div>
    </div>
    {busy && <p role="status">正在运行实验组…</p>}{error && <p className="notice error" role="alert">{error}</p>}
    {!!runs.length && <>
      <label className="compare-timeline">同步进度 <input type="range" min="0" max="100" value={progress} onChange={e=>setProgress(Number(e.target.value))}/><span>{progress}%</span></label>
      <div className="compare-views">{runs.map((run,i)=>{
        const frame=run.events[Math.round((run.events.length-1)*progress/100)];
        const visual=frame?.state.views?.find(view=>view.kind===detail.preview) ?? frame?.state.views?.[0];
        return <div className="compare-visual" key={i}><h4>{label(run.params[field.key])}</h4><small>{frame?.step !== undefined ? frame.step+1:0} / {run.events.length} · {frame?.phase}</small>
          {visual && <Visualization data={visual} compact/>}</div>;
      })}</div>
      <div className="data-scroll"><table className="data-table"><thead><tr><th>最终指标</th>{runs.map((run,i)=><th key={i}>{label(run.params[field.key])}</th>)}</tr></thead>
      <tbody>{metrics.map(metric=><tr key={metric}><th scope="row">{metric}</th>{runs.map((run,i)=><td key={i}>{show(run.result.metrics?.[metric])}</td>)}</tr>)}
        <tr><th scope="row">单次计算与轨迹记录 / ms</th>{runs.map((run,i)=><td key={i}>{show(run.elapsed_ms)}</td>)}</tr></tbody></table></div>
    </>}
  </div>;
}
