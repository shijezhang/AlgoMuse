## 问题与直觉

RAG 先找资料，再把相关资料传给生成器。例如，问「KV Cache 复用什么张量？」时，可以先从本地文本中挑出包含对应词项的片段，将它们和问题一起放入 Prompt。此实验的前置知识是词频、向量和点积。语料是项目内固定的六篇简短教学文本，覆盖优化、聚类、注意力、缓存、检索和 Agent。

实际应用包括文档问答、内部知识检索和可引用的搜索摘要。效果受语料覆盖、分块、检索排序和生成器使用证据的方式共同影响。实验把这几处中间结果都展示出来，方便对照。

## 切块、词项与索引

片段按字符切分，最大长度为 Chunk Size。同一篇文档中，相邻片段以 Chunk Overlap 个字符重叠。重叠可减轻固定切分造成的信息遗失，也会重复召回一段语义相近的文本。

语料与问题使用相同规则。先做 NFKC 规范化和英文小写化。连续 ASCII 字母数字视为一项，连续汉字串提取每个字和相邻两字。索引以**片段**计文档频次，正文里没有出现的词项权重为零。TF-IDF 采用稀疏词法表示，无法学习同义词的语义相似度。BM25 以匹配词项计分，为词频和片段长度加入修正。

## 两种检索方式

令 $N$ 为总片段数，$\operatorname{df}(t)$ 为包含词项 $t$ 的片段数。TF-IDF 对片段与查询均使用原始计数 $\operatorname{tf}(t,x)$ 和相同的平滑逆文档频次：

$$
v_x(t)=\operatorname{tf}(t,x)\left(\log\frac{1+N}{1+\operatorname{df}(t)}+1\right).
$$

比较向量方向的相近程度时，采用余弦得分：

$$
s(q,d)=\frac{v_q^\top v_d}{\|v_q\|_2\|v_d\|_2}.
$$

向量为零时得分为零。只需遍历查询与候选的共有词项就可计算点积。BM25 对查询中的每个唯一词项计算：

$$
\operatorname{BM25}(q,d)=\sum_{t\in q}\log\left(1+\frac{N-\operatorname{df}(t)+0.5}{\operatorname{df}(t)+0.5}\right)
\frac{f(t,d)(k_1+1)}{f(t,d)+k_1(1-b+b|d|/\overline{|d|})}.
$$

$|d|$ 为片段的词项总数，含重复。$k_1$ 控制词频饱和，$b$ 控制长度归一化。两种方法的分数具有各自单位，同一查询下可比较排名和是否召回。

## Top-K、上下文与生成

实验保留至多 $K$ 个正分片段，含标题、片段编号、字符偏移及原文，按排序装入 Prompt。Mock Generator 用规则直接展示排名第一的片段原文，不调用大模型。零重合时没有召回，Prompt 仍可检查，Mock 会显示没有查到片段。

对收录在模块中的固定标注问题，以召回片段的文档 ID 去重，计算文档级 Precision（命中标注文档数 / 召回文档数）和 Recall（命中数 / 标注文档数）。没有检索到文档时 Precision 约定为 0。其他问题只显示真实检索数量与得分。

若全文档共提取 $T$ 个词项（含重叠及重复），索引时间与存储的上界为 $O(T)$。逐片段遍历查询中 $Q$ 个不同词项，对候选计算向量范数、评分与完整排序的总耗时上界为 $O(T+NQ+N\log N)$。长表格只显示前 80 行，完整片段、向量和排名可在 Trace 检查。工业检索可用倒排索引、向量 ANN、重排和证据过滤；实验遍历全部片段，以便检查每个分数。

## 常见误区 · 检索到了内容，答案就一定准确吗？

语料可能缺漏或过期，排名靠前的片段也可能没有真正回答问题。实际生成模型还可能漏用或误读证据。改写查询或减小 Top-K，检查是否召回了支持结论的原文。本实验的 Mock Generator 直接摘取首条结果，适合观察检索错误怎样传递给输出。

## 参考资料

- [Jurafsky 与 Martin，Speech and Language Processing，第 11 章 Information Retrieval and Retrieval-Augmented Generation](https://web.stanford.edu/~jurafsky/slp3/11.pdf)
- [Lewis et al., *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020](https://arxiv.org/abs/2005.11401)
