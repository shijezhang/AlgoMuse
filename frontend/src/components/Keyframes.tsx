import { useId, useMemo } from 'react';
import type { TraceEvent } from '../engine/types';

const markerTypes = new Set([
  'complete','termination','partition','sort_pass','centroid_update','module','policy_update','tool_call',
  'backprop','weight_update','attention_weights','prefill','decode','fit','normalization','rotation','filter','sample','training_checkpoint','memory_event','retrieval',
]);

export function Keyframes({events,step,disabled,jump}: {
  events:TraceEvent[]; step:number; disabled:boolean; jump:(step:number)=>void;
}) {
  const id=useId();
  const marked=useMemo(()=>events.filter(event=>markerTypes.has(event.event_type)),[events]);
  if (marked.length<2) return null;
  const value=marked.some(event=>event.step===step)?step:'';
  return <div className="keyframes">
    <div className="keyframe-track" aria-hidden="true">
      {marked.map(event=><i key={event.step} className={event.step===step?'current':''}
        style={{left:`${100*event.step/(events.length-1)}%`}}/>)}
    </div>
    <label htmlFor={id}>关键事件</label>
    <select id={id} value={value} disabled={disabled} onChange={event=>jump(Number(event.target.value))}>
      <option value="" disabled>跳转到计算步骤</option>
      {marked.map(event=><option key={event.step} value={event.step}>第 {event.step+1} 步 · {event.phase}</option>)}
    </select>
  </div>;
}
