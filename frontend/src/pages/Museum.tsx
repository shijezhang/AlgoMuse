import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { ArrowDown, Bookmark, Boxes, ChevronRight, Clock3, FlaskConical, LibraryBig, Play, Search, SquareTerminal } from 'lucide-react';
import { galleryIcons } from '../components/Shell';
import { api } from '../engine/api';
import { searchExhibits } from '../engine/search';
import { usePreferences } from '../engine/store';
import type { Exhibit, Catalog, Gallery, View } from '../engine/types';
import { Visualization } from '../visualizations/Views';

export function usePreviews() {
  return useQuery({queryKey:['previews'], queryFn:api.previews, staleTime:Infinity});
}

function ExhibitCard({item,visual,accent}: {item: Exhibit;visual?: View;accent?: string}) {
  const favorite = usePreferences(s=>s.favorites.includes(item.id));
  const toggle = usePreferences(s=>s.toggleFavorite);
  return <article className={`exhibit-card accent-${accent ?? 'purple'}`}>
    <Link to={'/exhibits/'+item.id} className="card-visual" aria-label={'打开 '+item.title} tabIndex={-1}>
      {visual ? <Visualization data={visual} compact/> : <FlaskConical size={32} aria-hidden="true"/>}
    </Link>
    <div className="card-content">
      <div className="card-kicker"><span className="level">{item.difficulty}</span><button className={`icon-button bookmark ${favorite?'bookmarked':''}`} aria-label={favorite?'取消收藏 '+item.title:'收藏 '+item.title} aria-pressed={favorite} onClick={()=>toggle(item.id)}><Bookmark size={17}/></button></div>
      <h3><Link to={'/exhibits/'+item.id}>{item.title}</Link></h3>
      <div className="english">{item.english}</div><p>{item.description}</p>
      <div className="tag-list">{item.tags.slice(0,3).map(tag=><span className="tag" key={tag}>{tag}</span>)}</div>
    </div>
  </article>;
}

function ExhibitCards({catalog,items,previews}: {catalog:Catalog;items:Exhibit[];previews?:Record<string,View[]>}) {
  return <div className="exhibit-cards">{items.map(item=><ExhibitCard key={item.id} item={item} visual={previews?.[item.id]?.[0]} accent={catalog.galleries.find(g=>g.id===item.gallery)?.accent}/>)}</div>;
}

function GalleryCard({gallery,count}: {gallery: Gallery;count: number}) {
  const Icon = galleryIcons[gallery.icon as keyof typeof galleryIcons] ?? Boxes;
  return <Link to={'/galleries/'+gallery.id} className={`gallery-card accent-${gallery.accent}`}>
    <div className="gallery-card-top"><span className="gallery-icon"><Icon size={22} strokeWidth={1.6}/></span><span className="tag">{count} 个展品</span></div>
    <h3>{gallery.title}<ChevronRight size={17} className="gallery-chevron"/></h3>
    <p className="english">{gallery.english}</p><p>{gallery.description}</p>
  </Link>;
}

export function Home({catalog}: {catalog:Catalog}) {
  const previewQuery = usePreviews();
  const previews = previewQuery.data;
  const recent = usePreferences(s=>s.recent);
  const favorites = usePreferences(s=>s.favorites);
  const sort = previews?.sorting?.[0];
  const featured = ['sorting','gradient-descent','self-attention'].flatMap(id=>catalog.exhibits.filter(item=>item.id===id));
  const recentItems = recent.flatMap(id=>catalog.exhibits.filter(item=>item.id===id)).slice(0,4);
  return <div className="home container">
    <section className="hero">
      <div className="hero-copy">
        <div className="hero-kicker"><span/> 算法博物馆</div>
        <h1>Algorithm<br/><em>Museum</em></h1>
        <p>调整参数，观察真实计算。<br/>从经典算法到大模型，在实验中理解每一步。</p>
        <div className="hero-actions"><Link className="button primary" to="/#galleries">探索展馆 <ArrowDown size={16}/></Link><Link className="button secondary" to="/exhibits/sorting"><Play size={16}/> 打开排序实验</Link></div>
        <div className="hero-meta"><span><LibraryBig size={15}/> {catalog.galleries.length} 大展馆</span><span><FlaskConical size={15}/> {catalog.exhibits.length} 个交互实验</span><span><SquareTerminal size={15}/> 本地 CPU 运行</span></div>
      </div>
      <Link to="/exhibits/sorting" className="hero-figure" aria-label="打开快速排序实验">
        <div className="figure-toolbar"><span><span className="figure-status"/> 排序算法对比</span><span className="mono">QUICKSORT</span></div>
        <div className="figure-plot">{sort ? <Visualization data={sort} compact/> : <div className="figure-loading">{previewQuery.error?'暂时无法读取排序预览':'正在读取排序预览…'}</div>}</div>
        <div className="figure-footer"><span>默认实验 · 真实计算快照</span><span className="mono">SEED 42</span></div>
      </Link>
    </section>
    <section id="galleries" className="home-section">
      <div className="section-head"><div><h2>探索展馆</h2><p>按领域建立知识体系，或从一个感兴趣的实验开始。</p></div><Link to="/exhibits" className="minor-link">全部算法 <ChevronRight size={17}/></Link></div>
      <div className="gallery-cards">{catalog.galleries.map(g=><GalleryCard key={g.id} gallery={g} count={catalog.exhibits.filter(item=>item.gallery===g.id).length}/>)}</div>
    </section>
    <section className="home-section" id="featured">
      <div className="section-head"><div><h2>精选实验</h2><p>通过排序动作、优化轨迹和注意力权重进入算法内部。</p></div></div>
      <ExhibitCards catalog={catalog} items={featured} previews={previews}/>
    </section>
    <section className="home-section records">
      <div className="section-head"><div><h2>学习记录</h2><p>最近访问和收藏保存在此浏览器。</p></div><div className="record-actions"><Link className="minor-link" to="/learning">学习路径</Link><Link className="minor-link" to="/experiments">实验快照</Link><Link className="minor-link" to="/collection"><Bookmark size={17}/> 我的收藏 <span className="tag">{favorites.length}</span></Link></div></div>
      {recentItems.length ? <div className="recent-list">{recentItems.map(item=><Link key={item.id} to={'/exhibits/'+item.id}><Clock3 size={16}/>{item.title}<ChevronRight size={16}/></Link>)}</div> : <p className="empty-inline">访问展品后，可从这里继续学习。</p>}
    </section>
  </div>;
}

