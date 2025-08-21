#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强版日志模块
提供结构化日志、日志级别配置和日志轮转机制
"""

import os
import json
import logging
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, Union
from enum import Enum
from dataclasses import dataclass, asdict
import threading
import time


class LogLevel(Enum):
    """日志级别"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogFormat(Enum):
    """日志格式"""
    TEXT = "text"
    JSON = "json"
    STRUCTURED = "structured"


@dataclass
class LogEntry:
    """结构化日志条目"""
    timestamp: str
    level: str
    message: str
    module: str
    function: str
    line_number: int
    thread_id: str
    process_id: int
    extra_data: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.extra_data is None:
            self.extra_data = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False)


class StructuredFormatter(logging.Formatter):
    """结构化日志格式化器"""
    
    def __init__(self, format_type: LogFormat = LogFormat.JSON):
        super().__init__()
        self.format_type = format_type
    
    def format(self, record: logging.LogRecord) -> str:
        """格式化日志记录"""
        # 创建结构化日志条目
        log_entry = LogEntry(
            timestamp=datetime.fromtimestamp(record.created).isoformat(),
            level=record.levelname,
            message=record.getMessage(),
            module=record.module,
            function=record.funcName,
            line_number=record.lineno,
            thread_id=str(record.thread),
            process_id=record.process,
            extra_data=getattr(record, 'extra_data', {})
        )
        
        if self.format_type == LogFormat.JSON:
            return log_entry.to_json()
        elif self.format_type == LogFormat.STRUCTURED:
            return self._format_structured(log_entry)
        else:
            return self._format_text(log_entry)
    
    def _format_text(self, entry: LogEntry) -> str:
        """格式化为文本"""
        base_format = f"{entry.timestamp} [{entry.level}] {entry.module}.{entry.function}:{entry.line_number} - {entry.message}"
        
        if entry.extra_data:
            extra_str = ", ".join([f"{k}={v}" for k, v in entry.extra_data.items()])
            base_format += f" | {extra_str}"
        
        return base_format
    
    def _format_structured(self, entry: LogEntry) -> str:
        """格式化为结构化文本"""
        lines = [
            f"[{entry.timestamp}] {entry.level}",
            f"Location: {entry.module}.{entry.function}:{entry.line_number}",
            f"Message: {entry.message}",
            f"Thread: {entry.thread_id}, Process: {entry.process_id}"
        ]
        
        if entry.extra_data:
            lines.append("Extra Data:")
            for key, value in entry.extra_data.items():
                lines.append(f"  {key}: {value}")
        
        return "\n".join(lines) + "\n" + "-" * 50


