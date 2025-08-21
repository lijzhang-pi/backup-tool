#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备份工具配置模块
用于管理备份工具的各种配置参数
"""

import json
import os
from pathlib import Path
from typing import Dict, Any

class BackupConfig:
    """备份配置管理类"""
    
    def __init__(self, config_file: str = None):
        self.config_file = config_file or "backup_config.json"
        self.default_config = {
            "source_directory": str(Path.home() / "Downloads"),  # 默认下载文件夹
            "target_directory": "/Volumes/BackupDrive/Backup",  # 移动硬盘备份目录
            "log_file": "backup.log",  # 日志文件路径
            "enable_logging": True,  # 是否启用日志
            "show_progress": True,  # 是否显示进度
            "backup_hidden_files": True,  # 是否备份隐藏文件
            "max_log_size_mb": 10,  # 最大日志文件大小(MB)
            "exclude_extensions": [".tmp", ".temp"],  # 排除的文件扩展名
            "exclude_directories": [".git", "__pycache__"],  # 排除的目录名
            "max_workers": 4,  # 最大工作线程数
            "use_batch_mode": True,  # 是否使用批量模式
            "verify_copy": True,  # 是否验证复制
            "buffer_size_mb": 1,  # 缓冲区大小(MB)
            "scan_chunk_size": 1000,  # 扫描分块大小
            "use_streaming_mode": False,  # 是否使用流式模式
            "memory_limit_mb": 512,  # 内存限制(MB)
            "enable_recovery": True,  # 是否启用错误恢复
            "auto_resume": True,  # 是否自动恢复备份
            "max_retry_attempts": 3,  # 最大重试次数
            "retry_delay_seconds": 2,  # 重试延迟(秒)
            # 增强版日志配置
            "log_level": "INFO",  # 日志级别: DEBUG, INFO, WARNING, ERROR, CRITICAL
            "log_format": "text",  # 日志格式: text, json, structured
            "log_backup_count": 5,  # 日志备份文件数量
            "enable_console_log": True,  # 是否启用控制台日志
            "enable_file_log": True,  # 是否启用文件日志
            "separate_error_log": True  # 是否单独记录错误日志
        }
        # 如果没有指定配置文件，只使用默认配置，不创建文件
        if config_file is None:
            self.config = self.default_config.copy()
        else:
            self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                # 合并默认配置，确保所有必要的键都存在
                merged_config = self.default_config.copy()
                merged_config.update(config)
                return merged_config
            except (json.JSONDecodeError, IOError) as e:
                print(f"配置文件加载失败: {e}，使用默认配置")
                return self.default_config.copy()
        else:
            # 首次运行，创建默认配置文件
            self.save_config(self.default_config)
            return self.default_config.copy()
    
    def save_config(self, config: Dict[str, Any] = None) -> bool:
        """保存配置文件"""
        if config is None:
            config = self.config
        
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
            return True
        except IOError as e:
            print(f"配置文件保存失败: {e}")
            return False
    
    def get(self, key: str, default=None):
        """获取配置项"""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any) -> bool:
        """设置配置项"""
        self.config[key] = value
        return self.save_config()
    
    def get_source_directory(self) -> str:
        """获取源目录"""
        return self.config["source_directory"]
    
    def set_source_directory(self, path: str) -> bool:
        """设置源目录"""
        if os.path.exists(path):
            return self.set("source_directory", path)
        else:
            print(f"源目录不存在: {path}")
            return False
    
    def get_target_directory(self) -> str:
        """获取目标目录"""
        return self.config["target_directory"]
    
    def set_target_directory(self, path: str) -> bool:
        """设置目标目录"""
        return self.set("target_directory", path)
    
    def is_target_directory_available(self) -> bool:
        """检查目标目录是否可用"""
        target_dir = self.get_target_directory()
        parent_dir = os.path.dirname(target_dir)
        
        # 检查父目录是否存在（移动硬盘是否连接）
        if not os.path.exists(parent_dir):
            return False
        
        # 如果目标目录不存在，尝试创建
        if not os.path.exists(target_dir):
            try:
                os.makedirs(target_dir, exist_ok=True)
                return True
            except OSError:
                return False
        
        return True
    
    def validate_config(self) -> bool:
        """验证配置的有效性"""
        # 检查源目录
        if not os.path.exists(self.get_source_directory()):
            print(f"源目录不存在: {self.get_source_directory()}")
            return False
        
        # 检查目标目录
        if not self.is_target_directory_available():
            print(f"目标目录不可用: {self.get_target_directory()}")
            return False
        
        return True
    
    def get_all_config(self) -> Dict[str, Any]:
        """获取所有配置项"""
        return self.config.copy()
    
    def print_config(self):
        """打印当前配置"""
        print("当前备份配置:")
        for key, value in self.config.items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    # 测试配置模块
    config = BackupConfig()
    config.print_config()
    print(f"\n配置验证结果: {config.validate_config()}")