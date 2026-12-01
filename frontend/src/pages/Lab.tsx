import { useEffect, useRef, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Bookmark, BookOpen, ChevronRight, Code2, Columns2, FlaskConical, ListTree, Maximize2, Minimize2, PanelLeft, Pause, Play, RotateCcw, Save, SkipBack, SkipForward } from 'lucide-react';
import { api, waitForRun } from '../engine/api';
import { usePreferences } from '../engine/store';
import { canonicalParams, useSnapshots } from '../engine/snapshots';
import type { ExperimentSnapshot } from '../engine/snapshots';
import type { Catalog, Detail, Params, ParamValue, Run, TraceEvent } from '../engine/types';
import { Sidebar } from '../components/Shell';
import { Parameters } from '../components/Parameters';
import { Compare } from '../components/Comparison';
import { SnapshotPanel } from '../components/Snapshots';
import { Keyframes } from '../components/Keyframes';
import { RelatedLearning } from '../components/Learning';
import { Markdown, Source } from '../components/Knowledge';
import { show, Visualization } from '../visualizations/Views';

const tabs = [{id:'knowledge',name:'原理与数学',icon:BookOpen},{id:'trace',name:'执行 Trace',icon:ListTree},{id:'source',name:'Python 源码',icon:Code2},{id:'compare',name:'实验对比',icon:Columns2},{id:'snapshots',name:'实验快照',icon:Save}] as const;
const noEvents: TraceEvent[] = [];

