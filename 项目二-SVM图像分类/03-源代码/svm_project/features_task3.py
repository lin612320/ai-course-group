"""Task 3 自主策略用的两个特征。

单独一个文件，不动公共模块：导入即注册，build_pipeline 按名字就能取到。

要针对的问题来自测试集：Shirt 的 F1 只有 0.685，T-shirt/top↔Shirt 双向错 42 张、
Pullover↔Shirt 错 33 张。这几类都是上衣，区别集中在领口、袖长和纽扣线，
而 4×4 单元的全局 HOG 把这些局部细节平均掉了。
"""
import numpy as np
from skimage.feature import hog, local_binary_pattern

from model import register_feature

# 两种策略共用同一套 HOG 参数，只改变"在哪块区域、用多大格子"采样
_HOG = dict(orientations=9, cells_per_block=(2, 2), block_norm="L2-Hys")


def _hog(X, pixels_per_cell, **overrides):
    params = {**_HOG, **overrides}
    return np.asarray([
        hog(im, pixels_per_cell=pixels_per_cell, **params) for im in X
    ])


def _lbp_grid(X, grid=2, P=8, R=1):
    """把图切成 grid×grid 块，每块算均匀 LBP 的 10 桶直方图，再首尾接起来。"""
    out = []
    for im in X:
        lbp = local_binary_pattern(im, P, R, method="uniform")
        h, w = lbp.shape
        feats = []
        for i in range(grid):
            for j in range(grid):
                patch = lbp[i * h // grid:(i + 1) * h // grid,
                            j * w // grid:(j + 1) * w // grid]
                hist, _ = np.histogram(patch, bins=10, range=(0, 10))
                feats.append(hist / patch.size)
        out.append(np.concatenate(feats))
    return np.asarray(out)


def multiscale_hog(X):
    """精细 4×4 加粗糙 8×8 再拼起来：前者抓局部细节，后者抓整体轮廓。"""
    return np.hstack([_hog(X, (4, 4)), _hog(X, (8, 8))])


def collar_hog(X):
    """全图 HOG 再加上半区 HOG。上衣的领口和肩线都在上半部分，单独算一遍给它更高权重。"""
    top = X[:, :16, :]
    return np.hstack([_hog(X, (4, 4)), _hog(top, (4, 4))])


def pixels_plus_hog(X):
    """像素加 HOG。HOG 只看梯度方向、把亮度丢了，而纯色还是条纹、浅色还是深色本身也是线索。"""
    return np.hstack([X.reshape(len(X), -1), _hog(X, (4, 4))])


# ---- 第二轮单变量实验用到的四个变体，都以 S3（像素+HOG）为底，只改一处 ----

def pixels_hog_lbp(X):
    """S3 再加 LBP 纹理直方图（2×2 分块，每块 10 桶，共 40 维）。"""
    return np.hstack([X.reshape(len(X), -1), _hog(X, (4, 4)), _lbp_grid(X)])


def pixels_hog_l1(X):
    """块归一化从 L2-Hys 换成 L1，其余不动。"""
    return np.hstack([X.reshape(len(X), -1), _hog(X, (4, 4), block_norm="L1")])


def pixels_hog_o12(X):
    """方向数从 9 提到 12，其余不动。"""
    return np.hstack([X.reshape(len(X), -1), _hog(X, (4, 4), orientations=12)])


def pixels_hog_sqrt(X):
    """Hellinger 核的等价做法：HOG 直方图先开方，再走线性核。"""
    return np.hstack([X.reshape(len(X), -1), np.sqrt(_hog(X, (4, 4)))])


register_feature("hog_multiscale", multiscale_hog, description="多尺度 HOG：4×4 + 8×8 单元")
register_feature("hog_collar", collar_hog, description="HOG + 上半区（领口）HOG")
register_feature("pixels_hog", pixels_plus_hog, description="像素 + HOG 融合")
def pixels_hog_lbp_o12(X):
    """把符号为正的两项叠在一起：LBP 纹理 + 12 方向 HOG。"""
    return np.hstack([X.reshape(len(X), -1),
                      _hog(X, (4, 4), orientations=12),
                      _lbp_grid(X)])


register_feature("pixels_hog_lbp", pixels_hog_lbp, description="像素 + HOG + LBP 纹理")
register_feature("pixels_hog_lbp_o12", pixels_hog_lbp_o12, description="LBP + 12 方向 HOG 叠加")
register_feature("pixels_hog_l1", pixels_hog_l1, description="像素 + HOG（L1 归一化）")
register_feature("pixels_hog_o12", pixels_hog_o12, description="像素 + HOG（12 方向）")
register_feature("pixels_hog_sqrt", pixels_hog_sqrt, description="像素 + HOG 开方（Hellinger）")
