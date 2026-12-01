import { ChevronDown } from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';
import type { Catalog } from '../engine/types';
import { GalleryIcon } from './GalleryIcon';

export function ExhibitNavigation({catalog, current}: {catalog: Catalog; current: string}) {
  return <nav className="exhibit-nav" aria-label="展品导航">
    <Link className="minor-link" to="/exhibits">全部算法</Link>
    {catalog.galleries.map(gallery => {
      const exhibits = catalog.exhibits.filter(item => item.gallery === gallery.id);
      if (!exhibits.length) return null;
      return <details key={gallery.id} open={exhibits.some(item => item.id === current) || undefined}>
        <summary className={`accent-${gallery.accent}`}>
          <GalleryIcon name={gallery.icon} size={16}/><span>{gallery.title}</span><ChevronDown size={14} className="summary-chevron"/>
        </summary>
        <div>{exhibits.map(item => <NavLink key={item.id} to={'/exhibits/' + item.id}>{item.title}</NavLink>)}</div>
      </details>;
    })}
  </nav>;
}
