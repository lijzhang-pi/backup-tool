#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公共工具模块
提供项目中常用的工具函数和基类
"""

import os
import time
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
from dataclasses import dataclass, asdict
from datetime import datetime
import threading


@dataclass
class BaseStats:
    """基础统计数据类"""
    start_time: float = 0.0
    end_time: float = 0.0
    total_operations: int = 0
    successful_operations: int = 0
    failed_operations: int = 0
    
    def __post_init__(self):
        if self.start_time == 0.0:
            self.start_time = time.time()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        duration = (self.end_time or time.time()) - self.start_time
        success_rate = (self.successful_operations / max(self.total_operations, 1)) * 100
        
        return {
            'start_time': datetime.fromtimestamp(self.start_time).isoformat(),
            'end_time': datetime.fromtimestamp(self.end_time).isoformat() if self.end_time else None,
            'duration_seconds': round(duration, 2),
            'total_operations': self.total_operations,
            'successful_operations': self.successful_operations,
            'failed_operations': self.failed_operations,
            'success_rate_percent': round(success_rate, 2)
        }
    
    def reset_stats(self):
        """重置统计信息"""
        self.start_time = time.time()
        self.end_time = 0.0
        self.total_operations = 0
        self.successful_operations = 0
        self.failed_operations = 0
    
    def mark_operation_start(self):
        """标记操作开始"""
        self.total_operations += 1
    
    def mark_operation_success(self):
        """标记操作成功"""
        self.successful_operations += 1
    
    def mark_operation_failed(self):
        """标记操作失败"""
        self.failed_operations += 1
    
    def mark_end(self):
        """标记结束时间"""
        self.end_time = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BaseStats':
        """从字典创建实例"""
        return cls(**data)


class FileUtils:
    """文件工具类"""
    
    @staticmethod
    def ensure_directory(path: Union[str, Path]) -> Path:
        """确保目录存在"""
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    @staticmethod
    def get_file_hash(file_path: Union[str, Path], algorithm: str = 'md5') -> str:
        """计算文件哈希值"""
        hash_func = hashlib.new(algorithm)
        
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_func.update(chunk)
        
        return hash_func.hexdigest()
    
    @staticmethod
    def get_file_size(file_path: Union[str, Path]) -> int:
        """获取文件大小（字节）"""
        return os.path.getsize(file_path)
    
    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes == 0:
            return "0 B"
        
        size_names = ["B", "KB", "MB", "GB", "TB"]
        i = 0
        while size_bytes >= 1024 and i < len(size_names) - 1:
            size_bytes /= 1024.0
            i += 1
        
        return f"{size_bytes:.1f} {size_names[i]}"
    
    @staticmethod
    def is_hidden_file(file_path: Union[str, Path]) -> bool:
        """检查是否为隐藏文件"""
        return Path(file_path).name.startswith('.')
    
    @staticmethod
    def get_relative_path(file_path: Union[str, Path], base_path: Union[str, Path]) -> str:
        """获取相对路径"""
        return str(Path(file_path).relative_to(Path(base_path)))
    
    @staticmethod
    def safe_filename(filename: str) -> str:
        """生成安全的文件名"""
        # 移除或替换不安全的字符
        unsafe_chars = '<>:"/\\|?*'
        for char in unsafe_chars:
            filename = filename.replace(char, '_')
        
        # 限制长度
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255-len(ext)] + ext
        
        return filename


class ConfigUtils:
    """配置工具类"""
    
    @staticmethod
    def load_json_config(config_path: Union[str, Path]) -> Dict[str, Any]:
        """加载JSON配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError as e:
            raise ValueError(f"配置文件格式错误: {e}")
    
    @staticmethod
    def save_json_config(config: Dict[str, Any], config_path: Union[str, Path]):
        """保存JSON配置文件"""
        FileUtils.ensure_directory(Path(config_path).parent)
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    def merge_configs(base_config: Dict[str, Any], override_config: Dict[str, Any]) -> Dict[str, Any]:
        """合并配置"""
        result = base_config.copy()
        
        for key, value in override_config.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigUtils.merge_configs(result[key], value)
            else:
                result[key] = value
        
        return result
    
    @staticmethod
    def validate_required_keys(config: Dict[str, Any], required_keys: List[str]) -> List[str]:
        """验证必需的配置键"""
        missing_keys = []
        
        for key in required_keys:
            if '.' in key:
                # 支持嵌套键检查，如 'database.host'
                keys = key.split('.')
                current = config
                
                for k in keys:
                    if not isinstance(current, dict) or k not in current:
                        missing_keys.append(key)
                        break
                    current = current[k]
            else:
                if key not in config:
                    missing_keys.append(key)
        
        return missing_keys


class TimeUtils:
    """时间工具类"""
    
    @staticmethod
    def get_timestamp() -> str:
        """获取当前时间戳字符串"""
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    
    @staticmethod
    def get_iso_timestamp() -> str:
        """获取ISO格式时间戳"""
        return datetime.now().isoformat()
    
    @staticmethod
    def format_duration(seconds: float) -> str:
        """格式化持续时间"""
        if seconds < 60:
            return f"{seconds:.1f}秒"
        elif seconds < 3600:
            minutes = seconds / 60
            return f"{minutes:.1f}分钟"
        else:
            hours = seconds / 3600
            return f"{hours:.1f}小时"
    
    @staticmethod
    def parse_iso_timestamp(timestamp_str: str) -> datetime:
        """解析ISO格式时间戳"""
        return datetime.fromisoformat(timestamp_str)


