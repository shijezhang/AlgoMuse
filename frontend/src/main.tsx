import { lazy, Suspense } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Link, Route, Routes, useParams } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { Shell } from './components/Shell';
import { LearningPaths } from './components/Learning';
import { api } from './engine/api';
import type { Catalog } from './engine/types';
import { Collection, Directory, Home } from './pages/Museum';
import './styles.css';

const Experiments = lazy(()=>import('./components/Snapshots').then(module=>({default:module.Experiments})));
const Lab = lazy(()=>import('./pages/Lab'));
const client = new QueryClient({defaultOptions:{queries:{staleTime:300_000,retry:1,refetchOnWindowFocus:false}}});

function NotFound() {
  return <div className="container standalone"><h1>没有找到此页面</h1><Link className="button secondary" to="/exhibits">浏览算法目录</Link></div>;
}

function GalleryRoute({catalog}: {catalog:Catalog}) {
  const {id} = useParams();
  const gallery = catalog.galleries.find(item=>item.id===id);
  return gallery ? <Directory key={gallery.id} catalog={catalog} gallery={gallery}/> : <NotFound/>;
}

function App() {
  const query = useQuery({queryKey:['catalog'],queryFn:api.catalog});
  if (!query.data) return <div className="container standalone" role={query.error?'alert':'status'}>
    <h1>Algorithm Museum</h1><p>{query.error?.message ?? '正在加载算法目录…'}</p>
    {query.error && <button className="button secondary" onClick={()=>void query.refetch()}>重新连接</button>}
  </div>;
  const catalog = query.data;
  return <Shell catalog={catalog}><Suspense fallback={<div className="container standalone" role="status">正在打开实验室…</div>}><Routes>
    <Route path="/" element={<Home catalog={catalog}/>}/>
    <Route path="/galleries/:id" element={<GalleryRoute catalog={catalog}/>}/>
    <Route path="/exhibits" element={<Directory catalog={catalog}/>}/>
    <Route path="/exhibits/:id" element={<Lab catalog={catalog}/>}/>
    <Route path="/learning" element={<LearningPaths catalog={catalog}/>}/>
    <Route path="/experiments" element={<Experiments catalog={catalog}/>}/>
    <Route path="/collection" element={<Collection catalog={catalog}/>}/>
    <Route path="*" element={<NotFound/>}/>
  </Routes></Suspense></Shell>;
}

createRoot(document.getElementById('root')!).render(<QueryClientProvider client={client}><BrowserRouter><App/></BrowserRouter></QueryClientProvider>);
