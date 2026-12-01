# 支持向量机

将二维样本分成两类。先观察线性预设的两条间隔线，再改用 XOR 预设。保持该数据集并切换回线性核，可以看到一个超平面无法把交叉分布的两类样本分开。

## 目标与决策函数

设标签 $y_i\in\{-1,+1\}$。线性 Hard Margin 要求所有 $y_i(w^\top x_i+b)\geq 1$，同时最小化 $\frac12\|w\|^2$。这一条件要求训练数据可线性分离。Soft Margin 允许违例，把代价写成：

$$
\frac12\|w\|^2+C\sum_i\max(0,1-y_if(x_i)).
$$

$\max(0,1-y_if(x_i))$ 是 Hinge Loss。正确分类且在间隔外时损失为零。即使分类正确，落在间隔内仍会产生损失。增大 $C$ 会提高违例的代价。在线性场景，$f=\pm1$ 两条线之间的距离为 $2/\|w\|$。

Kernel Trick 将特征空间内积写为 $K(x_i,x)$。本实验用 libsvm 拟合二分类 C-SVM，展示真实支持向量、截距、带符号的双系数以及逐点预测：

$$
f(x)=\sum_{i\in SV}y_i\alpha_i K(x_i,x)+b,\qquad
K_{\mathrm{RBF}}(u,v)=e^{-\gamma\|u-v\|^2}.
$$

线性核使用 $u^\top v$，RBF 的 $\gamma$ 调节每个支持向量在输入空间的作用范围。画布的三条等高线由模型在网格上的真实打分插值得到。RBF 的 $f=\pm1$ 是决策分数等高线，输入空间没有固定线性间隔宽度。

## 观察与应用

在重叠样本上调小 C，观察 Hinge Loss、支持向量和分类结果如何变化。训练准确率说明拟合程度，评估泛化仍需独立样本。SVM 适合中小规模结构化数据分类。核展开对每个待预测点的计算量随支持向量数增加，核求解成本也会随样本数快速上升。

- [Cortes 与 Vapnik，Support-Vector Networks](https://doi.org/10.1007/BF00994018)
- [scikit-learn SVC 接口及模型参数](https://scikit-learn.org/1.8/modules/generated/sklearn.svm.SVC.html)
