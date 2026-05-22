"""
基于信息熵（信息增益）进行划分选择的决策树算法
—— 西瓜数据集 3.0（周志华《机器学习》）
"""

import math
from collections import Counter

# ==================== 1. 数据准备 ====================

# 原始数据：每行 [色泽, 根蒂, 敲声, 纹理, 脐部, 触感, 密度, 含糖率, 好瓜]
data = [
    [1, '青绿', '蜷缩', '浊响', '清晰', '凹陷', '硬滑', 0.697, 0.460, '是'],
    [2, '乌黑', '蜷缩', '沉闷', '清晰', '凹陷', '硬滑', 0.774, 0.376, '是'],
    [3, '乌黑', '蜷缩', '浊响', '清晰', '凹陷', '硬滑', 0.634, 0.264, '是'],
    [4, '青绿', '蜷缩', '沉闷', '清晰', '凹陷', '硬滑', 0.608, 0.318, '是'],
    [5, '浅白', '蜷缩', '浊响', '清晰', '凹陷', '硬滑', 0.556, 0.215, '是'],
    [6, '青绿', '稍蜷', '浊响', '清晰', '稍凹', '软粘', 0.403, 0.237, '是'],
    [7, '乌黑', '稍蜷', '浊响', '稍糊', '稍凹', '软粘', 0.481, 0.149, '是'],
    [8, '乌黑', '稍蜷', '浊响', '清晰', '稍凹', '硬滑', 0.437, 0.211, '是'],
    [9, '乌黑', '稍蜷', '沉闷', '稍糊', '稍凹', '硬滑', 0.666, 0.091, '否'],
    [10, '青绿', '硬挺', '清脆', '清晰', '平坦', '软粘', 0.243, 0.267, '否'],
    [11, '浅白', '硬挺', '清脆', '模糊', '平坦', '硬滑', 0.245, 0.057, '否'],
    [12, '浅白', '蜷缩', '浊响', '模糊', '平坦', '软粘', 0.343, 0.099, '否'],
    [13, '青绿', '稍蜷', '浊响', '稍糊', '凹陷', '硬滑', 0.639, 0.161, '否'],
    [14, '浅白', '稍蜷', '沉闷', '稍糊', '凹陷', '硬滑', 0.657, 0.198, '否'],
    [15, '乌黑', '稍蜷', '浊响', '清晰', '稍凹', '软粘', 0.360, 0.370, '否'],
    [16, '浅白', '蜷缩', '浊响', '模糊', '平坦', '硬滑', 0.593, 0.042, '否'],
    [17, '青绿', '蜷缩', '沉闷', '稍糊', '稍凹', '硬滑', 0.719, 0.103, '否'],
]

# 离散属性名与列索引
discrete_attrs = ['色泽', '根蒂', '敲声', '纹理', '脐部', '触感']
# 连续属性名与列索引
continuous_attrs = ['密度', '含糖率']
# 所有属性（按顺序）
all_attrs = discrete_attrs + continuous_attrs

# 数据矩阵：每行是 [色泽, 根蒂, 敲声, 纹理, 脐部, 触感, 密度, 含糖率]
# labels: 好瓜 是/否
def parse_data(raw):
    """提取特征矩阵 X 和标签列表 y"""
    X = []
    y = []
    for row in raw:
        X.append(row[1:9])  # 跳过编号
        y.append(row[9])
    return X, y

X, y = parse_data(data)

# ==================== 2. 信息熵与信息增益 ====================

def entropy(y_list):
    """计算信息熵 H(D) = -∑ p_k * log2(p_k)"""
    n = len(y_list)
    if n == 0:
        return 0
    counter = Counter(y_list)
    ent = 0.0
    for count in counter.values():
        p = count / n
        ent -= p * math.log2(p)
    return ent


def discrete_info_gain(X, y, attr_idx):
    """计算离散属性的信息增益"""
    n = len(y)
    # 按该属性值分组
    groups = {}
    for i, row in enumerate(X):
        val = row[attr_idx]
        groups.setdefault(val, []).append(y[i])

    # 条件熵 ∑ |D_v|/|D| * H(D_v)
    cond_ent = 0.0
    for val, label_list in groups.items():
        cond_ent += (len(label_list) / n) * entropy(label_list)

    return entropy(y) - cond_ent


