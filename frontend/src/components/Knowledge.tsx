import { memo, useEffect, useMemo, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import hljs from 'highlight.js/lib/core';
import python from 'highlight.js/lib/languages/python';
import { Copy } from 'lucide-react';
import type { Knowledge as KnowledgeData, TraceEvent } from '../engine/types';
import 'katex/dist/katex.min.css';

hljs.registerLanguage('python',python);

export const Markdown = memo(function Markdown({data}: {data:KnowledgeData}) {
  return <div className="markdown">
    <ReactMarkdown remarkPlugins={[remarkGfm,remarkMath]} rehypePlugins={[rehypeKatex]}
      components={{h1:({children})=><h2>{children}</h2>, table:({children})=><div className="data-scroll"><table>{children}</table></div>, a:({children,...props})=><a {...props} target="_blank" rel="noreferrer">{children}</a>}}>
      {data.markdown}
    </ReactMarkdown>
  </div>;
});

export function Source({data,event}: {data:KnowledgeData;event?:TraceEvent}) {
  const [copied,setCopied] = useState('');
  const active = event?.code_reference.file===data.source.file ? event.code_reference.line : undefined;
  const highlighted = useRef<HTMLDivElement>(null);
  const code = useRef<HTMLDivElement>(null);
  const lines = useMemo(()=>data.source.text.split('\n').map(line=>hljs.highlight(line,{language:'python'}).value || '&nbsp;'),[data.source.text]);
  useEffect(()=>{
    const row=highlighted.current, parent=code.current;
    if (row && parent) parent.scrollTop = row.offsetTop - 80;
  },[active]);
  async function copy() {
    try {await navigator.clipboard.writeText(data.source.text);setCopied('已复制');}
    catch {setCopied('无法访问剪贴板，请选中代码复制');}
  }
  return <div className="source-box">
    <div className="source-head"><span className="mono">{data.source.file}{active ? ` · 第 ${active} 行`:''}</span><button className="button secondary small" onClick={()=>void copy()}><Copy size={14}/> {copied||'复制 Python'}</button></div>
    <div className="source-code" ref={code} tabIndex={0} aria-label="Python 实验源码">
      {lines.map((line,i)=><div key={i} ref={i+1===active?highlighted:null} className={i+1===active?'source-line active-code':'source-line'}>
        <span aria-hidden="true">{i+1}</span><code dangerouslySetInnerHTML={{__html:line}}/></div>)}
    </div>
  </div>;
}
