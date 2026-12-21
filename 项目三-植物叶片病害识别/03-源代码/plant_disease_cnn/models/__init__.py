def build_model(config):
    """按 model_name 返回对应网络。SimpleCNN 的参考输入为 128×128。
    仅在自行扩展模型构造函数后传入相应开关。"""
    from models.improved_cnn import ImprovedCNN
    from models.optimized_cnn import OptimizedCNN
    from models.simple_cnn import SimpleCNN

    name = config.model_name
    if name == "simple":
        return SimpleCNN(num_classes=config.num_classes)

    if name == "improved":
        # None 表示沿用参考模型默认行为（BatchNorm 开、Dropout 0.3）
        use_batchnorm = True if config.use_batchnorm is None else config.use_batchnorm
        dropout = 0.3 if config.dropout is None else config.dropout
        return ImprovedCNN(
            num_classes=config.num_classes,
            use_batchnorm=use_batchnorm,
            dropout=dropout,
        )

    if name == "optimized":
        return OptimizedCNN(num_classes=config.num_classes)

    raise ValueError(f"未知的模型: {name!r}，可选 simple / improved / optimized")