def continuous_info_gain(X, y, attr_idx):
    """计算连续属性的信息增益（基于二分法找最佳划分点）"""
    n = len(y)
    # 按属性值排序
    sorted_pairs = sorted(enumerate(X), key=lambda t: t[1][attr_idx])
    sorted_y = [y[i] for i, _ in sorted_pairs]
    sorted_vals = [row[attr_idx] for _, row in sorted_pairs]

    best_gain = -1
    best_split = None

    # 候选划分点：相邻不同标签的样本的中点
    for i in range(n - 1):
        if sorted_y[i] == sorted_y[i + 1]:
            continue
        split_point = (sorted_vals[i] + sorted_vals[i + 1]) / 2.0

        # 左/右子集的熵
        left_y = sorted_y[:i + 1]
        right_y = sorted_y[i + 1:]

        cond_ent = (len(left_y) / n) * entropy(left_y) + \
                   (len(right_y) / n) * entropy(right_y)
        gain = entropy(y) - cond_ent

        if gain > best_gain:
            best_gain = gain
            best_split = split_point

    return best_gain, best_split


def choose_best_attribute(X, y, attr_indices):
    """在所有候选属性中选择信息增益最大的属性"""
    best_gain = -1
    best_attr = None
    best_split = None  # 仅对连续属性有意义

    for idx in attr_indices:
        if idx < 6:  # 前6个是离散属性
            gain = discrete_info_gain(X, y, idx)
            split = None
        else:  # 连续属性
            gain, split = continuous_info_gain(X, y, idx)

        if gain > best_gain:
            best_gain = gain
            best_attr = idx
            best_split = split

    return best_attr, best_gain, best_split


# ==================== 3. 构建决策树 ====================

class TreeNode:
    """决策树节点"""
    def __init__(self):
        self.attr_name = None      # 划分属性名
        self.attr_idx = None       # 划分属性索引
        self.is_continuous = False # 是否连续属性
        self.split_point = None    # 连续属性的划分点
        self.children = {}         # 离散属性：{属性值: 子节点}
                                   # 连续属性：{'≤': 左子节点, '>': 右子节点}
        self.label = None          # 叶节点：分类结果


def build_tree(X, y, attr_indices):
    """递归构建决策树（ID3风格 + 连续属性二分处理）"""
    node = TreeNode()

    # 情况1：所有样本同类别 → 叶节点
    if len(set(y)) == 1:
        node.label = y[0]
        return node

    # 情况2：无可划分属性或属性集合为空 → 叶节点（多数表决）
    if len(attr_indices) == 0:
        node.label = Counter(y).most_common(1)[0][0]
        return node

    # 选择最佳划分属性
    best_idx, gain, split_point = choose_best_attribute(X, y, attr_indices)
    node.attr_idx = best_idx
    node.attr_name = all_attrs[best_idx]

    # 连续属性
    if best_idx >= 6:
        node.is_continuous = True
        node.split_point = split_point

        # 按划分点分为左右子集
        left_X, left_y = [], []
        right_X, right_y = [], []
        for i, row in enumerate(X):
            if row[best_idx] <= split_point:
                left_X.append(row)
                left_y.append(y[i])
            else:
                right_X.append(row)
                right_y.append(y[i])

        # 递归构建子树
        if len(left_y) == 0:
            child = TreeNode()
            child.label = Counter(y).most_common(1)[0][0]
            node.children['≤'] = child
        else:
            node.children['≤'] = build_tree(left_X, left_y, attr_indices)

        if len(right_y) == 0:
            child = TreeNode()
            child.label = Counter(y).most_common(1)[0][0]
            node.children['>'] = child
        else:
            node.children['>'] = build_tree(right_X, right_y, attr_indices)

        return node

    # 离散属性
    node.is_continuous = False

    # 按属性值分组
    groups = {}
    for i, row in enumerate(X):
        val = row[best_idx]
        groups.setdefault(val, []).append(i)

    # 移除已使用的属性
    remaining_attrs = [a for a in attr_indices if a != best_idx]

    for val, indices in groups.items():
        sub_X = [X[i] for i in indices]
        sub_y = [y[i] for i in indices]
        node.children[val] = build_tree(sub_X, sub_y, remaining_attrs)

    return node


