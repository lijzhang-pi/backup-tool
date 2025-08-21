# 备份工具发布包 v1.0

## 简介
这是一个功能强大的文件备份工具，支持增量备份、重复文件检测、多线程处理等特性。

## 安装方法

### 自动安装
```bash
cd scripts
./install.sh
```

### 手动安装
1. 确保已安装Python 3.6+
2. 安装依赖：`pip3 install -r config/requirements.txt`
3. 复制src目录下的所有文件到目标位置
4. 复制config目录下的配置文件

## 使用方法

### 基本用法
```bash
python3 backup_tool.py /source/path /backup/path
```

### 查看帮助
```bash
python3 backup_tool.py --help
```

### 配置文件
编辑 `backup_config.json` 来自定义备份设置。

## 目录结构
- `src/` - 源代码文件
- `config/` - 配置文件和依赖列表
- `docs/` - 详细文档
- `scripts/` - 安装脚本

## 支持与反馈
如有问题或建议，请查看docs目录下的详细文档。