function LabExperiment({detail,catalog,snapshot,missingSnapshot}: {detail:Detail;catalog:Catalog;snapshot?:ExperimentSnapshot;missingSnapshot:boolean}) {
  const gallery = catalog.galleries.find(g=>g.id===detail.gallery);
  const saved = usePreferences.getState().experiments[detail.id];
  const [params,setParams] = useState<Params>(()=>canonicalParams(detail,snapshot?.params??saved?.params));
  const [seed,setSeed] = useState<number|string>(snapshot?.seed ?? saved?.seed ?? 42);
  const [run,setRun] = useState<Run|null>(null);
  const [step,setStep] = useState(0);
  const [playing,setPlaying] = useState(false);
  const [speed,setSpeed] = useState(1);
  const [busy,setBusy] = useState('');
  const [error,setError] = useState('');
  const [dirty,setDirty] = useState(false);
  const [expanded,setExpanded] = useState(false);
  const [zoom,setZoom] = useState(100);
  const [sidebar,setSidebar] = useState(()=>window.matchMedia('(min-width: 686px)').matches);
  const [tab,setTab] = useState<typeof tabs[number]['id']>('knowledge');
  const [selectedVisual,setSelectedVisual] = useState<string|null>(null);
  const [dual,setDual] = useState(()=>detail.id==='decision-tree' && window.matchMedia('(min-width: 1081px)').matches);
  const active = useRef<AbortController|null>(null);
  const favorite = usePreferences(s=>s.favorites.includes(detail.id));
  const toggle = usePreferences(s=>s.toggleFavorite);
  const knowledge = useQuery({queryKey:['knowledge',detail.id],queryFn:()=>api.knowledge(detail.id)});
  const events = run?.events ?? noEvents;
  const frame = events[step];
  const views = frame?.state.views ?? [];
  const visualIndex = Math.max(0, views.findIndex(view=>view.title===selectedVisual));
  const nextVisual = dual && views.length > 1 ? views[(visualIndex+1)%views.length] : null;
  const fromSnapshot = snapshot && seed===snapshot.seed && detail.params.every(field=>params[field.key]===(snapshot.params[field.key]??field.default));
  const ended = events.length>0 && step===events.length-1;
  const metricEntries = Object.entries(frame?.metrics??{});

  async function launch(nextParams:Params,nextSeed:number|string,auto:boolean) {
    active.current?.abort();
    const controller = new AbortController();
    active.current=controller;
    setPlaying(false); setError(''); setBusy('正在提交实验…');
    if (nextSeed==='' || !Number.isInteger(Number(nextSeed)) || Number(nextSeed)<0 || Number(nextSeed)>4294967295) {
      setError('随机种子必须为 0 至 4294967295 的整数。');setBusy('');active.current=null;return;
    }
    try {
      const job = await api.run(detail.id,nextParams,Number(nextSeed));
      const result = await waitForRun(job,controller.signal,status=>setBusy(status==='queued'?'实验等待执行…':'正在计算轨迹…'));
      if (controller.signal.aborted) return;
      setRun(result); setStep(0); setSelectedVisual(null); setDirty(false);
      setPlaying(auto && result.events.length>1);
      usePreferences.getState().save(detail.id,result.params,result.seed);
    } catch (failure) {
      if (!controller.signal.aborted) setError((failure as Error).message);
    } finally {
      if (active.current===controller) {active.current=null;setBusy('');}
    }
  }

  useEffect(()=>{
    usePreferences.getState().visit(detail.id);
    void launch(params,seed,false);
    return ()=>active.current?.abort();
  },[detail.id]);

  useEffect(()=>{
    if (!playing) return;
    if (ended) {setPlaying(false);return;}
    const timer=window.setTimeout(()=>setStep(prev=>Math.min(prev+1,events.length-1)),350/speed);
    return ()=>window.clearTimeout(timer);
  },[playing,ended,speed,step,events.length]);

  useEffect(()=>{
    if (!expanded) return;
    function collapse(event:KeyboardEvent) {
      if (event.key==='Escape' && !event.defaultPrevented && !document.querySelector('dialog[open]')) {
        setExpanded(false);setZoom(100);
      }
    }
    window.addEventListener('keydown',collapse);
    return ()=>window.removeEventListener('keydown',collapse);
  },[expanded]);

  function update(next:Params,nextSeed:number|string=seed) {
    active.current?.abort();setBusy('');
    setParams(next);setSeed(nextSeed);setDirty(true);setPlaying(false);setError('');
  }

  function start() {
    if (playing) {setPlaying(false);return;}
    if (dirty || !run) {void launch(params,seed,true);return;}
    if (ended) setStep(0);
    if (events.length>1) setPlaying(true);
  }

  function jump(next:number) {
    setPlaying(false);
    setStep(Math.max(0,Math.min(events.length-1,next)));
  }

  return <div className={`lab-page accent-${gallery?.accent??'purple'}`}>
    <div className="lab-heading">
      <div className="breadcrumbs"><Link to="/exhibits">算法目录</Link><ChevronRight size={14}/>{gallery && <><Link to={'/galleries/'+gallery.id}>{gallery.title}</Link><ChevronRight size={14}/></>}<span>{detail.title}</span></div>
      <div className="lab-title"><div><div className="lab-title-line"><h1>{detail.title}</h1><span className="level">{detail.difficulty}</span></div><div className="english">{detail.english}</div><p>{detail.description}</p></div>
        <button className={`button secondary ${favorite?'bookmarked':''} lab-bookmark`} onClick={()=>toggle(detail.id)} aria-pressed={favorite} aria-label={favorite?'已收藏':'收藏'} title={favorite?'已收藏':'收藏'}><Bookmark size={17}/><span>{favorite?'已收藏':'收藏'}</span></button></div>
    </div>
    <div className={`lab-layout ${expanded?'expanded':''} ${!sidebar?'sidebar-closed':''}`}>
      {!expanded && sidebar && <Sidebar key={detail.id} catalog={catalog} current={detail.id}/>}
      <section className="canvas-panel" aria-label="实验画布">
        <div className="panel-header"><div className="panel-title"><FlaskConical size={17}/><h2>交互实验</h2></div><div className="panel-actions">
          {!expanded && <button className="icon-button" aria-label={sidebar?'折叠展品导航':'展开展品导航'} aria-expanded={sidebar} onClick={()=>setSidebar(v=>!v)}><PanelLeft size={17}/></button>}
          <button className="icon-button" aria-label={expanded?'退出画布放大':'放大画布'} aria-pressed={expanded} onClick={()=>{setExpanded(v=>!v);setZoom(100);}}>{expanded?<Minimize2 size={17}/>:<Maximize2 size={17}/>}</button>
        </div></div>
        {missingSnapshot && <p className="notice error" role="alert">此浏览器中找不到该实验快照。 <Link to="/experiments">查看实验历史</Link></p>}
        <div className="experiment-status"><span className={`run-status ${ended&&!dirty?'completed':''}`} role="status">{busy || (error?'实验出错':dirty?'参数已修改':playing?'播放中':ended?'实验已完成':step>0?'已暂停':run?'就绪':'等待运行')}</span>
          {fromSnapshot && snapshot && !dirty && <small>来自快照 · {snapshot.name}</small>}
          {frame && <span>{dirty ? '上次运行 · ' : ''}{frame.phase}</span>}</div>
        {error && <div className="notice error" role="alert">{error}</div>}
        {!!views.length ? <div className="canvas-content">
          {views.length>1 && <div className="visual-selection">
            <div className="visual-tabs" role="group" aria-label="切换可视化">{views.map((view,index)=><button key={index} aria-pressed={index===visualIndex} onClick={()=>setSelectedVisual(view.title)}>{view.title}</button>)}</div>
            <button className="icon-button dual-toggle" title={dual?'单图查看':'并排查看'} aria-label="并排查看" aria-pressed={dual} onClick={()=>setDual(v=>!v)}><Columns2 size={16}/></button>
          </div>}
          {expanded && <label className="canvas-zoom">图表缩放 <select value={zoom} onChange={e=>setZoom(Number(e.target.value))}>
            {[100,125,150,200].map(value=><option key={value} value={value}>{value}%</option>)}
          </select></label>}
          <div className="canvas-scroll" tabIndex={zoom>100?0:undefined} role={zoom>100?'region':undefined} aria-label={zoom>100?'缩放后的画布':undefined}>
          <div style={zoom>100 ? {width:`${zoom}%`} : undefined} className={nextVisual?'canvas-figure canvas-dual':'canvas-figure'}>
            <div className="visual-panel">{nextVisual && <h3>{views[visualIndex].title}</h3>}<Visualization key={views[visualIndex].title} data={views[visualIndex]}/></div>
            {nextVisual && <div className="visual-panel"><h3>{nextVisual.title}</h3><Visualization key={nextVisual.title} data={nextVisual}/></div>}
          </div>
          </div>
        </div> : <div className="canvas-empty"><FlaskConical size={32}/><p>{busy?'轨迹就绪后将在这里显示。':'运行实验以生成可视化。'}</p></div>}
        {frame && <p className="frame-explanation">{frame.explanation}</p>}
        <div className="playback">
          <div className="control-row">
            {busy ? <button className="button secondary small" onClick={()=>{active.current?.abort();setBusy('');}}>取消计算</button>
              : <button className="button primary small" onClick={start}>{playing?<Pause size={16}/>:<Play size={16}/>}
                {playing?'暂停':dirty||!run?'运行实验':ended?'重新播放':step>0?'继续':'开始播放'}</button>}
            <button className="icon-button" aria-label="上一步" disabled={!run||step===0||Boolean(busy)} onClick={()=>jump(step-1)}><SkipBack size={17}/></button>
            <button className="icon-button" aria-label="下一步" disabled={!run||ended||Boolean(busy)} onClick={()=>jump(step+1)}><SkipForward size={17}/></button>
            <button className="icon-button" aria-label="重置实验" disabled={!run && !busy && !error} onClick={()=>{active.current?.abort();setBusy('');setError('');jump(0);}}><RotateCcw size={17}/></button>
            <label className="speed">速度 <select aria-label="播放速度" value={speed} onChange={e=>setSpeed(Number(e.target.value))}><option value="0.5">0.5×</option><option value="1">1×</option><option value="2">2×</option><option value="4">4×</option></select></label>
          </div>
          <div className="timeline"><input aria-label="实验时间轴" type="range" min="0" max={Math.max(events.length-1,0)} value={step} disabled={events.length<2||Boolean(busy)}
            onChange={e=>jump(Number(e.target.value))}/><span className="mono">{events.length?step+1:0} / {events.length}</span></div>
          <Keyframes events={events} step={step} disabled={Boolean(busy)} jump={jump}/>
        </div>
      </section>
      {!expanded && <aside className="lab-settings">
        <Parameters detail={detail} params={params} seed={seed} setParam={(key:string,value:ParamValue)=>update({...params,[key]:value})}
          setSeed={next=>update(params,next)} preset={name=>update(canonicalParams(detail,detail.presets[name]))} reset={()=>update(canonicalParams(detail),42)}/>
        <div className="metric-panel"><div className="panel-header"><h2>实时指标</h2></div>
          {metricEntries.length ? <dl>{metricEntries.map(([key,value])=><div key={key}><dt>{key}</dt><dd>{show(value)}</dd></div>)}</dl> : <p className="empty-inline">运行后显示计算指标。</p>}
        </div>
      </aside>}
      <section className="knowledge-panel">
        <div className="knowledge-tabs" role="group" aria-label="学习内容">
          {tabs.map(({id,name,icon:Icon})=><button type="button" key={id} aria-pressed={tab===id} onClick={()=>setTab(id)}><Icon size={16}/>{name}</button>)}
        </div>
        {(tab==='knowledge'||tab==='source') && !knowledge.data && <div className="empty-inline" role={knowledge.error?'alert':'status'}>
          {knowledge.error?.message??'正在读取内容…'}{knowledge.error && <button className="button secondary small" onClick={()=>void knowledge.refetch()}>重试读取</button>}
        </div>}
        {tab==='knowledge' && <RelatedLearning catalog={catalog} detail={detail}/>}
        {tab==='knowledge' && knowledge.data && <Markdown data={knowledge.data}/>}
        {tab==='source' && knowledge.data && <Source data={knowledge.data} event={frame}/>}
        {tab==='trace' && <TracePanel frame={frame} events={events} jump={jump}/>}
        {tab==='snapshots' && <SnapshotPanel run={!dirty&&!busy?run:null} algorithmId={detail.id} title={detail.title}/>}
        {tab==='compare' && <Compare key={`${seed}|${JSON.stringify(params)}`} detail={detail} params={params} seed={seed}/>}
      </section>
    </div>
  </div>;
}

