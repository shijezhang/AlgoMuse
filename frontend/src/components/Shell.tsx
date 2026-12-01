import { useEffect, useRef, useState } from 'react';
import type { KeyboardEvent, ReactNode } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Bookmark, Boxes, ChartNoAxesCombined, ChevronDown, Command, Layers3, Menu, Monitor, Moon, Network, Search, SlidersHorizontal, Sun, Workflow, X } from 'lucide-react';
import type { Catalog, Exhibit } from '../engine/types';
import { usePreferences } from '../engine/store';

export const galleryIcons = { boxes: Boxes, chart: ChartNoAxesCombined, network: Network, layers: Layers3, sliders: SlidersHorizontal, workflow: Workflow };

export function Mark() {
  return <svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">
    <rect width="36" height="36" rx="10" fill="currentColor"/>
    <path d="M18 6.8 28 12.5v11L18 29.2 8 23.5v-11L18 6.8Z M8 12.5l10 5.7 10-5.7M18 18.2v11M13 9.6l10 5.7" fill="none" stroke="var(--logo-ink)" strokeWidth="1.35" strokeLinejoin="round"/>
  </svg>;
}

function match(exhibit: Exhibit, catalog: Catalog, query: string) {
  const gallery = catalog.galleries.find(g => g.id === exhibit.gallery);
  const sample = [exhibit.id,exhibit.title,exhibit.english,exhibit.description,gallery?.title,gallery?.english,...exhibit.tags].join(' ').toLowerCase();
  return query.toLowerCase().trim().split(/\s+/).every(term=>sample.includes(term));
}

function Palette({catalog, onClose}: {catalog: Catalog; onClose: ()=>void}) {
  const [query,setQuery] = useState('');
  const [selected,setSelected] = useState(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const navigate = useNavigate();
  const results = catalog.exhibits.filter(item=>match(item,catalog,query)).slice(0,10);
  useEffect(()=>{
    const node = dialog.current;
    node?.showModal();
    return ()=>node?.close();
  },[]);
  const open = (id: string) => { onClose(); navigate('/exhibits/' + id); };
  const keys = (event: KeyboardEvent) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!results.length) return;
      const next = (selected + (event.key === 'ArrowDown' ? 1 : -1) + results.length) % results.length;
      setSelected(next);
      dialog.current?.querySelector(`#search-option-${next}`)?.scrollIntoView({block:'nearest'});
    }
    if (event.key === 'Enter' && results[selected]) { event.preventDefault(); open(results[selected].id); }
  };
  return <dialog className="palette" ref={dialog} aria-label="全局算法搜索" onCancel={onClose} onClick={event=>{if(event.target===event.currentTarget)onClose();}}>
    <div className="palette-body">
      <div className="palette-input"><Search size={20}/><input autoFocus aria-label="搜索算法" role="combobox" aria-controls="search-results" aria-expanded="true"
        aria-activedescendant={results.length?`search-option-${selected}`:undefined}
        placeholder="搜索算法、英文名称或关键词…" value={query} onChange={e=>{setQuery(e.target.value);setSelected(0);}} onKeyDown={keys}/>
        <button className="icon-button" aria-label="关闭搜索" onClick={onClose}><X size={18}/></button></div>
      <div id="search-results" className="palette-results" role="listbox" aria-label="搜索结果">
        {results.length ? results.map((item,i)=><button type="button" key={item.id} id={`search-option-${i}`} role="option"
          aria-selected={selected===i} tabIndex={-1} onMouseEnter={()=>setSelected(i)} onClick={()=>open(item.id)}>
          <span><strong>{item.title}</strong><small>{item.english}</small></span><span className="tag">{item.difficulty}</span></button>)
          : <p className="empty-inline">没有匹配的算法。试试其他关键词。</p>}
      </div>
      <div className="palette-help"><span><kbd>↑</kbd> <kbd>↓</kbd> 选择</span><span><kbd>Enter</kbd> 打开</span><span><kbd>Esc</kbd> 关闭</span></div>
    </div>
  </dialog>;
}

