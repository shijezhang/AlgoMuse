import { useEffect, useId, useRef, useState } from 'react';
import type { ChangeEvent, ReactNode } from 'react';
import { ChevronDown, ImagePlus, LocateFixed, Pencil, RotateCcw } from 'lucide-react';
import type { Detail, Parameter, Params, ParamValue } from '../engine/types';

function parsedGrid(value: string) {
  return value.trim().split('\n').map(row=>row.trim().split(/\s+/).flatMap(word=>/^[S#G.0-9]$/.test(word)?[word]:word.split('')));
}

function GridEditor({value,onChange,weighted}: {value:string;onChange:(value:string)=>void;weighted:boolean}) {
  const [tool,setTool] = useState('#');
  const [weight,setWeight] = useState('5');
  const cells = parsedGrid(value);
  const editable = cells.length > 1 && cells.every(row=>row.length===cells[0].length && row.length<=30);
  function edit(r:number,c:number) {
    const token=tool==='weight'?weight:tool;
    const next=cells.map((row,i)=>row.map((item,j)=>{
      if(i===r && j===c) return token;
      return (token==='S'||token==='G') && item===token ? '.' : item;
    }));
    onChange(next.map(row=>row.join('')).join('\n'));
  }
  return <details className="parameter-editor"><summary><LocateFixed size={15}/> 网格编辑器 <ChevronDown size={14}/></summary>
    <div className="grid-tools"><select aria-label="地图画笔" value={tool} onChange={e=>setTool(e.target.value)}>
      <option value="#">障碍</option><option value=".">空地</option><option value="S">起点</option><option value="G">终点</option>{weighted && <option value="weight">权重</option>}</select>
      {tool==='weight' && <input type="number" min="0" max="9" aria-label="地形权重" value={weight} onChange={e=>setWeight(String(Math.min(9,Math.max(0,Math.round(Number(e.target.value))))))}/>}</div>
    {editable ? <div className="grid-editor" style={{gridTemplateColumns:`repeat(${cells[0].length}, minmax(20px,1fr))`}}>
      {cells.flatMap((row,r)=>row.map((item,c)=><button type="button" key={`${r}-${c}`} aria-label={`地图第 ${r+1} 行第 ${c+1} 列 ${item}`}
        className={`tile tile-${({'#':'wall','S':'start','G':'goal'} as Record<string,string>)[item]??'empty'}`} onClick={()=>edit(r,c)}>{item==='.'?'·':item}</button>))}
    </div> : <small>输入规则网格后即可使用画笔。</small>}
  </details>;
}

function PointEditor({value,onChange,requireLabels}: {value:string;onChange:(value:string)=>void;requireLabels:boolean}) {
  const raw = value.trim().split(/[;\n]/).map(line=>line.trim()).filter(Boolean);
  const points = raw.map((line,index)=>({values:line.split(/[\s,]+/).map(Number),index})).filter(p=>p.values.length>=2 && p.values.every(Number.isFinite));
  const max = Math.max(5,...points.flatMap(p=>p.values.slice(0,2).map(Math.abs)));
  const [group,setGroup] = useState('0');
  const [mode,setMode] = useState<'add'|'move'|'remove'>('add');
  const [selected,setSelected] = useState<number|null>(null);
  const labeled = requireLabels || points.some(p=>p.values.length>=3);
  return <details className="parameter-editor"><summary><Pencil size={15}/> 散点编辑器 <ChevronDown size={14}/></summary>
    <div className="grid-tools">{([['add','添加'],['move','移动'],['remove','删除']] as const).map(([key,label])=>
      <button key={key} type="button" className="button secondary small" aria-pressed={mode===key}
        onClick={()=>{setMode(key);setSelected(null);}}>{label}</button>)}
      {labeled && mode==='add' && <select value={group} aria-label="数据类别" onChange={e=>setGroup(e.target.value)}><option value="0">类别 0</option><option value="1">类别 1</option></select>}</div>
    <svg viewBox="0 0 240 150" preserveAspectRatio="none" className="points-editor" role="img" aria-label="点击散点图编辑数据" onClick={e=>{
      if(mode==='remove' || (mode==='move' && selected===null)) return;
      const bounds = e.currentTarget.getBoundingClientRect();
      const x = (e.clientX-bounds.left)/bounds.width*2*max-max;
      const y = max-(e.clientY-bounds.top)/bounds.height*2*max;
      const coords = `${x.toFixed(2)} ${y.toFixed(2)}`;
      if (selected===null) onChange([...raw,coords+(labeled?' '+group:'')].join('\n'));
      else {
        const tail=raw[selected]?.split(/[\s,]+/).slice(2).join(' ');
        onChange(raw.map((line,i)=>i===selected?coords+(tail?' '+tail:''):line).join('\n'));
        setSelected(null);
      }
    }}>
      <path d="M0 75H240 M120 0V150" stroke="var(--border)"/>
      {points.map(({values:[x,y,label],index})=><circle key={index} cx={(x+max)/(2*max)*240} cy={(max-y)/(2*max)*150} r="6"
        fill={label===1?'var(--plot-2)':'var(--plot-1)'} stroke={selected===index?'var(--text)':undefined} strokeWidth={2}
        onClick={e=>{
          e.stopPropagation();
          if(mode==='remove') onChange(raw.filter((_,i)=>i!==index).join('\n'));
          if(mode==='move') setSelected(index);
        }}/>)}
    </svg>
    <small>{mode==='move'?(selected===null?'先选择一个已有点。':'再点击目标空白位置。'):'点击图中位置编辑，也可直接修改上方坐标。'}</small>
  </details>;
}

function ImageInput({onChange}: {onChange:(value:string)=>void}) {
  const [error,setError] = useState('');
  const id = useId();
  const sequence = useRef(0);
  const latestChange = useRef(onChange);
  useEffect(()=>{latestChange.current = onChange;},[onChange]);
  useEffect(()=>()=>{sequence.current+=1;},[]);
  async function load(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    event.target.value = '';
    const attempt = ++sequence.current;
    setError('');
    if (!['image/png','image/jpeg','image/webp','image/gif'].includes(file.type) || file.size > 8_000_000) {
      setError('请选择不超过 8 MB 的 PNG、JPEG、WebP 或 GIF。'); return;
    }
    try {
      const image = await createImageBitmap(file);
      const scale = 16 / Math.max(image.width,image.height);
      const output = document.createElement('canvas');
      output.width = Math.max(1,Math.round(image.width*scale));
      output.height = Math.max(1,Math.round(image.height*scale));
      const context = output.getContext('2d');
      try {
        if (sequence.current!==attempt) return;
        if (!context) throw new Error();
        context.drawImage(image,0,0,output.width,output.height);
      } finally {image.close();}
      const {data} = context.getImageData(0,0,output.width,output.height);
      const rows = Array.from({length:output.height},(_,row)=>Array.from({length:output.width},(_,col)=>{
        const i=(row*output.width+col)*4;
        return Number(((.2126*data[i]+.7152*data[i+1]+.0722*data[i+2])/255).toFixed(3));
      }).join(' '));
      latestChange.current(rows.join('\n'));
    } catch { if (sequence.current===attempt) setError('图像无法解码。'); }
  }
  return <div className="image-input"><label htmlFor={id} className="button secondary small"><ImagePlus size={15}/> 从本地图像读取</label><input id={id} type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e=>void load(e)}/>
    {error && <small role="alert">{error}</small>}</div>;
}

function Field({field,value,change}: {field:Parameter;value:ParamValue;change:(value:ParamValue)=>void}) {
  const id = useId();
  const help = id+'-help';
  const accessible = {id,'aria-describedby':help};
  let input: ReactNode;
  switch (field.kind) {
    case 'boolean': input=<input {...accessible} type="checkbox" checked={Boolean(value)} onChange={e=>change(e.target.checked)}/>; break;
    case 'select': input=<select {...accessible} value={String(value)} onChange={e=>change(e.target.value)}>{Object.entries(field.options).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select>; break;
    case 'integer':
    case 'number': input=<input {...accessible} type="number" value={String(value)} min={field.min??undefined} max={field.max??undefined}
      step={field.step??(field.kind==='integer'?1:'any')} onChange={e=>change(e.target.value===''?'':Number(e.target.value))}/>; break;
    case 'textarea':
    case 'grid':
    case 'points':
    case 'image': input=<textarea {...accessible} rows={field.kind==='grid'?5:3} value={String(value)} spellCheck={false} onChange={e=>change(e.target.value)}/>; break;
    default: input=<input {...accessible} type="text" value={String(value)} spellCheck={false} onChange={e=>change(e.target.value)}/>;
  }
  return <div className={`field field-${field.kind}`}>
    <label htmlFor={id}>{field.label}</label>{input}<small id={help}>{field.help}</small>
    {field.kind==='grid' && <GridEditor value={String(value)} onChange={change} weighted={field.options.weight!=='false'}/>}
    {field.kind==='points' && <PointEditor value={String(value)} onChange={change} requireLabels={field.options.labeled==='true'}/>}
    {field.kind==='image' && <ImageInput onChange={change}/>}
  </div>;
}

export function Parameters({detail,params,seed,setParam,setSeed,preset,reset}: {
  detail:Detail;params:Params;seed:number|string;setParam:(key:string,value:ParamValue)=>void;setSeed:(value:number|string)=>void;preset:(name:string)=>void;reset:()=>void;
}) {
  return <div className="parameter-panel">
    <div className="panel-header"><h2>实验参数</h2><button className="icon-button" aria-label="恢复默认参数" title="恢复默认参数" onClick={reset}><RotateCcw size={15}/></button></div>
    <div className="parameters">
      {!!Object.keys(detail.presets).length && <div className="field"><label htmlFor="preset">实验预设</label><select id="preset" value="" onChange={e=>preset(e.target.value)}><option value="" disabled>选择预设</option>
        {Object.keys(detail.presets).map(name=><option key={name}>{name}</option>)}</select></div>}
      {detail.params.map(field=><Field key={field.key} field={field} value={params[field.key]??field.default} change={value=>setParam(field.key,value)}/>)}
    </div>
    <div className="parameter-seed field"><label htmlFor="seed">随机种子</label><input id="seed" type="number" value={seed} min="0" max="4294967295" step="1"
        onChange={e=>setSeed(e.target.value===''?'':Number(e.target.value))}/><small>相同参数与种子可复现计算。</small></div>
  </div>;
}
