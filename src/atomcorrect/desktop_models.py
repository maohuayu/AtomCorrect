"""Desktop model controls and validation shared by the browser and local server."""

from importlib.util import find_spec


def number(label, default, low, high):
    return {
        "label": label,
        "default": default,
        "low": low,
        "high": high,
        "integer": isinstance(default, int),
    }


INTERCEPT = {"label": "拟合截距", "default": True}
TREES = number("树的数量", 200, 1, 2000)
LEAF = number("叶节点最少样本数", 5, 1, 10000)
RATE = number("学习率", 0.05, 0.000001, 1)
DEPTH = number("最大树深", 5, 1, 32)
ITER = number("最大迭代次数", 500, 1, 10000)
ALPHA = number("正则化强度", 1.0, 0, 1000000)
FOREST = {
    "n_estimators": TREES,
    "min_samples_leaf": LEAF,
    "max_features": number("每次分裂的特征比例", 1.0, 0.001, 1),
}

MODELS = {
    "linear": ("线性回归", {"fit_intercept": INTERCEPT}),
    "ridge": ("岭回归", {"alpha": ALPHA, "fit_intercept": INTERCEPT}),
    "elastic_net": (
        "弹性网络",
        {"alpha": ALPHA, "l1_ratio": number("L1 比例", 0.5, 0, 1)},
    ),
    "huber": (
        "Huber 鲁棒回归",
        {
            "epsilon": number("异常值阈值", 1.35, 1, 100),
            "alpha": number("正则化强度", 0.0001, 0, 10000),
            "max_iter": ITER,
        },
    ),
    "median": (
        "分位数回归",
        {
            "quantile": number("分位数", 0.5, 0.001, 0.999),
            "alpha": number("正则化强度", 0.0, 0, 10000),
        },
    ),
    "decision_tree": ("决策树", {"max_depth": DEPTH, "min_samples_leaf": LEAF}),
    "random_forest": ("随机森林", FOREST),
    "extra_trees": ("极端随机树", FOREST),
    "gradient_boosting": (
        "梯度提升树",
        {
            "n_estimators": TREES,
            "learning_rate": RATE,
            "max_depth": number("最大树深", 3, 1, 16),
        },
    ),
    "hist_gbm": (
        "直方图梯度提升",
        {
            "max_iter": number("最大迭代次数", 200, 1, 2000),
            "learning_rate": RATE,
            "max_depth": DEPTH,
            "min_samples_leaf": number("叶节点最少样本数", 20, 1, 10000),
        },
    ),
    "xgboost": (
        "XGBoost",
        {
            "n_estimators": number("树的数量", 250, 1, 2000),
            "max_depth": number("最大树深", 4, 1, 16),
            "learning_rate": RATE,
        },
    ),
    "svr": (
        "支持向量回归 · RBF",
        {
            "C": number("惩罚系数 C", 1.0, 0.000001, 100000),
            "epsilon": number("容许误差", 0.1, 0, 10000),
        },
    ),
    "mlp": (
        "多层感知机",
        {
            "hidden_layer_sizes": number("单隐层神经元数", 64, 1, 1024),
            "learning_rate_init": number("初始学习率", 0.001, 0.000001, 1),
            "max_iter": ITER,
        },
    ),
    "mean_bias": ("平均偏差", {}),
}
HAS_XGB = find_spec("xgboost") is not None


def validated_params(model, supplied):
    if model not in MODELS or not isinstance(supplied, dict):
        raise ValueError("无效的模型或参数")
    if model == "xgboost" and not HAS_XGB:
        raise ValueError("请先在当前 Python 环境中安装 xgboost")
    fields = MODELS[model][1]
    if supplied.keys() - fields.keys():
        raise ValueError("参数与所选模型不匹配")
    params = {}
    for key, spec in fields.items():
        default = spec["default"]
        value = supplied.get(key, default)
        if isinstance(default, bool):
            valid = isinstance(value, bool)
        else:
            types = (int,) if isinstance(default, int) else (int, float)
            valid = type(value) in types and spec["low"] <= value <= spec["high"]
        if not valid:
            raise ValueError(f"{spec['label']} 参数无效")
        params[key] = type(default)(value)
    return params
