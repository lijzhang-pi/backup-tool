#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强版文件扫描器 - 内存优化版本
支持流式处理和生成器模式，减少大目录扫描时的内存使用
"""

import os
import stat
from pathlib import Path
from typing import Iterator, Optional, Set, List
from dataclasses import dataclass
from file_scanner import ScanResult


@dataclass
class StreamingScanResult:
    """流式扫描结果"""
    total_files: int = 0
    total_size: int = 0
    scanned_files: int = 0
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class EnhancedFileScanner:
    """增强版文件扫描器 - 内存优化"""
    
    def __init__(self, exclude_extensions: Optional[Set[str]] = None,
                 exclude_directories: Optional[Set[str]] = None,
                 backup_hidden_files: bool = True,
                 chunk_size: int = 1000):
        """
        初始化扫描器
        
        Args:
            exclude_extensions: 排除的文件扩展名
            exclude_directories: 排除的目录名
            backup_hidden_files: 是否备份隐藏文件
            chunk_size: 每次处理的文件数量
        """
        self.exclude_extensions = exclude_extensions or set()
        self.exclude_directories = exclude_directories or set()
        self.backup_hidden_files = backup_hidden_files
        self.chunk_size = chunk_size
    
    def _should_exclude_file(self, file_path: Path) -> bool:
        """检查文件是否应该被排除"""
        # 检查隐藏文件
        if not self.backup_hidden_files and file_path.name.startswith('.'):
            return True
        
        # 检查文件扩展名
        if file_path.suffix.lower() in self.exclude_extensions:
            return True
        
        return False
    
    def _should_exclude_directory(self, dir_path: Path) -> bool:
        """检查目录是否应该被排除"""
        # 检查隐藏目录
        if not self.backup_hidden_files and dir_path.name.startswith('.'):
            return True
        
        # 检查排除的目录名
        if dir_path.name in self.exclude_directories:
            return True
        
        return False
    
    def scan_files_streaming(self, source_dir: str) -> Iterator[Path]:
        """
        流式扫描文件，返回生成器以节省内存
        
        Args:
            source_dir: 源目录路径
            
        Yields:
            Path: 文件路径
        """
        source_path = Path(source_dir)
        
        if not source_path.exists():
            raise FileNotFoundError(f"源目录不存在: {source_dir}")
        
        if not source_path.is_dir():
            raise NotADirectoryError(f"路径不是目录: {source_dir}")
        
        try:
            for root, dirs, files in os.walk(source_path):
                root_path = Path(root)
                
                # 过滤目录（就地修改dirs列表以控制os.walk的行为）
                dirs[:] = [d for d in dirs if not self._should_exclude_directory(root_path / d)]
                
                # 生成文件路径
                for file_name in files:
                    file_path = root_path / file_name
                    
                    if not self._should_exclude_file(file_path):
                        yield file_path
        
        except PermissionError as e:
            raise PermissionError(f"权限不足，无法访问目录: {e}")
        except Exception as e:
            raise Exception(f"扫描目录时发生错误: {e}")
    
    def scan_files_chunked(self, source_dir: str) -> Iterator[List[Path]]:
        """
        分块扫描文件，返回文件路径列表的生成器
        
        Args:
            source_dir: 源目录路径
            
        Yields:
            List[Path]: 文件路径列表（每块最多chunk_size个文件）
        """
        chunk = []
        
        for file_path in self.scan_files_streaming(source_dir):
            chunk.append(file_path)
            
            if len(chunk) >= self.chunk_size:
                yield chunk
                chunk = []
        
        # 返回最后一块（如果有剩余文件）
        if chunk:
            yield chunk
    
    def get_directory_stats(self, source_dir: str) -> StreamingScanResult:
        """
        获取目录统计信息（内存友好版本）
        
        Args:
            source_dir: 源目录路径
            
        Returns:
            StreamingScanResult: 扫描统计结果
        """
        result = StreamingScanResult()
        
        try:
            for file_path in self.scan_files_streaming(source_dir):
                try:
                    file_stat = file_path.stat()
                    result.total_files += 1
                    result.total_size += file_stat.st_size
                    result.scanned_files += 1
                    
                except (OSError, PermissionError) as e:
                    result.errors.append(f"无法访问文件 {file_path}: {e}")
                    
        except Exception as e:
            result.errors.append(f"扫描目录时发生错误: {e}")
        
        return result
    
    def scan_with_progress(self, source_dir: str, progress_callback=None) -> ScanResult:
        """
        带进度回调的扫描（兼容原有接口）
        
        Args:
            source_dir: 源目录路径
            progress_callback: 进度回调函数
            
        Returns:
            ScanResult: 扫描结果
        """
        files = []
        total_size = 0
        errors = []
        processed = 0
        
        try:
            # 首先快速统计总文件数（用于进度显示）
            stats = self.get_directory_stats(source_dir)
            total_files = stats.total_files
            
            # 重新扫描并收集详细信息
            for file_path in self.scan_files_streaming(source_dir):
                try:
                    file_stat = file_path.stat()
                    files.append(file_path)
                    total_size += file_stat.st_size
                    processed += 1
                    
                    # 调用进度回调
                    if progress_callback and total_files > 0:
                        progress = (processed / total_files) * 100
                        progress_callback(progress, processed, total_files)
                        
                except (OSError, PermissionError) as e:
                    errors.append(f"无法访问文件 {file_path}: {e}")
                    
        except Exception as e:
            errors.append(f"扫描目录时发生错误: {e}")
        
        return ScanResult(
            files=files,
            total_files=len(files),
            total_size=total_size,
            errors=errors
        )
    
    def estimate_directory_size(self, source_dir: str, sample_ratio: float = 0.1) -> int:
        """
        估算目录大小（采样方式，用于大目录的快速估算）
        
        Args:
            source_dir: 源目录路径
            sample_ratio: 采样比例（0.1表示采样10%的文件）
            
        Returns:
            int: 估算的总大小（字节）
        """
        if not 0 < sample_ratio <= 1:
            raise ValueError("采样比例必须在0和1之间")
        
        sample_size = 0
        sample_count = 0
        total_count = 0
        
        try:
            for file_path in self.scan_files_streaming(source_dir):
                total_count += 1
                
                # 按比例采样
                if total_count % int(1 / sample_ratio) == 0:
                    try:
                        file_stat = file_path.stat()
                        sample_size += file_stat.st_size
                        sample_count += 1
                    except (OSError, PermissionError):
                        pass
            
            # 根据采样结果估算总大小
            if sample_count > 0:
                avg_file_size = sample_size / sample_count
                estimated_total_size = int(avg_file_size * total_count)
                return estimated_total_size
            else:
                return 0
                
        except Exception:
            return 0