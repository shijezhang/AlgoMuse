import type { Exhibit, Gallery } from './types';

const normalize = (text: string) => text.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();

export function searchExhibits(items: Exhibit[], query: string, galleries: Gallery[] = []) {
  const normalized = normalize(query);
  if (!normalized) return items;
  const terms = normalized.split(' ');
  return items.flatMap(item=>{
    const gallery = galleries.find(g=>g.id===item.gallery);
    const names = [item.id,item.title,item.english].map(normalize);
    const keywords = normalize([item.description,...item.tags,gallery?.title,gallery?.english].join(' '));
    const all = names.join(' ') + ' ' + keywords;
    if (!terms.every(term=>all.includes(term))) return [];
    const rank = names.includes(normalized) ? 0 : names.some(name=>name.startsWith(normalized)) ? 1
      : terms.every(term=>names.some(name=>name.includes(term))) ? 2 : 3;
    return [{item,rank}];
  }).sort((a,b)=>a.rank-b.rank).map(result=>result.item);
}