export function Directory({catalog,gallery}: {catalog:Catalog;gallery?:Gallery}) {
  const [difficulty,setDifficulty] = useState('');
  const [tag,setTag] = useState('');
  const [filter,setFilter] = useState('');
  const previews = usePreviews().data;
  const items = catalog.exhibits.filter(item=>!gallery || item.gallery===gallery.id);
  const Icon = gallery ? galleryIcons[gallery.icon as keyof typeof galleryIcons] ?? Boxes : LibraryBig;
  const filtered = items.filter(item=>(!difficulty || item.difficulty===difficulty) && (!tag || item.tags.includes(tag)));
  const visible = searchExhibits(filtered,filter);
  return <div className={`container directory accent-${gallery?.accent ?? 'purple'}`}>
    <div className="breadcrumbs"><Link to="/">首页</Link><ChevronRight size={14}/>{gallery ? <><Link to="/#galleries">展馆</Link><ChevronRight size={14}/><span>{gallery.title}</span></> : <span>算法目录</span>}</div>
    <section className="directory-intro"><span className="gallery-icon"><Icon size={28}/></span><h1>{gallery?.title ?? '算法目录'}</h1>
      {gallery && <span className="english">{gallery.english}</span>}
      <p>{gallery?.description ?? '按名称、难度和技术标签查找实验。'}</p></section>
    <nav className="gallery-switcher" aria-label="切换展馆">
      <NavLink to="/exhibits" end>全部展品</NavLink>
      {catalog.galleries.map(entry=><NavLink key={entry.id} to={'/galleries/'+entry.id}>{entry.title}</NavLink>)}
    </nav>
    {gallery && items.length>0 && <section className="roadmap"><h2>推荐学习顺序</h2><ol>{gallery.roadmap.flatMap(id=>items.filter(item=>item.id===id)).map(item=><li key={item.id}><Link to={'/exhibits/'+item.id}>{item.title}</Link></li>)}</ol></section>}
    <div className="filters">
      <label className="filter-search"><Search size={17}/><input aria-label="筛选算法" placeholder="筛选算法…" value={filter} onChange={e=>setFilter(e.target.value)}/></label>
      <select aria-label="筛选难度" value={difficulty} onChange={e=>setDifficulty(e.target.value)}><option value="">全部难度</option>{[...new Set(items.map(item=>item.difficulty))].map(item=><option key={item}>{item}</option>)}</select>
      <select aria-label="筛选技术标签" value={tag} onChange={e=>setTag(e.target.value)}><option value="">全部标签</option>{[...new Set(items.flatMap(item=>item.tags))].sort().map(item=><option key={item}>{item}</option>)}</select>
      <span className="filter-count">{visible.length} 个展品</span>
    </div>
    {visible.length ? <ExhibitCards catalog={catalog} items={visible} previews={previews}/> : <p className="empty-inline">{items.length ? '没有符合筛选条件的展品。' : '此展馆暂时没有可用展品。'}</p>}
  </div>;
}

export function Collection({catalog}: {catalog: Catalog}) {
  const favorites = usePreferences(s=>s.favorites);
  const previews = usePreviews().data;
  return <div className="container directory"><div className="breadcrumbs"><Link to="/">首页</Link><ChevronRight size={14}/>我的收藏</div>
    <section className="directory-intro"><span className="gallery-icon"><Bookmark size={25}/></span><h1>我的收藏</h1><p>在任意展品上点击收藏图标，即可在这里找到它。</p></section>
    {favorites.length ? <ExhibitCards catalog={catalog} items={catalog.exhibits.filter(item=>favorites.includes(item.id))} previews={previews}/>
      : <div className="empty-inline">还没有收藏。 <Link className="minor-link" to="/exhibits">浏览算法目录</Link></div>}
  </div>;
}