class ProgressTracker:
    """进度跟踪器"""
    
    def __init__(self, total: int, description: str = "处理中"):
        self.total = total
        self.current = 0
        self.description = description
        self.start_time = time.time()
        self._lock = threading.Lock()
    
    def update(self, increment: int = 1):
        """更新进度"""
        with self._lock:
            self.current = min(self.current + increment, self.total)
    
    def set_current(self, current: int):
        """设置当前进度"""
        with self._lock:
            self.current = min(current, self.total)
    
    def get_progress(self) -> Dict[str, Any]:
        """获取进度信息"""
        with self._lock:
            percentage = (self.current / max(self.total, 1)) * 100
            elapsed = time.time() - self.start_time
            
            if self.current > 0:
                eta = (elapsed / self.current) * (self.total - self.current)
            else:
                eta = 0
            
            return {
                'current': self.current,
                'total': self.total,
                'percentage': round(percentage, 1),
                'elapsed_seconds': round(elapsed, 1),
                'eta_seconds': round(eta, 1),
                'description': self.description
            }
    
    def is_complete(self) -> bool:
        """检查是否完成"""
        return self.current >= self.total
    
    def reset(self):
        """重置进度"""
        with self._lock:
            self.current = 0
            self.start_time = time.time()


class ValidationUtils:
    """验证工具类"""
    
    @staticmethod
    def is_valid_path(path: Union[str, Path]) -> bool:
        """检查路径是否有效"""
        try:
            Path(path).resolve()
            return True
        except (OSError, ValueError):
            return False
    
    @staticmethod
    def is_safe_path(path: Union[str, Path], base_path: Union[str, Path]) -> bool:
        """检查路径是否安全（防止路径遍历攻击）"""
        try:
            resolved_path = Path(path).resolve()
            resolved_base = Path(base_path).resolve()
            
            # 检查路径是否在基础路径内
            return str(resolved_path).startswith(str(resolved_base))
        except (OSError, ValueError):
            return False
    
    @staticmethod
    def validate_file_extension(file_path: Union[str, Path], allowed_extensions: List[str]) -> bool:
        """验证文件扩展名"""
        ext = Path(file_path).suffix.lower()
        return ext in [e.lower() for e in allowed_extensions]
    
    @staticmethod
    def validate_file_size(file_path: Union[str, Path], max_size_mb: float) -> bool:
        """验证文件大小"""
        try:
            size_bytes = FileUtils.get_file_size(file_path)
            max_size_bytes = max_size_mb * 1024 * 1024
            return size_bytes <= max_size_bytes
        except OSError:
            return False


class RetryUtils:
    """重试工具类"""
    
    @staticmethod
    def retry_on_exception(func, max_retries: int = 3, delay: float = 1.0, 
                          backoff_factor: float = 2.0, exceptions: tuple = (Exception,)):
        """在异常时重试函数"""
        for attempt in range(max_retries + 1):
            try:
                return func()
            except exceptions as e:
                if attempt == max_retries:
                    raise e
                
                wait_time = delay * (backoff_factor ** attempt)
                time.sleep(wait_time)
        
        return None
    
    @staticmethod
    def retry_with_callback(func, max_retries: int = 3, delay: float = 1.0,
                           on_retry_callback=None, on_failure_callback=None):
        """带回调的重试"""
        for attempt in range(max_retries + 1):
            try:
                return func()
            except Exception as e:
                if attempt == max_retries:
                    if on_failure_callback:
                        on_failure_callback(e, attempt)
                    raise e
                
                if on_retry_callback:
                    on_retry_callback(e, attempt)
                
                time.sleep(delay)
        
        return None


class SingletonMeta(type):
    """单例元类"""
    _instances = {}
    _lock = threading.Lock()
    
    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            with cls._lock:
                if cls not in cls._instances:
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]


def performance_monitor(func):
    """性能监控装饰器"""
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            success = True
            error = None
        except Exception as e:
            result = None
            success = False
            error = str(e)
            raise
        finally:
            end_time = time.time()
            duration = end_time - start_time
            
            # 可以在这里添加日志记录或监控逻辑
            print(f"[PERF] {func.__name__}: {duration:.3f}s {'✓' if success else '✗'}")
            if error:
                print(f"[ERROR] {func.__name__}: {error}")
        
        return result
    
    return wrapper


def deprecated(reason: str = ""):
    """废弃函数装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            import warnings
            message = f"函数 {func.__name__} 已废弃"
            if reason:
                message += f": {reason}"
            warnings.warn(message, DeprecationWarning, stacklevel=2)
            return func(*args, **kwargs)
        return wrapper
    return decorator


if __name__ == "__main__":
    # 测试代码
    print("测试公共工具模块...")
    
    # 测试统计类
    stats = BaseStats()
    stats.mark_operation_start()
    stats.mark_operation_success()
    time.sleep(0.1)
    stats.mark_end()
    print("统计信息:", stats.get_stats())
    
    # 测试文件工具
    print("文件大小格式化:", FileUtils.format_file_size(1536))
    print("安全文件名:", FileUtils.safe_filename("test<>file.txt"))
    
    # 测试时间工具
    print("时间戳:", TimeUtils.get_timestamp())
    print("持续时间:", TimeUtils.format_duration(125.5))
    
    # 测试进度跟踪
    tracker = ProgressTracker(100, "测试进度")
    tracker.update(25)
    print("进度信息:", tracker.get_progress())
    
    print("✅ 公共工具模块测试完成")