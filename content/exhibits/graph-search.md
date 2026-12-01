## 核心思想

把每个可通行格子视为节点，相邻格子之间连边。每一步只能上下左右移动，进入格子时支付其地形权重，起点费用为零。S 与 G 按普通地面处理。路径规划、迷宫求解和交通路线模型都能用类似方法表达。建议先熟悉队列、栈和优先队列。

BFS 使用队列，从起点按深度逐层搜索，在无权图上得到最少边数路径。DFS 使用栈深入分支，适合连通性探索。Dijkstra 从候选中取累计代价最小的顶点，适用于非负边权。A* 还将估计到终点的代价加入优先级，估计可靠时可减少扩展次数。

## 数学与复杂度

Dijkstra 和 A* 都使用松弛步骤尝试改善已知路线。

$$
g(v)\gets \min\{g(v),\,g(u)+w(u,v)\}.
$$

Dijkstra 以 $g(v)$ 为优先级。A* 使用 $f(v)=g(v)+h(v)$。本实验采用 $h(v)=w_{\min}\cdot(|v_r-G_r|+|v_c-G_c|)$。一步最多缩短一个曼哈顿距离，所以任意边都满足 $h(u)\leq w(u,v)+h(v)$。一致启发式使得从堆中正式取出一个节点时，它的累计代价已最优。地图含零代价格子时，该启发式变成零。

BFS 与 DFS 基于邻接关系的时间为 $O(V+E)$、额外空间为 $O(V)$。本实验的二叉堆搜索允许同一节点的旧条目留在堆中，跳过过期条目。堆操作的最坏时间为 $O((V+E)\log(V+E))$，额外空间为 $O(V+E)$。四邻接网格中 $E=O(V)$。画布快照有独立容量上限。

## 实验建议

在同一张地图上比较 BFS 和 Dijkstra。BFS 找到的捷径可能经过昂贵的格子，路径步数较小但地形代价更高。再比较 Dijkstra 与 A*，观察两者地形代价一致时各访问了多少节点。访问顺序及同代价路线可能因平局规则而变化。

## 参考资料

- [MIT 6.006 最短路径课程讲义](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2008/pages/lecture-notes/)
- [Hart、Nilsson 与 Raphael，A Formal Basis for the Heuristic Determination of Minimum Cost Paths](https://ai.stanford.edu/~nilsson/OnlinePubs-Nils/PublishedPapers/astar.pdf)