class EnhancedLogger:
    """增强版日志器"""
    
    def __init__(self, name: str = "backup_tool", config: Dict[str, Any] = None):
        """初始化增强版日志器"""
        self.name = name
        self.config = config or {}
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
        
        # 清除现有的处理器
        self.logger.handlers.clear()
        
        # 配置日志器
        self._setup_logger()
        
        # 性能统计
        self.stats = {
            "total_logs": 0,
            "logs_by_level": {level.value: 0 for level in LogLevel},
            "start_time": time.time()
        }
        
        # 线程锁
        self._lock = threading.Lock()
    
    def _setup_logger(self):
        """设置日志器"""
        # 获取配置
        log_level = self.config.get("log_level", "INFO")
        log_format = LogFormat(self.config.get("log_format", "text"))
        log_file = self.config.get("log_file", "backup.log")
        max_file_size = self.config.get("max_log_size_mb", 10) * 1024 * 1024
        backup_count = self.config.get("log_backup_count", 5)
        enable_console = self.config.get("enable_console_log", True)
        enable_file = self.config.get("enable_file_log", True)
        
        # 设置日志级别
        self.logger.setLevel(getattr(logging, log_level.upper()))
        
        # 创建格式化器
        formatter = StructuredFormatter(log_format)
        
        # 控制台处理器
        if enable_console:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            console_handler.setLevel(getattr(logging, log_level.upper()))
            self.logger.addHandler(console_handler)
        
        # 文件处理器（带轮转）
        if enable_file:
            # 确保日志目录存在
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 使用RotatingFileHandler实现日志轮转
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=max_file_size,
                backupCount=backup_count,
                encoding='utf-8'
            )
            file_handler.setFormatter(formatter)
            file_handler.setLevel(getattr(logging, log_level.upper()))
            self.logger.addHandler(file_handler)
        
        # 错误日志单独文件
        if enable_file and self.config.get("separate_error_log", True):
            error_log_file = log_path.parent / f"{log_path.stem}_error{log_path.suffix}"
            error_handler = logging.handlers.RotatingFileHandler(
                str(error_log_file),
                maxBytes=max_file_size,
                backupCount=backup_count,
                encoding='utf-8'
            )
            error_handler.setFormatter(formatter)
            error_handler.setLevel(logging.ERROR)
            self.logger.addHandler(error_handler)
    
    def _log_with_extra(self, level: str, message: str, extra_data: Dict[str, Any] = None):
        """带额外数据的日志记录"""
        with self._lock:
            self.stats["total_logs"] += 1
            self.stats["logs_by_level"][level] += 1
        
        # 创建日志记录
        record = self.logger.makeRecord(
            name=self.logger.name,
            level=getattr(logging, level),
            fn="",
            lno=0,
            msg=message,
            args=(),
            exc_info=None
        )
        
        # 添加额外数据
        if extra_data:
            record.extra_data = extra_data
        
        # 获取调用者信息
        import inspect
        frame = inspect.currentframe()
        try:
            # 向上查找调用者（跳过当前方法和公共日志方法）
            caller_frame = frame.f_back.f_back
            if caller_frame:
                record.pathname = caller_frame.f_code.co_filename
                record.filename = os.path.basename(record.pathname)
                record.module = os.path.splitext(record.filename)[0]
                record.funcName = caller_frame.f_code.co_name
                record.lineno = caller_frame.f_lineno
        finally:
            del frame
        
        self.logger.handle(record)
    
    def debug(self, message: str, **kwargs):
        """调试日志"""
        self._log_with_extra("DEBUG", message, kwargs)
    
    def info(self, message: str, **kwargs):
        """信息日志"""
        self._log_with_extra("INFO", message, kwargs)
    
    def warning(self, message: str, **kwargs):
        """警告日志"""
        self._log_with_extra("WARNING", message, kwargs)
    
    def error(self, message: str, **kwargs):
        """错误日志"""
        self._log_with_extra("ERROR", message, kwargs)
    
    def critical(self, message: str, **kwargs):
        """严重错误日志"""
        self._log_with_extra("CRITICAL", message, kwargs)
    
    def log_operation(self, operation: str, status: str, **kwargs):
        """记录操作日志"""
        extra_data = {
            "operation": operation,
            "status": status,
            **kwargs
        }
        
        if status.lower() in ["success", "completed", "ok"]:
            self.info(f"操作完成: {operation}", **extra_data)
        elif status.lower() in ["failed", "error", "exception"]:
            self.error(f"操作失败: {operation}", **extra_data)
        else:
            self.info(f"操作状态: {operation} - {status}", **extra_data)
    
    def log_performance(self, operation: str, duration: float, **kwargs):
        """记录性能日志"""
        extra_data = {
            "operation": operation,
            "duration_seconds": duration,
            "performance": True,
            **kwargs
        }
        
        if duration > 10:  # 超过10秒的操作记录为警告
            self.warning(f"慢操作: {operation} 耗时 {duration:.2f}秒", **extra_data)
        else:
            self.info(f"操作完成: {operation} 耗时 {duration:.2f}秒", **extra_data)
    
    def log_file_operation(self, operation: str, file_path: str, status: str, **kwargs):
        """记录文件操作日志"""
        extra_data = {
            "operation": operation,
            "file_path": file_path,
            "status": status,
            "file_operation": True,
            **kwargs
        }
        
        message = f"文件{operation}: {file_path} - {status}"
        
        if status.lower() in ["success", "completed", "copied", "created"]:
            self.info(message, **extra_data)
        elif status.lower() in ["failed", "error", "skipped"]:
            self.warning(message, **extra_data)
        else:
            self.info(message, **extra_data)
    
    def log_backup_progress(self, current: int, total: int, **kwargs):
        """记录备份进度日志"""
        percentage = (current / total * 100) if total > 0 else 0
        extra_data = {
            "current": current,
            "total": total,
            "percentage": percentage,
            "progress": True,
            **kwargs
        }
        
        self.info(f"备份进度: {current}/{total} ({percentage:.1f}%)", **extra_data)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取日志统计信息"""
        with self._lock:
            runtime = time.time() - self.stats["start_time"]
            return {
                **self.stats,
                "runtime_seconds": runtime,
                "logs_per_second": self.stats["total_logs"] / runtime if runtime > 0 else 0
            }
    
    def reset_stats(self):
        """重置统计信息"""
        with self._lock:
            self.stats = {
                "total_logs": 0,
                "logs_by_level": {level.value: 0 for level in LogLevel},
                "start_time": time.time()
            }
    
    def set_level(self, level: Union[str, LogLevel]):
        """设置日志级别"""
        if isinstance(level, LogLevel):
            level = level.value
        
        self.logger.setLevel(getattr(logging, level.upper()))
        
        # 更新所有处理器的级别
        for handler in self.logger.handlers:
            handler.setLevel(getattr(logging, level.upper()))
    
    def add_file_handler(self, file_path: str, level: str = "INFO", 
                        max_size_mb: int = 10, backup_count: int = 5):
        """添加文件处理器"""
        log_path = Path(file_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        handler = logging.handlers.RotatingFileHandler(
            file_path,
            maxBytes=max_size_mb * 1024 * 1024,
            backupCount=backup_count,
            encoding='utf-8'
        )
        
        formatter = StructuredFormatter(LogFormat(self.config.get("log_format", "text")))
        handler.setFormatter(formatter)
        handler.setLevel(getattr(logging, level.upper()))
        
        self.logger.addHandler(handler)
    
    def close(self):
        """关闭日志器"""
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)


class LoggerManager:
    """日志器管理器"""
    
    _instances = {}
    _lock = threading.Lock()
    
    @classmethod
    def get_logger(cls, name: str = "backup_tool", config: Dict[str, Any] = None) -> EnhancedLogger:
        """获取日志器实例（单例模式）"""
        with cls._lock:
            if name not in cls._instances:
                cls._instances[name] = EnhancedLogger(name, config)
            return cls._instances[name]
    
    @classmethod
    def configure_all_loggers(cls, config: Dict[str, Any]):
        """配置所有日志器"""
        with cls._lock:
            for logger in cls._instances.values():
                logger.config.update(config)
                logger._setup_logger()
    
    @classmethod
    def get_all_stats(cls) -> Dict[str, Dict[str, Any]]:
        """获取所有日志器的统计信息"""
        with cls._lock:
            return {name: logger.get_stats() for name, logger in cls._instances.items()}
    
    @classmethod
    def close_all(cls):
        """关闭所有日志器"""
        with cls._lock:
            for logger in cls._instances.values():
                logger.close()
            cls._instances.clear()


# 便捷函数
def get_logger(name: str = "backup_tool", config: Dict[str, Any] = None) -> EnhancedLogger:
    """获取日志器实例"""
    return LoggerManager.get_logger(name, config)


# 性能监控装饰器
def log_performance(logger: EnhancedLogger = None, operation_name: str = None):
    """性能监控装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            nonlocal logger, operation_name
            
            if logger is None:
                logger = get_logger()
            
            if operation_name is None:
                operation_name = f"{func.__module__}.{func.__name__}"
            
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                logger.log_performance(operation_name, duration, status="success")
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.log_performance(operation_name, duration, status="failed", error=str(e))
                raise
        
        return wrapper
    return decorator


if __name__ == "__main__":
    # 测试代码
    config = {
        "log_level": "DEBUG",
        "log_format": "json",
        "log_file": "test_enhanced.log",
        "max_log_size_mb": 1,
        "log_backup_count": 3,
        "enable_console_log": True,
        "enable_file_log": True,
        "separate_error_log": True
    }
    
    logger = get_logger("test", config)
    
    # 测试各种日志类型
    logger.info("测试信息日志", user="test_user", action="login")
    logger.warning("测试警告日志", reason="disk_space_low")
    logger.error("测试错误日志", error_code=500, details="connection_failed")
    
    # 测试操作日志
    logger.log_operation("文件复制", "success", source="/tmp/test.txt", target="/backup/test.txt")
    
    # 测试性能日志
    logger.log_performance("数据库查询", 2.5, query="SELECT * FROM files")
    
    # 测试文件操作日志
    logger.log_file_operation("复制", "/tmp/test.txt", "success", size_bytes=1024)
    
    # 显示统计信息
    print("日志统计:", logger.get_stats())