function TracePanel({frame,events,jump}: {frame?:TraceEvent;events:TraceEvent[];jump:(value:number)=>void}) {
  if (!frame) return <p className="empty-inline">运行实验后查看计算事件。</p>;
  const start=Math.max(0,Math.min(frame.step-3,events.length-7));
  const state=Object.fromEntries(Object.entries(frame.state).filter(([key])=>key!=='views'));
  return <div className="trace-panel"><div className="event-list">{events.slice(start,start+7).map(event=>
    <button key={event.step} aria-pressed={event.step===frame.step} onClick={()=>jump(event.step)}><span className="mono">{event.step+1}</span>{event.phase}</button>)}</div>
    <div className="event-detail"><h3>{frame.phase}</h3><p>{frame.explanation}</p>
      <div className="mono">{frame.code_reference.file}:{frame.code_reference.line} · {frame.event_type}</div>
      <pre tabIndex={0}>{JSON.stringify(Object.keys(state).length?state:frame.state,null,2)}</pre></div></div>;
}

export default function Lab({catalog}: {catalog:Catalog}) {
  const id = useParams().id ?? '';
  const [search] = useSearchParams();
  const snapshotId = search.get('snapshot');
  const snapshot = useSnapshots(state=>state.items.find(item=>item.id===snapshotId && item.algorithmId===id));
  const query=useQuery({queryKey:['detail',id],queryFn:()=>api.detail(id)});
  return query.data ? <LabExperiment key={query.data.id+'|'+(snapshotId??'')} detail={query.data} catalog={catalog}
      snapshot={snapshot} missingSnapshot={Boolean(snapshotId&&!snapshot)}/>
    : <div className="container standalone" role={query.error?'alert':'status'}><h1>{query.error?'无法打开展品':'正在加载展品…'}</h1>
      {query.error && <><p>{query.error.message}</p><div className="record-actions"><button className="button secondary" onClick={()=>void query.refetch()}>重试加载</button><Link className="button secondary" to="/exhibits">返回算法目录</Link></div></>}</div>;
}
