"""单通道互相关、数学卷积和池化的逐窗口执行。"""

import numpy as np

from ..core import Exhibit, InputError, Param, matrix, view


INPUT = "0 0 0 1 1 1\n0 0 0 1 1 1\n0 0 0 1 1 1\n0 0 0 1 1 1\n0 0 0 1 1 1\n0 0 0 1 1 1"
KERNELS = {
    "sobel": [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]],
    "blur": [[1 / 9] * 3 for _ in range(3)],
    "sharpen": [[0, -1, 0], [-1, 5, -1], [0, -1, 0]],
}
MODES = {"correlation": "互相关（CNN 常用）", "convolution": "数学卷积（翻转卷积核）"}
POOLING = {"max": "最大池化", "average": "平均池化", "none": "无池化"}


def output_shape(input_shape, kernel_shape, stride):
    if any(source < window for source, window in zip(input_shape, kernel_shape)):
        raise InputError("窗口大于输入。请减小核或池化窗口，或增加卷积 Padding。")
    return tuple((source - window) // stride + 1 for source, window in zip(input_shape, kernel_shape))


def windows(data, height, width, stride):
    rows, cols = output_shape(data.shape, (height, width), stride)
    for row in range(rows):
        for col in range(cols):
            y, x = row * stride, col * stride
            yield row, col, data[y:y + height, x:x + width]


def active_window(shape, row, col, stride):
    return [[row * stride + i, col * stride + j] for i in range(shape[0]) for j in range(shape[1])]


def run(params, trace):
    data = matrix(params["input"], 16, 16)
    padding = params["padding"]
    stride = params["stride"]
    pool = params["pool"]
    pool_size = params["pool_size"]
    pool_stride = params["pool_stride"]
    kernel = (matrix(params["custom_kernel"], 5, 5) if params["kernel"] == "custom"
              else np.array(KERNELS[params["kernel"]], dtype=float))
    padded = np.pad(data, padding, mode="constant")
    effective = kernel[::-1, ::-1] if params["operation"] == "convolution" else kernel
    shape = output_shape(padded.shape, kernel.shape, stride)
    pooled_shape = output_shape(shape, (pool_size, pool_size), pool_stride) if pool != "none" else None
    feature = [[None] * shape[1] for _ in range(shape[0])]
    counts = {"卷积窗口": 0, "乘加项数": 0, "池化窗口": 0}
    convolution_count = shape[0] * shape[1]
    pooling_count = pooled_shape[0] * pooled_shape[1] if pooled_shape else 0
    convolution_interval = (convolution_count + 99) // 100
    pooling_interval = max(1, (pooling_count + 99) // 100)
    trace.emit("准备输入", f"输入四边各补 {padding} 个零，步幅是 {stride}。{MODES[params['operation']]}。", {
        "input": data, "padding": padding, "stride": stride, "original_kernel": kernel, "effective_kernel": effective,
        "trace_intervals": {"convolution": convolution_interval, "pooling": pooling_interval},
        "views": [view("matrix", "补零后的输入", values=padded),
                  view("matrix", "实际使用的核", values=effective, scale="diverging"),
                  view("matrix", "原始输入", values=data),
                  view("matrix", "特征图", values=feature, scale="diverging")],
    }, counts)
    for index, (row, col, window) in enumerate(windows(padded, *kernel.shape, stride)):
        products = window * effective
        value = float(np.sum(products))
        feature[row][col] = value
        counts["卷积窗口"] += 1
        counts["乘加项数"] += int(products.size)
        if index % convolution_interval != 0 and index + 1 != convolution_count:
            continue
        trace.emit("滑动与局部乘加", f"特征图 ({row}, {col}) 取输入窗口逐元素乘积之和，结果为 {value:.6g}。", {
            "output_position": [row, col], "window_origin": [row * stride, col * stride],
            "input_window": window, "kernel": effective, "products": products, "sum": value,
            "views": [view("matrix", "补零后的输入", values=padded, active=active_window(kernel.shape, row, col, stride)),
                      view("matrix", "实际使用的核", values=effective, scale="diverging"),
                      view("matrix", "局部乘积", values=products, scale="diverging"),
                      view("matrix", "特征图", values=feature, active=[[row, col]], scale="diverging")],
        }, counts)

    pooled = None
    if pooled_shape:
        pooled = [[None] * pooled_shape[1] for _ in range(pooled_shape[0])]
        for index, (row, col, window) in enumerate(windows(np.array(feature), pool_size, pool_size, pool_stride)):
            value = float(np.max(window) if pool == "max" else np.mean(window))
            counts["池化窗口"] += 1
            pooled[row][col] = value
            if index % pooling_interval != 0 and index + 1 != pooling_count:
                continue
            trace.emit(POOLING[pool], f"在特征图上取 {pool_size}×{pool_size} 窗口，输出 ({row}, {col}) 为 {value:.6g}。", {
                "position": [row, col], "pool_stride": pool_stride, "pool_window": window, "aggregate": value,
                "views": [view("matrix", "特征图", values=feature,
                               active=active_window(window.shape, row, col, pool_stride), scale="diverging"),
                          view("matrix", "池化窗口", values=window, scale="diverging"),
                          view("matrix", "池化输出", values=pooled, active=[[row, col]], scale="diverging")],
            }, counts)

    metrics = {**counts, "特征图尺寸": f"{shape[0]} × {shape[1]}",
               "池化尺寸": f"{pooled_shape[0]} × {pooled_shape[1]}" if pooled_shape else "无"}
    results = [view("matrix", "特征图", values=feature, scale="diverging"),
               view("matrix", "实际使用的核", values=effective, scale="diverging"),
               view("matrix", "原始输入", values=data)]
    if pooled is not None:
        results.append(view("matrix", "池化输出", values=pooled, scale="diverging"))
    summary = f"已写入 {convolution_count} 个特征图单元和 {pooling_count} 个池化单元。"
    if convolution_interval > 1 or pooling_interval > 1:
        summary += f"卷积每 {convolution_interval} 窗、池化每 {pooling_interval} 窗记录一帧，并保留首尾。"
    trace.emit("计算结束", summary, {
        "views": results, "feature_map": feature, "pooled": pooled,
    }, metrics, event_type="complete")
    return {"metrics": metrics, "feature_map": feature, "pooled": pooled, "effective_kernel": effective}


EXHIBITS = [Exhibit(
    "cnn", "deep-learning", "CNN 卷积", "Convolution & Pooling",
    "移动卷积核并查看局部乘加，比较补零、步幅、核翻转与池化对特征图的影响。",
    "入门", ["卷积", "互相关", "特征图", "池化"], [
        Param("input", "输入矩阵或本地图像", "image", INPUT, "每行一组数值，最多 16×16。图像自动转换为小尺寸灰度矩阵。"),
        Param("kernel", "卷积核", "select", "sobel", "Sobel 用于突出水平坐标方向的亮度变化。", options={
            "sobel": "边缘检测 · Sobel X", "blur": "均值模糊", "sharpen": "锐化", "custom": "自定义"}),
        Param("custom_kernel", "自定义核", "textarea", "1 2\n-1 0", "每行一组数值，最多 5×5。选择自定义核后生效。"),
        Param("operation", "计算方式", "select", "correlation", "数学卷积沿两个空间轴翻转核。", options=MODES),
        Param("padding", "Padding", "integer", 1, "输入四边各补的零值单元数。", 0, 3, 1),
        Param("stride", "Stride", "integer", 1, "卷积窗口在水平和垂直方向的移动距离。", 1, 4, 1),
        Param("pool", "池化", "select", "max", "在卷积特征图上运行，池化窗口不补零。", options=POOLING),
        Param("pool_size", "池化窗口大小", "integer", 2, "方形池化窗口的边长。", 2, 4, 1),
        Param("pool_stride", "池化 Stride", "integer", 2, "池化窗口的移动距离。", 1, 4, 1),
    ], run, {
        "垂直边缘": {"kernel": "sobel", "padding": 1, "stride": 1},
        "模糊与平均池化": {"kernel": "blur", "pool": "average"},
        "稀疏采样": {"stride": 2, "pool": "none", "padding": 0},
        "翻转非对称核": {"kernel": "custom", "operation": "convolution", "pool": "none"},
    }, "operation", "matrix",
)]
