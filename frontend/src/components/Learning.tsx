import { useId } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ChevronRight, Route } from 'lucide-react';
import { usePreferences } from '../engine/store';
import type { Catalog, Detail, Exhibit, LearningPath, Relationships } from '../engine/types';

const descriptions: [keyof Relationships,string][] = [
  ['prerequisites','前置知识'], ['next_steps','后续进阶'], ['comparisons','同类对比'], ['applications','相关应用技术'],
];

export function RelatedLearning({catalog,detail}: {catalog:Catalog;detail:Detail}) {
  const exhibits = new Map(catalog.exhibits.map(item=>[item.id,item]));
  const routes = catalog.learning_paths?.filter(path=>path.steps.includes(detail.id)) ?? [];
  if (!detail.relationships && !routes.length) return null;
  return <details className="related-learning">
    <summary><Route size={17}/> 相关算法与学习顺序</summary>
    <div className="related-body">
      <dl>{descriptions.map(([type,label])=>{
        const links = detail.relationships?.[type].flatMap(id=>exhibits.get(id)??[]);
        return Boolean(links?.length) && <div key={type}><dt>{label}</dt><dd>{links?.map(item=><Link key={item.id} to={'/exhibits/'+item.id}>{item.title}</Link>)}</dd></div>;
      })}</dl>
      {!!routes.length && <div className="related-routes"><h3>推荐学习顺序</h3>{routes.map(path=>{
        const index=path.steps.indexOf(detail.id);
        const previous=exhibits.get(path.steps[index-1]);
        const next=exhibits.get(path.steps[index+1]);
        return <div className="related-route" key={path.id}>
          <Link className="minor-link" to={'/learning#'+path.id}>{path.title}</Link>
          <p>{previous && <><Link to={'/exhibits/'+previous.id}>{previous.title}</Link><ChevronRight size={14}/></>}
            <span aria-current="step">{detail.title}</span>
            {next && <><ChevronRight size={14}/><Link to={'/exhibits/'+next.id}>{next.title}</Link></>}</p>
        </div>;
      })}</div>}
    </div>
  </details>;
}

function PathCard({path,exhibits}: {path:LearningPath;exhibits:Map<string,Exhibit>}) {
  const progressId=useId();
  const learned=usePreferences(state=>state.learned);
  const toggle=usePreferences(state=>state.toggleLearned);
  const steps=path.steps.flatMap(id=>exhibits.get(id)??[]);
  const completed=steps.filter(item=>learned.includes(item.id)).length;
  return <section id={path.id} className="learning-card" aria-label={path.title}>
    <div className="learning-heading"><h2>{path.title}</h2><p>{path.description}</p>
      <label htmlFor={progressId}>已学 {completed} / {steps.length}</label>
      <progress id={progressId} value={completed} max={Math.max(1,steps.length)}/></div>
    <ol>{steps.map(item=><li key={item.id}>
      <Link to={'/exhibits/'+item.id}>{item.title}</Link>
      <label><input type="checkbox" checked={learned.includes(item.id)} aria-label={'标记已学 '+item.title} onChange={()=>toggle(item.id)}/> 已学</label>
    </li>)}</ol>
  </section>;
}

export function LearningPaths({catalog}: {catalog:Catalog}) {
  const exhibits=new Map(catalog.exhibits.map(item=>[item.id,item]));
  const paths=catalog.learning_paths??[];
  return <div className="container directory">
    <section className="directory-intro"><span className="gallery-icon"><BookOpen size={25}/></span><h1>学习路径</h1>
      <p>按顺序探索展品，或从任意一节开始。学习进度保存在此浏览器。</p></section>
    <div className="learning-paths">{paths.map(path=><PathCard key={path.id} path={path} exhibits={exhibits}/>)}</div>
    {!paths.length && <p className="empty-inline">暂无可用学习路径。 <Link to="/exhibits">浏览算法目录</Link></p>}
  </div>;
}
