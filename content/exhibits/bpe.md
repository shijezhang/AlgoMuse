## 从字符到子词

BPE 反复把语料中经常相邻的符号合并。在分词器里，它让常见词片段获得自己的 Token ID，低频词可继续用较短的片段表示。先了解词频、字典和字符串分割，再观察「相邻对」「合并规则」「Token 边界」三张视图。

## 训练规则

令 $f(w)$ 表示某个预分词片段的出现次数，$w_i$ 表示该片段当前的第 $i$ 个符号。实验为相邻对计数，并选择总数最大的一对。

$$
C(a,b) = \sum_w f(w)\sum_{i=1}^{|w|-1}\mathbf{1}[(w_i,w_{i+1})=(a,b)].
$$

同频按 Unicode 顺序选择。计数时，`aaaaa` 中 `a,a` 有四处相邻位置。合并从左到右取非重叠匹配，第一轮得到 `aa | aa | a`。目标词表含 ID 0 的未知符号，候选对耗尽时提前终止。编码应用训练时的合并顺序，训练和编码共享同一个字符串合并函数。

本教学实现用 Unicode 字符构造初始词表，分别预切词、空白和标点，保留空白片段。GPT-2 一类 Byte-level BPE 从 UTF-8 字节表示起步，可覆盖训练语料外的输入；生产分词器还可能使用特定正则预切分、额外 Token 或不同的正则归一化规则。仅比较本页同一语料和预切分规则下的 Token 数。

设总输入符号数为 $N$、合并轮次为 $M$、一轮最多有 $U$ 种相邻对。由于实验每轮重新扫描并排序候选，训练上界为 $O(M(N+U\log U))$。编码按规则顺序逐轮扫描。实验可用来比较文本长度、合并轮次与词表容量的关系。

## 参考资料

- [Sennrich、Haddow 与 Birch，Neural Machine Translation of Rare Words with Subword Units](https://arxiv.org/abs/1508.07909)
- [OpenAI GPT-2 的字节编码和 BPE 实现](https://github.com/openai/gpt-2/blob/master/src/encoder.py)