export function Shell({catalog,children}: {catalog: Catalog; children:ReactNode}) {
  const [search,setSearch] = useState(false);
  const [nav,setNav] = useState(false);
  const theme = usePreferences(s=>s.theme);
  const setTheme = usePreferences(s=>s.setTheme);
  const location = useLocation();
  const ThemeIcon = {dark:Moon,light:Sun,system:Monitor}[theme];
  useEffect(()=>{
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => { document.documentElement.dataset.theme = theme==='system' ? (media.matches?'dark':'light') : theme; };
    apply();
    media.addEventListener('change',apply);
    return ()=>media.removeEventListener('change',apply);
  },[theme]);
  useEffect(()=>{
    function open(event: globalThis.KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase()==='k') { event.preventDefault(); setSearch(v=>!v); }
    }
    window.addEventListener('keydown',open);
    return ()=>window.removeEventListener('keydown',open);
  },[]);
  useEffect(()=>{
    if (!location.hash) { window.scrollTo(0,0); return; }
    const frame = requestAnimationFrame(()=>document.getElementById(location.hash.slice(1))?.scrollIntoView());
    return ()=>cancelAnimationFrame(frame);
  },[location]);
  return <>
    <a className="skip-link" href="#main-content">跳至主要内容</a>
    <header className="topbar">
      <div className="topbar-inner">
        <Link className="brand" to="/" onClick={()=>setNav(false)}><Mark/><span>Algorithm <b>Museum</b></span></Link>
        <nav aria-label="主导航" className={nav?'top-nav open':'top-nav'}>
          <NavLink to="/" end onClick={()=>setNav(false)}>首页</NavLink>
          <Link to="/#galleries" onClick={()=>setNav(false)}>展馆</Link>
          <NavLink to="/exhibits" end onClick={()=>setNav(false)}>算法目录</NavLink>
          <NavLink to="/learning" onClick={()=>setNav(false)}>学习路径</NavLink>
          <NavLink to="/collection" onClick={()=>setNav(false)}><Bookmark size={15}/> 我的收藏</NavLink>
        </nav>
        <div className="header-actions">
          <button className="search-button" aria-label="搜索算法" onClick={()=>setSearch(true)}><Search size={16}/><span>搜索算法</span><kbd><Command size={11}/> K</kbd></button>
          <label className="theme-select icon-button" title="切换主题"><ThemeIcon size={17}/><select aria-label="界面主题" value={theme} onChange={e=>setTheme(e.target.value as typeof theme)}>
            <option value="dark">深色</option><option value="light">浅色</option><option value="system">跟随系统</option>
          </select></label>
          <button className="icon-button menu-toggle" onClick={()=>setNav(v=>!v)} aria-label="主导航菜单" aria-expanded={nav}>{nav?<X size={19}/>:<Menu size={19}/>}</button>
        </div>
      </div>
    </header>
    <main id="main-content" tabIndex={-1}>{children}</main>
    <footer className="footer"><div><Link to="/" className="brand"><Mark/><span>Algorithm Museum</span></Link><span>本地算法实验室</span></div><Link to="/exhibits">浏览算法目录</Link></footer>
    {search && <Palette catalog={catalog} onClose={()=>setSearch(false)}/>}
  </>;
}

export function Sidebar({catalog,current}: {catalog:Catalog;current:string}) {
  return <nav className="exhibit-nav" aria-label="展品导航">
    <Link className="minor-link" to="/exhibits">全部算法</Link>
    {catalog.galleries.map(gallery=>{
      const exhibits = catalog.exhibits.filter(item=>item.gallery===gallery.id);
      const Icon = galleryIcons[gallery.icon as keyof typeof galleryIcons] ?? Boxes;
      if (!exhibits.length) return null;
      return <details key={gallery.id} open={exhibits.some(item=>item.id===current) || undefined}>
        <summary className={`accent-${gallery.accent}`}><Icon size={16}/><span>{gallery.title}</span><ChevronDown size={14} className="summary-chevron"/></summary>
        <div>{exhibits.map(item=><NavLink key={item.id} to={'/exhibits/'+item.id}>{item.title}</NavLink>)}</div>
      </details>;
    })}
  </nav>;
}
