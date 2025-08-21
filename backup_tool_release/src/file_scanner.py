#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件扫描模块
用于递归遍历目录，扫描所有文件包括隐藏文件
"""

import os
import fnmatch
from pathlib import Path
from typing import List, Generator, Set, Optional
from dataclasses import dataclass

@dataclass
class ScanResult:
    """扫描结果数据类"""
    total_files: int = 0
    total_size: int = 0
    skipped_files: int = 0
    error_files: int = 0
    scanned_directories: int = 0
    files: List[str] = None
    
    def __post_init__(self):
        if self.files is None:
            self.files = []
    
    def add_file(self, file_path: str, file_size: int = 0):
        """添加文件到结果"""
        self.files.append(file_path)
        self.total_files += 1
        self.total_size += file_size
    
    def add_skipped_file(self):
        """添加跳过的文件计数"""
        self.skipped_files += 1
    
    def add_error_file(self):
        """添加错误文件计数"""
        self.error_files += 1
    
    def add_directory(self):
        """添加扫描的目录计数"""
        self.scanned_directories += 1
    
    def get_total_size_mb(self) -> float:
        """获取总大小（MB）"""
        return round(self.total_size / (1024 * 1024), 2)

class FileScanner:
    """文件扫描器类"""
    
    def __init__(self, 
                 include_hidden: bool = True,
                 exclude_extensions: List[str] = None,
                 exclude_directories: List[str] = None,
                 max_file_size_mb: Optional[int] = None):
        """
        初始化文件扫描器
        
        Args:
            include_hidden: 是否包含隐藏文件
            exclude_extensions: 排除的文件扩展名列表
            exclude_directories: 排除的目录名列表
            max_file_size_mb: 最大文件大小限制（MB）
        """
        self.include_hidden = include_hidden
        self.exclude_extensions = exclude_extensions or []
        self.exclude_directories = exclude_directories or []
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024 if max_file_size_mb else None
        
        # 标准化扩展名（确保以.开头）
        self.exclude_extensions = [ext if ext.startswith('.') else f'.{ext}' 
                                 for ext in self.exclude_extensions]
    
    def is_hidden_file(self, path: str) -> bool:
        """检查是否为隐藏文件或目录"""
        name = os.path.basename(path)
        return name.startswith('.')
    
    def should_exclude_file(self, file_path: str) -> tuple[bool, str]:
        """检查文件是否应该被排除
        
        Returns:
            tuple[bool, str]: (是否排除, 排除原因)
        """
        file_name = os.path.basename(file_path)
        
        # 检查隐藏文件
        if not self.include_hidden and self.is_hidden_file(file_path):
            return True, "隐藏文件"
        
        # 检查文件扩展名
        _, ext = os.path.splitext(file_name.lower())
        if ext in [e.lower() for e in self.exclude_extensions]:
            return True, f"排除扩展名: {ext}"
        
        # 检查文件大小
        if self.max_file_size_bytes:
            try:
                file_size = os.path.getsize(file_path)
                if file_size > self.max_file_size_bytes:
                    return True, f"文件过大: {round(file_size / (1024 * 1024), 2)} MB"
            except OSError:
                pass
        
        return False, ""
    
    def should_exclude_directory(self, dir_path: str) -> tuple[bool, str]:
        """检查目录是否应该被排除
        
        Returns:
            tuple[bool, str]: (是否排除, 排除原因)
        """
        dir_name = os.path.basename(dir_path)
        
        # 检查隐藏目录
        if not self.include_hidden and self.is_hidden_file(dir_path):
            return True, "隐藏目录"
        
        # 检查排除的目录名
        if dir_name in self.exclude_directories:
            return True, f"排除目录: {dir_name}"
        
        # 检查通配符匹配
        for pattern in self.exclude_directories:
            if fnmatch.fnmatch(dir_name, pattern):
                return True, f"匹配排除模式: {pattern}"
        
        return False, ""
    
    def scan_directory(self, directory: str, 
                      progress_callback=None,
                      error_callback=None) -> ScanResult:
        """扫描目录
        
        Args:
            directory: 要扫描的目录路径
            progress_callback: 进度回调函数 callback(current_file, total_processed)
            error_callback: 错误回调函数 callback(error_msg, file_path)
        
        Returns:
            ScanResult: 扫描结果
        """
        result = ScanResult()
        
        if not os.path.exists(directory):
            if error_callback:
                error_callback(f"目录不存在: {directory}", directory)
            return result
        
        if not os.path.isdir(directory):
            if error_callback:
                error_callback(f"路径不是目录: {directory}", directory)
            return result
        
        try:
            for file_path in self._walk_directory(directory, result, error_callback):
                # 检查是否应该排除文件
                should_exclude, reason = self.should_exclude_file(file_path)
                if should_exclude:
                    result.add_skipped_file()
                    if error_callback:
                        error_callback(f"跳过文件 ({reason}): {file_path}", file_path)
                    continue
                
                # 获取文件大小
                try:
                    file_size = os.path.getsize(file_path)
                    result.add_file(file_path, file_size)
                    
                    if progress_callback:
                        progress_callback(file_path, result.total_files)
                        
                except OSError as e:
                    result.add_error_file()
                    if error_callback:
                        error_callback(f"获取文件大小失败: {e}", file_path)
        
        except Exception as e:
            if error_callback:
                error_callback(f"扫描目录时发生错误: {e}", directory)
        
        return result
    
    def _walk_directory(self, directory: str, result: ScanResult, error_callback=None) -> Generator[str, None, None]:
        """递归遍历目录"""
        try:
            result.add_directory()
            
            # 获取目录内容
            try:
                entries = os.listdir(directory)
            except PermissionError as e:
                if error_callback:
                    error_callback(f"权限不足，无法访问目录: {e}", directory)
                return
            except OSError as e:
                if error_callback:
                    error_callback(f"读取目录失败: {e}", directory)
                return
            
            # 分离文件和目录
            files = []
            directories = []
            
            for entry in entries:
                entry_path = os.path.join(directory, entry)
                
                try:
                    if os.path.isfile(entry_path):
                        files.append(entry_path)
                    elif os.path.isdir(entry_path):
                        directories.append(entry_path)
                except OSError as e:
                    if error_callback:
                        error_callback(f"检查路径类型失败: {e}", entry_path)
                    continue
            
            # 先处理文件
            for file_path in sorted(files):
                yield file_path
            
            # 再递归处理子目录
            for dir_path in sorted(directories):
                should_exclude, reason = self.should_exclude_directory(dir_path)
                if should_exclude:
                    if error_callback:
                        error_callback(f"跳过目录 ({reason}): {dir_path}", dir_path)
                    continue
                
                # 递归扫描子目录
                yield from self._walk_directory(dir_path, result, error_callback)
                
        except Exception as e:
            if error_callback:
                error_callback(f"遍历目录时发生错误: {e}", directory)
    
    def get_file_list(self, directory: str) -> List[str]:
        """获取目录下所有文件列表（简化版本）"""
        result = self.scan_directory(directory)
        return result.files
    
    def count_files(self, directory: str) -> int:
        """统计目录下文件数量"""
        result = self.scan_directory(directory)
        return result.total_files
    
    def print_scan_summary(self, result: ScanResult, directory: str):
        """打印扫描摘要"""
        print(f"\n扫描完成: {directory}")
        print(f"扫描目录数: {result.scanned_directories}")
        print(f"找到文件数: {result.total_files}")
        print(f"跳过文件数: {result.skipped_files}")
        print(f"错误文件数: {result.error_files}")
        print(f"总文件大小: {result.get_total_size_mb()} MB")


if __name__ == "__main__":
    # 测试文件扫描器
    scanner = FileScanner(
        include_hidden=True,
        exclude_extensions=['.tmp', '.temp', '.log'],
        exclude_directories=['.git', '__pycache__', 'node_modules']
    )
    
    # 扫描当前目录
    test_dir = os.getcwd()
    print(f"扫描目录: {test_dir}")
    
    def progress_callback(file_path, count):
        if count % 100 == 0:  # 每100个文件显示一次进度
            print(f"已处理 {count} 个文件...")
    
    def error_callback(error_msg, file_path):
        print(f"错误: {error_msg}")
    
    result = scanner.scan_directory(test_dir, progress_callback, error_callback)
    scanner.print_scan_summary(result, test_dir)