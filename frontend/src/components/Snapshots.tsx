import { useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { Save, Trash2 } from 'lucide-react';
import { deleteSnapshot, saveSnapshot, snapshotUrl, useSnapshots } from '../engine/snapshots';
import type { ExperimentSnapshot } from '../engine/snapshots';
import type { Catalog, Run } from '../engine/types';
import { show } from '../visualizations/Views';

const dateFormat = new Intl.DateTimeFormat('zh-CN',{dateStyle:'medium',timeStyle:'short'});

function SnapshotList({items, titles}: {items:ExperimentSnapshot[];titles:Record<string,string>}) {
  const [error,setError] = useState('');
  function remove(id: string) {
    setError('');
    try { deleteSnapshot(id); }
    catch (failure) { setError((failure as Error).message); }
  }

  return <>
    {error && <p className="notice error" role="alert">{error}</p>}
    {!items.length && <p className="empty-inline">暂无实验快照。</p>}
    <ul className="snapshot-list">{items.map(item=><li key={item.id}>
      <div className="snapshot-header"><div>
        <h3>{item.name}</h3>
        <small>{titles[item.algorithmId] ?? item.algorithmId} · <time dateTime={item.createdAt}>{dateFormat.format(new Date(item.createdAt))}</time> · 种子 {item.seed}</small>
      </div><div className="record-actions">
        {titles[item.algorithmId] && <Link className="button secondary small" to={snapshotUrl(item)}>恢复实验</Link>}
        <button type="button" className="icon-button" aria-label={'删除快照 '+item.name} onClick={()=>remove(item.id)}><Trash2 size={16}/></button>
      </div></div>
      <details><summary>查看保存的配置与结果</summary>
        <p className="snapshot-version">数据版本 {item.version} · Trace 协议 {item.schemaVersion}</p>
        <dl className="snapshot-values">
          {[...Object.entries(item.metrics),...Object.entries(item.outcome)].map(([name,value])=><div key={name}><dt>{name}</dt><dd>{show(value)}</dd></div>)}
        </dl>
        <pre className="snapshot-config" tabIndex={0}>{JSON.stringify(item.params,null,2)}</pre>
      </details>
    </li>)}</ul>
  </>;
}

export function SnapshotPanel({run, algorithmId, title}: {run:Run|null;algorithmId:string;title:string}) {
  const id = useId();
  const [name,setName] = useState('');
  const [message,setMessage] = useState({text:'',error:false});
  const {items,error} = useSnapshots();

  return <div className="snapshot-panel">
    <form className="snapshot-form" onSubmit={event=>{
      event.preventDefault();
      if (!run) return;
      try { saveSnapshot(run,name); setName(''); setMessage({text:'快照已保存。',error:false}); }
      catch (failure) { setMessage({text:(failure as Error).message,error:true}); }
    }}>
      <label htmlFor={id}>实验名称</label>
      <input id={id} value={name} maxLength={80} placeholder="为当前实验命名" onChange={e=>setName(e.target.value)}/>
      <button className="button primary small" disabled={!run || !name.trim() || Boolean(error)}><Save size={16}/> 保存快照</button>
      {!run && <small>当前配置计算完成后可保存。</small>}
    </form>
    {message.text && <p className={message.error?'notice error':'snapshot-message'} role={message.error?'alert':'status'}>{message.text}</p>}
    {error && <p role="alert" className="notice error">{error}</p>}
    <SnapshotList items={items.filter(item=>item.algorithmId===algorithmId)} titles={{[algorithmId]:title}}/>
  </div>;
}

export function Experiments({catalog}: {catalog:Catalog}) {
  const {items,error} = useSnapshots();
  const titles = Object.fromEntries(catalog.exhibits.map(item=>[item.id,item.title]));
  return <div className="container directory">
    <section className="directory-intro"><span className="gallery-icon"><Save size={25}/></span><h1>实验快照</h1>
      <p>快照保存在当前浏览器。恢复时使用保存的输入、参数与种子重新计算。</p></section>
    {error && <p role="alert" className="notice error">{error}</p>}
    <SnapshotList items={items} titles={titles}/>
    <Link className="minor-link" to="/exhibits">浏览算法目录</Link>
  </div>;
}
