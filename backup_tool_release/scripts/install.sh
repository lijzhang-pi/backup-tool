#!/bin/bash

# 备份工具安装脚本
echo "备份工具安装程序 v1.0"
echo "检查Python环境..."
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3"
    exit 1
fi

INSTALL_DIR="$HOME/backup_tool"
echo "创建安装目录: $INSTALL_DIR"
mkdir -p "$INSTALL_DIR"

echo "复制程序文件..."
cp -r ../src/* "$INSTALL_DIR/"
cp -r ../config/* "$INSTALL_DIR/"
cp -r ../docs "$INSTALL_DIR/"

echo "安装Python依赖包..."
pip3 install -r "$INSTALL_DIR/requirements.txt"

echo "安装完成！"
echo "使用方法: cd $INSTALL_DIR && python3 backup_tool.py --help"
