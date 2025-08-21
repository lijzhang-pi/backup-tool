#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强版文件复制模块
支持多线程、异步操作和性能优化
"""

import os
import shutil
import hashlib
import time
import threading
import concurrent.futures
from pathlib import Path
from typing import Optional, Callable, Tuple, List, Dict
from dataclasses import dataclass
from enum import Enum
from queue import Queue, Empty
import asyncio
from concurrent.futures import ThreadPoolExecutor

from file_copier import CopyResult, CopyOperation

@dataclass
class BatchCopyResult:
    """批量复制结果"""
    total_files: int = 0
    successful_files: int = 0
    failed_files: int = 0
    skipped_files: int = 0
    total_bytes: int = 0
    copied_bytes: int = 0
    total_time: float = 0.0
    operations: List[CopyOperation] = None
    
    def __post_init__(self):
        if self.operations is None:
            self.operations = []
    
    def add_operation(self, operation: CopyOperation):
        """添加操作结果"""
        self.operations.append(operation)
        self.total_files += 1
        
        if operation.result == CopyResult.SUCCESS:
            self.successful_files += 1
            self.copied_bytes += operation.bytes_copied
        elif operation.result == CopyResult.SKIPPED:
            self.skipped_files += 1
        else:
            self.failed_files += 1
    
    def get_success_rate(self) -> float:
        """获取成功率"""
        if self.total_files == 0:
            return 0.0
        return (self.successful_files / self.total_files) * 100
    
    def get_average_speed_mbps(self) -> float:
        """获取平均速度（MB/s）"""
        if self.total_time <= 0:
            return 0.0
        return (self.copied_bytes / (1024 * 1024)) / self.total_time

class EnhancedFileCopier:
    """增强版文件复制器"""
    
    def __init__(self, 
                 buffer_size: int = 1024 * 1024,  # 1MB缓冲区
                 max_workers: int = 4,
                 max_retries: int = 3,
                 retry_delay: float = 1.0,
                 verify_copy: bool = False,
                 preserve_timestamps: bool = True,
                 progress_callback: Optional[Callable] = None):
        """
        初始化增强版文件复制器
        
        Args:
            buffer_size: 缓冲区大小（字节）
            max_workers: 最大工作线程数
            max_retries: 最大重试次数
            retry_delay: 重试延迟（秒）
            verify_copy: 是否验证复制
            preserve_timestamps: 是否保持时间戳
            progress_callback: 进度回调函数
        """
        self.buffer_size = buffer_size
        self.max_workers = max_workers
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.verify_copy = verify_copy
        self.preserve_timestamps = preserve_timestamps
        self.progress_callback = progress_callback
        
        # 线程安全的统计信息
        self._stats_lock = threading.Lock()
        self._total_bytes_copied = 0
        self._files_processed = 0
    
    def _copy_file_optimized(self, source_path: str, target_path: str) -> CopyOperation:
        """优化的单文件复制"""
        start_time = time.time()
        operation = CopyOperation(
            source_path=source_path,
            target_path=target_path,
            result=CopyResult.ERROR
        )
        
        try:
            # 检查源文件
            if not os.path.exists(source_path):
                operation.result = CopyResult.SOURCE_NOT_FOUND
                operation.error_message = "源文件不存在"
                return operation
            
            # 获取文件大小
            file_size = os.path.getsize(source_path)
            operation.bytes_copied = file_size
            
            # 创建目标目录
            target_dir = os.path.dirname(target_path)
            os.makedirs(target_dir, exist_ok=True)
            
            # 检查磁盘空间
            if not self._check_disk_space(target_dir, file_size):
                operation.result = CopyResult.DISK_FULL
                operation.error_message = "磁盘空间不足"
                return operation
            
            # 执行复制
            if file_size > 10 * 1024 * 1024:  # 大于10MB使用分块复制
                self._copy_large_file(source_path, target_path, file_size)
            else:
                shutil.copy2(source_path, target_path)
            
            # 验证复制
            if self.verify_copy and not self._verify_file_copy(source_path, target_path):
                operation.result = CopyResult.ERROR
                operation.error_message = "文件验证失败"
                return operation
            
            # 保持时间戳
            if self.preserve_timestamps:
                shutil.copystat(source_path, target_path)
            
            operation.result = CopyResult.SUCCESS
            operation.time_taken = time.time() - start_time
            
            # 更新统计信息
            with self._stats_lock:
                self._total_bytes_copied += file_size
                self._files_processed += 1
            
            # 调用进度回调
            if self.progress_callback:
                self.progress_callback(source_path, target_path, file_size)
            
            return operation
            
        except PermissionError:
            operation.result = CopyResult.PERMISSION_DENIED
            operation.error_message = "权限不足"
        except OSError as e:
            if "No space left" in str(e):
                operation.result = CopyResult.DISK_FULL
                operation.error_message = "磁盘空间不足"
            elif "being used by another process" in str(e):
                operation.result = CopyResult.FILE_IN_USE
                operation.error_message = "文件正在被其他程序使用"
            else:
                operation.result = CopyResult.ERROR
                operation.error_message = f"系统错误: {str(e)}"
        except Exception as e:
            operation.result = CopyResult.ERROR
            operation.error_message = f"未知错误: {str(e)}"
        
        operation.time_taken = time.time() - start_time
        return operation
    
    def _copy_large_file(self, source_path: str, target_path: str, file_size: int):
        """分块复制大文件"""
        with open(source_path, 'rb') as src, open(target_path, 'wb') as dst:
            bytes_copied = 0
            while bytes_copied < file_size:
                chunk = src.read(self.buffer_size)
                if not chunk:
                    break
                dst.write(chunk)
                bytes_copied += len(chunk)
                
                # 调用进度回调（如果有）
                if self.progress_callback:
                    self.progress_callback(source_path, target_path, len(chunk))
    
    def _check_disk_space(self, target_dir: str, required_bytes: int) -> bool:
        """检查磁盘空间"""
        try:
            stat = shutil.disk_usage(target_dir)
            return stat.free >= required_bytes * 1.1  # 留10%余量
        except:
            return True  # 无法检查时假设有足够空间
    
    def _verify_file_copy(self, source_path: str, target_path: str) -> bool:
        """验证文件复制是否成功"""
        try:
            # 比较文件大小
            if os.path.getsize(source_path) != os.path.getsize(target_path):
                return False
            
            # 比较文件哈希（仅对小文件）
            if os.path.getsize(source_path) < 50 * 1024 * 1024:  # 小于50MB
                return self._calculate_file_hash(source_path) == self._calculate_file_hash(target_path)
            
            return True
        except:
            return False
    
    def _calculate_file_hash(self, file_path: str) -> str:
        """计算文件哈希"""
        hash_md5 = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(self.buffer_size), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def copy_files_batch(self, file_pairs: List[Tuple[str, str]]) -> BatchCopyResult:
        """批量复制文件（多线程）"""
        start_time = time.time()
        result = BatchCopyResult()
        
        # 计算总字节数
        total_bytes = 0
        for source_path, _ in file_pairs:
            try:
                if os.path.exists(source_path):
                    total_bytes += os.path.getsize(source_path)
            except:
                pass
        
        result.total_bytes = total_bytes
        
        # 使用线程池执行复制
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_pair = {
                executor.submit(self._copy_file_with_retry, source, target): (source, target)
                for source, target in file_pairs
            }
            
            # 收集结果，添加超时机制
            timeout_per_file = 300  # 每个文件最多5分钟
            for future in concurrent.futures.as_completed(future_to_pair, timeout=timeout_per_file * len(file_pairs)):
                try:
                    operation = future.result(timeout=timeout_per_file)
                    result.add_operation(operation)
                except concurrent.futures.TimeoutError:
                    source, target = future_to_pair[future]
                    error_operation = CopyOperation(
                        source_path=source,
                        target_path=target,
                        result=CopyResult.ERROR,
                        error_message="文件复制超时"
                    )
                    result.add_operation(error_operation)
                except Exception as e:
                    source, target = future_to_pair[future]
                    error_operation = CopyOperation(
                        source_path=source,
                        target_path=target,
                        result=CopyResult.ERROR,
                        error_message=f"线程执行错误: {str(e)}"
                    )
                    result.add_operation(error_operation)
        
        result.total_time = time.time() - start_time
        result.copied_bytes = self._total_bytes_copied
        
        return result
    
    def _copy_file_with_retry(self, source_path: str, target_path: str) -> CopyOperation:
        """带重试的文件复制"""
        last_operation = None
        
        for attempt in range(self.max_retries + 1):
            operation = self._copy_file_optimized(source_path, target_path)
            operation.retry_count = attempt
            
            if operation.result == CopyResult.SUCCESS:
                return operation
            
            last_operation = operation
            
            # 如果是致命错误，不重试
            if operation.result in [CopyResult.SOURCE_NOT_FOUND, CopyResult.PERMISSION_DENIED]:
                break
            
            # 等待后重试
            if attempt < self.max_retries:
                time.sleep(self.retry_delay * (attempt + 1))  # 指数退避
        
        return last_operation
    
    async def copy_files_async(self, file_pairs: List[Tuple[str, str]]) -> BatchCopyResult:
        """异步批量复制文件"""
        start_time = time.time()
        result = BatchCopyResult()
        
        # 计算总字节数
        total_bytes = 0
        for source_path, _ in file_pairs:
            try:
                if os.path.exists(source_path):
                    total_bytes += os.path.getsize(source_path)
            except:
                pass
        
        result.total_bytes = total_bytes
        
        # 创建信号量限制并发数
        semaphore = asyncio.Semaphore(self.max_workers)
        
        async def copy_with_semaphore(source: str, target: str):
            async with semaphore:
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(
                    None, self._copy_file_with_retry, source, target
                )
        
        # 创建所有任务
        tasks = [
            copy_with_semaphore(source, target)
            for source, target in file_pairs
        ]
        
        # 等待所有任务完成
        operations = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for operation in operations:
            if isinstance(operation, Exception):
                error_operation = CopyOperation(
                    source_path="unknown",
                    target_path="unknown",
                    result=CopyResult.ERROR,
                    error_message=f"异步执行错误: {str(operation)}"
                )
                result.add_operation(error_operation)
            else:
                result.add_operation(operation)
        
        result.total_time = time.time() - start_time
        result.copied_bytes = self._total_bytes_copied
        
        return result
    
    def get_stats(self) -> Dict[str, int]:
        """获取统计信息"""
        with self._stats_lock:
            return {
                'total_bytes_copied': self._total_bytes_copied,
                'files_processed': self._files_processed
            }
    
    def reset_stats(self):
        """重置统计信息"""
        with self._stats_lock:
            self._total_bytes_copied = 0
            self._files_processed = 0

# 便利函数
def copy_files_parallel(file_pairs: List[Tuple[str, str]], 
                        max_workers: int = 4,
                        progress_callback: Optional[Callable] = None) -> BatchCopyResult:
    """并行复制文件的便利函数"""
    copier = EnhancedFileCopier(
        max_workers=max_workers,
        progress_callback=progress_callback
    )
    return copier.copy_files_batch(file_pairs)

async def copy_files_async(file_pairs: List[Tuple[str, str]], 
                          max_workers: int = 4,
                          progress_callback: Optional[Callable] = None) -> BatchCopyResult:
    """异步复制文件的便利函数"""
    copier = EnhancedFileCopier(
        max_workers=max_workers,
        progress_callback=progress_callback
    )
    return await copier.copy_files_async(file_pairs)

if __name__ == "__main__":
    # 测试代码
    import tempfile
    
    def progress_callback(source: str, target: str, bytes_copied: int):
        print(f"复制进度: {os.path.basename(source)} -> {bytes_copied} 字节")
    
    # 创建测试文件
    with tempfile.TemporaryDirectory() as temp_dir:
        test_files = []
        for i in range(5):
            file_path = os.path.join(temp_dir, f"test_{i}.txt")
            with open(file_path, 'w') as f:
                f.write(f"测试文件内容 {i}\n" * 1000)
            test_files.append(file_path)
        
        # 准备复制对
        target_dir = os.path.join(temp_dir, "backup")
        file_pairs = [
            (src, os.path.join(target_dir, os.path.basename(src)))
            for src in test_files
        ]
        
        # 测试并行复制
        print("测试并行复制...")
        result = copy_files_parallel(file_pairs, max_workers=2, progress_callback=progress_callback)
        
        print(f"\n复制结果:")
        print(f"总文件数: {result.total_files}")
        print(f"成功: {result.successful_files}")
        print(f"失败: {result.failed_files}")
        print(f"跳过: {result.skipped_files}")
        print(f"成功率: {result.get_success_rate():.1f}%")
        print(f"平均速度: {result.get_average_speed_mbps():.2f} MB/s")
        print(f"总耗时: {result.total_time:.2f} 秒")