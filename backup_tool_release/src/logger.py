#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志记录和进度显示模块
提供备份过程的日志记录和进度显示功能
"""

import os
import sys
import time
import logging
from datetime import datetime
from typing import Optional, TextIO
from dataclasses import dataclass
from threading import Lock

@dataclass
class ProgressInfo:
    """进度信息"""
    current: int = 0
    total: int = 0
    current_file: str = ""
    start_time: float = 0.0
    bytes_processed: int = 0
    bytes_total: int = 0
    
    def get_percentage(self) -> float:
        """获取百分比"""
        if self.total <= 0:
            return 0.0
        return min(100.0, (self.current / self.total) * 100)
    
    def get_elapsed_time(self) -> float:
        """获取已用时间"""
        return time.time() - self.start_time if self.start_time > 0 else 0.0
    
    def get_eta(self) -> float:
        """估算剩余时间"""
        elapsed = self.get_elapsed_time()
        if elapsed <= 0 or self.current <= 0:
            return 0.0
        
        rate = self.current / elapsed
        remaining = self.total - self.current
        return remaining / rate if rate > 0 else 0.0
    
    def get_speed_mbps(self) -> float:
        """获取处理速度（MB/s）"""
        elapsed = self.get_elapsed_time()
        if elapsed <= 0:
            return 0.0
        
        mb_processed = self.bytes_processed / (1024 * 1024)
        return mb_processed / elapsed

class ProgressBar:
    """进度条显示器"""
    
    def __init__(self, width: int = 50, show_percentage: bool = True, 
                 show_eta: bool = True, show_speed: bool = True):
        self.width = width
        self.show_percentage = show_percentage
        self.show_eta = show_eta
        self.show_speed = show_speed
        self.last_update = 0.0
        self.update_interval = 0.1  # 更新间隔（秒）
        self._lock = Lock()
    
    def format_time(self, seconds: float) -> str:
        """格式化时间显示"""
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            return f"{seconds//60:.0f}m{seconds%60:.0f}s"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours:.0f}h{minutes:.0f}m"
    
    def format_size(self, bytes_size: int) -> str:
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_size < 1024.0:
                return f"{bytes_size:.1f}{unit}"
            bytes_size /= 1024.0
        return f"{bytes_size:.1f}PB"
    
    def draw(self, progress: ProgressInfo, force_update: bool = False):
        """绘制进度条"""
        current_time = time.time()
        
        # 限制更新频率
        if not force_update and current_time - self.last_update < self.update_interval:
            return
        
        with self._lock:
            self.last_update = current_time
            
            # 计算进度条
            percentage = progress.get_percentage()
            filled_width = int(self.width * percentage / 100)
            bar = '█' * filled_width + '░' * (self.width - filled_width)
            
            # 构建显示字符串
            parts = [f"\r[{bar}]"]
            
            if self.show_percentage:
                parts.append(f" {percentage:.1f}%")
            
            parts.append(f" {progress.current}/{progress.total}")
            
            if self.show_speed and progress.bytes_processed > 0:
                speed = progress.get_speed_mbps()
                parts.append(f" {speed:.1f}MB/s")
            
            if self.show_eta and progress.current > 0:
                eta = progress.get_eta()
                elapsed = progress.get_elapsed_time()
                parts.append(f" 已用:{self.format_time(elapsed)}")
                if eta > 0:
                    parts.append(f" 剩余:{self.format_time(eta)}")
            
            # 显示当前文件（截断长路径）
            if progress.current_file:
                max_filename_len = 40
                filename = os.path.basename(progress.current_file)
                if len(filename) > max_filename_len:
                    filename = filename[:max_filename_len-3] + "..."
                parts.append(f" | {filename}")
            
            # 输出进度条
            line = ''.join(parts)
            # 清除行尾多余字符
            terminal_width = os.get_terminal_size().columns if hasattr(os, 'get_terminal_size') else 80
            if len(line) < terminal_width:
                line += ' ' * (terminal_width - len(line) - 1)
            
            print(line[:terminal_width-1], end='', flush=True)
    
    def finish(self, progress: ProgressInfo):
        """完成进度条显示"""
        self.draw(progress, force_update=True)
        print()  # 换行

class BackupLogger:
    """备份日志记录器"""
    
    def __init__(self, log_file: str = "backup.log", 
                 max_log_size_mb: int = 10,
                 backup_count: int = 5,
                 console_level: int = logging.INFO,
                 file_level: int = logging.DEBUG):
        """
        初始化日志记录器
        
        Args:
            log_file: 日志文件路径
            max_log_size_mb: 最大日志文件大小（MB）
            backup_count: 保留的日志文件数量
            console_level: 控制台日志级别
            file_level: 文件日志级别
        """
        self.log_file = log_file
        self.max_log_size_bytes = max_log_size_mb * 1024 * 1024
        self.backup_count = backup_count
        
        # 创建日志记录器
        self.logger = logging.getLogger('backup_logger')
        self.logger.setLevel(logging.DEBUG)
        
        # 清除现有处理器
        self.logger.handlers.clear()
        
        # 创建格式器
        file_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_formatter = logging.Formatter(
            '%(levelname)s: %(message)s'
        )
        
        # 文件处理器（带轮转）
        from logging.handlers import RotatingFileHandler
        file_handler = RotatingFileHandler(
            log_file, 
            maxBytes=self.max_log_size_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(file_level)
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
        
        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(console_level)
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # 记录启动信息
        self.info(f"备份日志系统启动 - 日志文件: {log_file}")
    
    def debug(self, message: str):
        """调试信息"""
        self.logger.debug(message)
    
    def info(self, message: str):
        """一般信息"""
        self.logger.info(message)
    
    def warning(self, message: str):
        """警告信息"""
        self.logger.warning(message)
    
    def error(self, message: str):
        """错误信息"""
        self.logger.error(message)
    
    def critical(self, message: str):
        """严重错误"""
        self.logger.critical(message)
    
    def log_backup_start(self, source_dir: str, target_dir: str):
        """记录备份开始"""
        self.info("=" * 60)
        self.info(f"备份任务开始")
        self.info(f"源目录: {source_dir}")
        self.info(f"目标目录: {target_dir}")
        self.info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.info("=" * 60)
    
    def log_backup_end(self, stats: dict):
        """记录备份结束"""
        self.info("=" * 60)
        self.info(f"备份任务完成")
        self.info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self.info(f"总文件数: {stats.get('total_files', 0)}")
        self.info(f"成功备份: {stats.get('success_count', 0)}")
        self.info(f"跳过文件: {stats.get('skipped_count', 0)}")
        self.info(f"失败文件: {stats.get('error_count', 0)}")
        self.info(f"总大小: {stats.get('total_size_mb', 0):.2f} MB")
        self.info(f"耗时: {stats.get('total_time', 0):.2f} 秒")
        self.info("=" * 60)
    
    def log_file_operation(self, operation: str, source: str, target: str = "", 
                          result: str = "SUCCESS", error: str = ""):
        """记录文件操作"""
        message = f"{operation}: {source}"
        if target:
            message += f" -> {target}"
        message += f" [{result}]"
        if error:
            message += f" - {error}"
        
        if result == "SUCCESS":
            self.debug(message)
        elif result == "SKIPPED":
            self.debug(message)
        else:
            self.warning(message)
    
    def log_scan_progress(self, current: int, total: int, current_dir: str):
        """记录扫描进度"""
        if current % 1000 == 0:  # 每1000个文件记录一次
            self.debug(f"扫描进度: {current}/{total} - 当前目录: {current_dir}")
    
    def log_disk_space_warning(self, available_mb: float, required_mb: float):
        """记录磁盘空间警告"""
        self.warning(f"磁盘空间不足警告: 可用 {available_mb:.2f} MB, 需要 {required_mb:.2f} MB")
    
    def log_error_summary(self, errors: list):
        """记录错误摘要"""
        if not errors:
            return
        
        self.error(f"发现 {len(errors)} 个错误:")
        for i, error in enumerate(errors[:10], 1):  # 只显示前10个错误
            self.error(f"  {i}. {error}")
        
        if len(errors) > 10:
            self.error(f"  ... 还有 {len(errors) - 10} 个错误未显示")

class BackupProgressManager:
    """备份进度管理器"""
    
    def __init__(self, logger: BackupLogger, show_progress_bar: bool = True):
        self.logger = logger
        self.show_progress_bar = show_progress_bar
        self.progress_bar = ProgressBar() if show_progress_bar else None
        self.progress = ProgressInfo()
        self.errors = []
    
    def start_backup(self, total_files: int, total_bytes: int = 0):
        """开始备份"""
        self.progress = ProgressInfo(
            total=total_files,
            start_time=time.time(),
            bytes_total=total_bytes
        )
        self.errors.clear()
    
    def update_progress(self, current_file: str, bytes_processed: int = 0):
        """更新进度"""
        self.progress.current += 1
        self.progress.current_file = current_file
        self.progress.bytes_processed += bytes_processed
        
        if self.progress_bar:
            self.progress_bar.draw(self.progress)
    
    def add_error(self, error_message: str):
        """添加错误"""
        self.errors.append(error_message)
        self.logger.error(error_message)
    
    def finish_backup(self) -> dict:
        """完成备份"""
        if self.progress_bar:
            self.progress_bar.finish(self.progress)
        
        # 返回统计信息
        total_time = self.progress.get_elapsed_time()
        return {
            'total_files': self.progress.total,
            'processed_files': self.progress.current,
            'total_size_mb': self.progress.bytes_total / (1024 * 1024),
            'processed_size_mb': self.progress.bytes_processed / (1024 * 1024),
            'total_time': total_time,
            'average_speed_mbps': self.progress.get_speed_mbps(),
            'error_count': len(self.errors)
        }


if __name__ == "__main__":
    # 测试日志和进度显示
    logger = BackupLogger("test_backup.log")
    progress_manager = BackupProgressManager(logger)
    
    # 模拟备份过程
    logger.log_backup_start("/Users/test/Downloads", "/Volumes/Backup")
    
    progress_manager.start_backup(100, 1024*1024*100)  # 100个文件，100MB
    
    for i in range(100):
        time.sleep(0.05)  # 模拟处理时间
        progress_manager.update_progress(f"file_{i}.txt", 1024*1024)
        
        if i % 20 == 0:
            logger.log_file_operation("COPY", f"file_{i}.txt", f"backup/file_{i}.txt")
    
    stats = progress_manager.finish_backup()
    logger.log_backup_end(stats)
    
    print("\n测试完成！")