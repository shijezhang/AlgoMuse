import { useId, useLayoutEffect, useRef, useState } from 'react';
import type { ChangeEvent, ReactNode } from 'react';
import { ChevronDown, ImagePlus, LocateFixed, Pencil, RotateCcw } from 'lucide-react';
import { experimentSeed } from '../engine/openapi.generated';
import type { Detail, Parameter, Params, ParamValue } from '../engine/types';

function GridEditor({value,onChange}: {value:string;onChange:(value:string)=>void}) {
  const [tool,setTool] = useState('#');
  const [weight,setWeight] = useState('5');
  const cells = value.split(/\r?\n/).map(row => [...row.replace(/\s/g, '')]).filter(row => row.length > 0);
  const editable = cells.length > 0 && cells.every(row => row.length === cells[0].length && row.length <= 30);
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
      <option value="#">障碍</option><option value=".">空地</option><option value="S">起点</option><option value="G">终点</option><option value="weight">权重</option></select>
      {tool==='weight' && <input type="number" min="0" max="9" aria-label="地形权重" value={weight} onChange={e=>setWeight(String(Math.min(9,Math.max(0,Math.round(Number(e.target.value))))))}/>}</div>
    {editable ? <div className="grid-editor" style={{gridTemplateColumns:`repeat(${cells[0].length}, minmax(20px,1fr))`}}>
      {cells.flatMap((row,r)=>row.map((item,c)=><button type="button" key={`${r}-${c}`} aria-label={`地图第 ${r+1} 行第 ${c+1} 列 ${item}`}
        className={`tile tile-${({'#':'wall','S':'start','G':'goal'} as Record<string,string>)[item]??'empty'}`} onClick={()=>edit(r,c)}>{item==='.'?'·':item}</button>))}
    </div> : <small>输入规则网格后即可使用画笔。</small>}
  </details>;
}

function PointEditor({value,onChange}: {value:string;onChange:(value:string)=>void}) {
  const raw = value.trim().split(/[;\n]/).map(line=>line.trim()).filter(Boolean);
  const points = raw.map((line, index) => ({values: line.split(/[\s,，]+/).filter(Boolean).map(Number), index}))
    .filter(point => point.values.length >= 2 && point.values.every(Number.isFinite));
  const max = Math.max(5,...points.flatMap(p=>p.values.slice(0,2).map(Math.abs)));
  const [group,setGroup] = useState('0');
  const [remove,setRemove] = useState(false);
  const labeled = points.some(p=>p.values.length>=3);
  return <details className="parameter-editor"><summary><Pencil size={15}/> 散点编辑器 <ChevronDown size={14}/></summary>
    <div className="grid-tools"><button type="button" className="button secondary small" aria-pressed={!remove} onClick={()=>setRemove(false)}>添加</button><button type="button" className="button secondary small" aria-pressed={remove} onClick={()=>setRemove(true)}>删除</button>
      {labeled && <select value={group} aria-label="数据类别" onChange={e=>setGroup(e.target.value)}><option value="0">类别 0</option><option value="1">类别 1</option></select>}</div>
    <svg viewBox="0 0 240 150" className="points-editor" role="img" aria-label="点击散点图编辑数据" onClick={e=>{
      if(remove) return;
      const bounds = e.currentTarget.getBoundingClientRect();
      const x = (e.clientX-bounds.left)/bounds.width*2*max-max;
      const y = max-(e.clientY-bounds.top)/bounds.height*2*max;
      onChange([...raw,`${x.toFixed(2)} ${y.toFixed(2)}${labeled?' '+group:''}`].join('\n'));
    }}>
      <path d="M0 75H240 M120 0V150" stroke="var(--border)"/>
      {points.map(({values:[x,y,label],index})=><circle key={index} cx={(x+max)/(2*max)*240} cy={(max-y)/(2*max)*150} r="6"
        fill={label===1?'var(--highlight)':'var(--accent)'} onClick={e=>{if(remove){e.stopPropagation();onChange(raw.filter((_,i)=>i!==index).join('\n'));}}}/>)}
    </svg>
    <small>点击空白位置添加，或在删除模式点击已有点。也可直接编辑上方坐标。</small>
  </details>;
}