# ==================== 4. 打印决策树 ====================

def print_tree(node, prefix="", is_last=True, depth=0):
    """美观地打印决策树"""
    if node.label is not None:
        print(f"{prefix}{'└── ' if is_last else '├── '}→ {node.label}")
        return

    connector = '└── ' if is_last else '├── '

    if node.is_continuous:
        print(f"{prefix}{connector}[{node.attr_name} ≤ {node.split_point:.3f}]?")
        new_prefix = prefix + ("    " if is_last else "│   ")
        # 打印子节点
        keys = list(node.children.keys())
        for i, key in enumerate(keys):
            last = (i == len(keys) - 1)
            label_prefix = "≤" if key == '≤' else ">"
            if node.children[key].label is not None:
                print(f"{new_prefix}{'└── ' if last else '├── '}{label_prefix} → {node.children[key].label}")
            else:
                print(f"{new_prefix}{'└── ' if last else '├── '}{label_prefix}")
                print_tree(node.children[key], new_prefix + ("    " if last else "│   "), True, depth + 1)
    else:
        print(f"{prefix}{connector}[{node.attr_name}]?")
        new_prefix = prefix + ("    " if is_last else "│   ")
        keys = list(node.children.keys())
        for i, key in enumerate(keys):
            last = (i == len(keys) - 1)
            print(f"{new_prefix}{'└── ' if last else '├── '}{key}")
            print_tree(node.children[key], new_prefix + ("    " if last else "│   "), True, depth + 1)


# ==================== 5. 预测 ====================

def predict_one(node, sample):
    """用决策树预测单个样本"""
    if node.label is not None:
        return node.label

    if node.is_continuous:
        if sample[node.attr_idx] <= node.split_point:
            return predict_one(node.children['≤'], sample)
        else:
            return predict_one(node.children['>'], sample)
    else:
        val = sample[node.attr_idx]
        if val in node.children:
            return predict_one(node.children[val], sample)
        else:
            # 遇到未见过的属性值，返回训练集中最常见的标签
            return Counter(y).most_common(1)[0][0]


# ==================== 6. 主程序 ====================

if __name__ == '__main__':
    print("=" * 60)
    print("基于信息熵（信息增益）的决策树算法")
    print("西瓜数据集 3.0")
    print("=" * 60)

    # 计算根节点信息熵
    root_entropy = entropy(y)
    print(f"\n【根节点信息熵】H(D) = {root_entropy:.4f}\n")

    # 输出各属性的信息增益
    print("【各属性的信息增益】")
    for i, name in enumerate(all_attrs):
        if i < 6:
            gain = discrete_info_gain(X, y, i)
            print(f"  {name}: Gain = {gain:.4f}")
        else:
            gain, split = continuous_info_gain(X, y, i)
            print(f"  {name}: Gain = {gain:.4f}  (划分点 = {split:.4f})")

    # 构建决策树
    all_indices = list(range(8))  # 所有属性 0~7
    tree = build_tree(X, y, all_indices)

    print("\n" + "=" * 60)
    print("【决策树结构】")
    print("=" * 60)
    print_tree(tree)

    # 在训练集上评估
    print("\n" + "=" * 60)
    print("【训练集预测结果】")
    print("=" * 60)
    correct = 0
    for i, row in enumerate(X):
        pred = predict_one(tree, row)
        true = y[i]
        status = "[OK]" if pred == true else "[WRONG]"
        print(f"  样本{i+1:2d}: 预测={pred}, 真实={true} {status}")
        if pred == true:
            correct += 1
    print(f"\n  准确率: {correct}/{len(y)} = {correct/len(y)*100:.1f}%")
