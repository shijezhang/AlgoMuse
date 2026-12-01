import { Boxes, ChartNoAxesCombined, Layers3, Network, SlidersHorizontal, Workflow } from 'lucide-react';
import type { LucideIcon, LucideProps } from 'lucide-react';

const icons = new Map<string, LucideIcon>([
  ['boxes', Boxes],
  ['chart', ChartNoAxesCombined],
  ['network', Network],
  ['layers', Layers3],
  ['sliders', SlidersHorizontal],
  ['workflow', Workflow],
]);

export function GalleryIcon({name, ...props}: LucideProps & {name: string}) {
  const Icon = icons.get(name) ?? Boxes;
  return <Icon {...props}/>;
}