function ImageInput({value, onChange}: {value: string; onChange: (value: string) => void}) {
  const [error,setError] = useState('');
  const id = useId();
  const selection = useRef(0);

  // Replacing the matrix in the parameter editor invalidates a decode of its previous value.
  useLayoutEffect(() => () => { selection.current += 1; }, [value]);

  async function load(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    const current = ++selection.current;
    event.target.value = '';
    setError('');
    if (!['image/png','image/jpeg','image/webp','image/gif'].includes(file.type) || file.size > 8_000_000) {
      setError('请选择不超过 8 MB 的 PNG、JPEG、WebP 或 GIF。'); return;
    }
    let image: ImageBitmap | undefined;
    try {
      image = await createImageBitmap(file);
      if (selection.current !== current) return;
      const scale = 16 / Math.max(image.width,image.height);
      const output = document.createElement('canvas');
      output.width = Math.max(1,Math.round(image.width*scale));
      output.height = Math.max(1,Math.round(image.height*scale));
      const context = output.getContext('2d');
      if (!context) throw new Error();
      context.drawImage(image,0,0,output.width,output.height);
      const {data} = context.getImageData(0,0,output.width,output.height);
      const rows = Array.from({length:output.height},(_,row)=>Array.from({length:output.width},(_,col)=>{
        const i=(row*output.width+col)*4;
        return Number(((.2126*data[i]+.7152*data[i+1]+.0722*data[i+2])/255).toFixed(3));
      }).join(' '));
      onChange(rows.join('\n'));
    } catch {
      if (selection.current === current) setError('图像无法解码。');
    } finally {
      image?.close();
    }
  }
  return <div className="image-input"><label htmlFor={id} className="button secondary small"><ImagePlus size={15}/> 从本地图像读取</label><input id={id} type="file" accept="image/png,image/jpeg,image/webp,image/gif" onChange={e=>void load(e)}/>
    {error && <small role="alert">{error}</small>}</div>;
}

function Field({field,value,change,replacement}: {field:Parameter;value:ParamValue;change:(value:ParamValue)=>void;replacement:number}) {
  const id = useId();
  let input: ReactNode;
  switch (field.kind) {
    case 'boolean': input=<input id={id} type="checkbox" checked={Boolean(value)} onChange={e=>change(e.target.checked)}/>; break;
    case 'select': input=<select id={id} value={String(value)} onChange={e=>change(e.target.value)}>{Object.entries(field.options).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select>; break;
    case 'integer':
    case 'number': input=<input id={id} type="number" value={String(value)} min={field.min??undefined} max={field.max??undefined}
      step={field.step??(field.kind==='integer'?1:'any')} onChange={e=>change(e.target.value===''?'':Number(e.target.value))}/>; break;
    case 'textarea':
    case 'grid':
    case 'points':
    case 'image': input=<textarea id={id} rows={field.kind==='grid'?5:3} value={String(value)} spellCheck={false} onChange={e=>change(e.target.value)}/>; break;
    case 'text': input=<input id={id} type="text" value={String(value)} spellCheck={false} onChange={e=>change(e.target.value)}/>; break;
    default: {
      const unsupported: never = field.kind;
      throw new Error(`未知参数类型 ${unsupported}。`);
    }
  }
  return <div className={`field field-${field.kind}`}>
    <label htmlFor={id}>{field.label}</label>{input}<small>{field.help}</small>
    {field.kind==='grid' && <GridEditor value={String(value)} onChange={change}/>}
    {field.kind==='points' && <PointEditor value={String(value)} onChange={change}/>}
    {field.kind==='image' && <ImageInput key={replacement} value={String(value)} onChange={change}/>}
  </div>;
}

export function Parameters({detail,params,seed,setParam,setSeed,preset,reset,replacement}: {
  detail:Detail;params:Params;seed:number|string;setParam:(key:string,value:ParamValue)=>void;setSeed:(value:number|string)=>void;preset:(name:string)=>void;reset:()=>void;replacement:number;
}) {
  return <div className="parameter-panel">
    <div className="panel-header"><h2>实验参数</h2><button className="icon-button" aria-label="恢复默认参数" title="恢复默认参数" onClick={reset}><RotateCcw size={15}/></button></div>
    <div className="parameters">
      {!!Object.keys(detail.presets).length && <div className="field"><label htmlFor="preset">实验预设</label><select id="preset" value="" onChange={e=>preset(e.target.value)}><option value="" disabled>选择预设</option>
        {Object.keys(detail.presets).map(name=><option key={name}>{name}</option>)}</select></div>}
      {detail.params.map(field=><Field key={field.key} field={field} value={params[field.key]??field.default} change={value=>setParam(field.key,value)} replacement={replacement}/>)}
      <div className="field"><label htmlFor="seed">随机种子</label><input id="seed" type="number" value={seed} min={experimentSeed.min} max={experimentSeed.max} step="1"
        onChange={e=>setSeed(e.target.value===''?'':Number(e.target.value))}/><small>相同参数与种子可复现计算。</small></div>
    </div>
  </div>;
}
