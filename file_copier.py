#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件复制模块
用于安全地复制文件，包含错误处理和跳过机制
"""

import os
import shutil
import hashlib
import time
from pathlib import Path
from typing import Optional, Callable, Tuple
from dataclasses import dataclass
from enum import Enum

class CopyResult(Enum):
    """复制结果枚举"""
    SUCCESS = "success"
    SKIPPED = "skipped"
    ERROR = "error"
    DISK_FULL = "disk_full"
    PERMISSION_DENIED = "permission_denied"
    FILE_IN_USE = "file_in_use"
    SOURCE_NOT_FOUND = "source_not_found"

@dataclass
class CopyOperation:
    """复制操作结果"""
    source_path: str
    target_path: str
    result: CopyResult
    error_message: str = ""
    bytes_copied: int = 0
    time_taken: float = 0.0
    retry_count: int = 0

class FileCopier:
    """文件复制器类"""
    
    def __init__(self, 
                 buffer_size: int = 64 * 1024,  # 64KB缓冲区
                 max_retries: int = 3,
                 retry_delay: float = 1.0,
                 verify_copy: bool = False,
                 preserve_timestamps: bool = True):
        """
        初始化文件复制器
        
        Args:
            buffer_size: 复制缓冲区大小
            max_retries: 最大重试次数
            retry_delay: 重试延迟时间（秒）
            verify_copy: 是否验证复制结果
            preserve_timestamps: 是否保持时间戳
        """
        self.buffer_size = buffer_size
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.verify_copy = verify_copy
        self.preserve_timestamps = preserve_timestamps
    
    def get_disk_space(self, path: str) -> Tuple[int, int]:
        """获取磁盘空间信息
        
        Returns:
            Tuple[int, int]: (可用空间字节数, 总空间字节数)
        """
        try:
            statvfs = os.statvfs(path)
            free_bytes = statvfs.f_frsize * statvfs.f_bavail
            total_bytes = statvfs.f_frsize * statvfs.f_blocks
            return free_bytes, total_bytes
        except (OSError, AttributeError):
            # Windows系统或其他错误
            try:
                import shutil
                total, used, free = shutil.disk_usage(path)
                return free, total
            except:
                return 0, 0
    
    def check_disk_space(self, target_dir: str, required_bytes: int) -> bool:
        """检查磁盘空间是否足够"""
        try:
            # 如果目标目录不存在，检查其父目录的磁盘空间
            check_path = target_dir
            while not os.path.exists(check_path) and check_path != os.path.dirname(check_path):
                check_path = os.path.dirname(check_path)
            
            free_bytes, _ = self.get_disk_space(check_path)
            # 预留100MB空间
            safety_margin = 100 * 1024 * 1024
            return free_bytes > (required_bytes + safety_margin)
        except:
            return True  # 无法检查时假设空间足够
    
    def generate_unique_filename(self, target_path: str) -> str:
        """生成唯一的文件名"""
        if not os.path.exists(target_path):
            return target_path
        
        base_path = os.path.splitext(target_path)[0]
        extension = os.path.splitext(target_path)[1]
        counter = 1
        
        while True:
            new_path = f"{base_path}_{counter}{extension}"
            if not os.path.exists(new_path):
                return new_path
            counter += 1
    
    def calculate_file_hash(self, file_path: str) -> Optional[str]:
        """计算文件MD5哈希值"""
        try:
            hash_md5 = hashlib.md5()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(self.buffer_size), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except (OSError, IOError):
            return None
    
    def copy_file_with_progress(self, 
                               source_path: str, 
                               target_path: str,
                               progress_callback: Optional[Callable[[int, int], None]] = None,
                               auto_rename: bool = True) -> CopyOperation:
        """复制文件并显示进度
        
        Args:
            source_path: 源文件路径
            target_path: 目标文件路径
            progress_callback: 进度回调函数 callback(bytes_copied, total_bytes)
        
        Returns:
            CopyOperation: 复制操作结果
        """
        start_time = time.time()
        operation = CopyOperation(source_path, target_path, CopyResult.ERROR)
        
        # 检查源文件是否存在
        if not os.path.exists(source_path):
            operation.result = CopyResult.SOURCE_NOT_FOUND
            operation.error_message = "源文件不存在"
            return operation
        
        try:
            # 获取源文件大小
            source_size = os.path.getsize(source_path)
            operation.bytes_copied = source_size
            
            # 检查磁盘空间
            target_dir = os.path.dirname(target_path)
            if not self.check_disk_space(target_dir, source_size):
                operation.result = CopyResult.DISK_FULL
                operation.error_message = "磁盘空间不足"
                return operation
            
            # 确保目标目录存在
            os.makedirs(target_dir, exist_ok=True)
            
            # 如果目标文件已存在且启用自动重命名，生成新的文件名
            if auto_rename and os.path.exists(target_path):
                target_path = self.generate_unique_filename(target_path)
                operation.target_path = target_path
            
            # 执行复制
            self._copy_file_internal(source_path, target_path, progress_callback)
            
            # 保持时间戳
            if self.preserve_timestamps:
                try:
                    stat = os.stat(source_path)
                    os.utime(target_path, (stat.st_atime, stat.st_mtime))
                except OSError:
                    pass  # 忽略时间戳设置错误
            
            # 验证复制结果
            if self.verify_copy:
                if not self._verify_copy(source_path, target_path):
                    operation.result = CopyResult.ERROR
                    operation.error_message = "文件验证失败"
                    return operation
            
            operation.result = CopyResult.SUCCESS
            
        except PermissionError as e:
            operation.result = CopyResult.PERMISSION_DENIED
            operation.error_message = f"权限不足: {str(e)}"
        except OSError as e:
            if "being used by another process" in str(e).lower():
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
    
    def _copy_file_internal(self, 
                           source_path: str, 
                           target_path: str,
                           progress_callback: Optional[Callable[[int, int], None]] = None):
        """内部文件复制实现"""
        total_size = os.path.getsize(source_path)
        copied_size = 0
        
        with open(source_path, 'rb') as src, open(target_path, 'wb') as dst:
            while True:
                chunk = src.read(self.buffer_size)
                if not chunk:
                    break
                
                dst.write(chunk)
                copied_size += len(chunk)
                
                if progress_callback:
                    progress_callback(copied_size, total_size)
    
    def _verify_copy(self, source_path: str, target_path: str) -> bool:
        """验证复制结果"""
        try:
            # 比较文件大小
            if os.path.getsize(source_path) != os.path.getsize(target_path):
                return False
            
            # 比较文件哈希值
            source_hash = self.calculate_file_hash(source_path)
            target_hash = self.calculate_file_hash(target_path)
            
            return source_hash == target_hash and source_hash is not None
        except:
            return False
    
    def copy_file_with_retry(self, 
                            source_path: str, 
                            target_path: str,
                            progress_callback: Optional[Callable[[int, int], None]] = None,
                            auto_rename: bool = True) -> CopyOperation:
        """带重试机制的文件复制"""
        last_operation = None
        
        for attempt in range(self.max_retries + 1):
            operation = self.copy_file_with_progress(source_path, target_path, progress_callback, auto_rename)
            operation.retry_count = attempt
            
            if operation.result == CopyResult.SUCCESS:
                return operation
            
            # 某些错误不需要重试
            if operation.result in [CopyResult.SOURCE_NOT_FOUND, 
                                  CopyResult.DISK_FULL, 
                                  CopyResult.PERMISSION_DENIED]:
                return operation
            
            last_operation = operation
            
            # 如果不是最后一次尝试，等待后重试
            if attempt < self.max_retries:
                time.sleep(self.retry_delay * (attempt + 1))  # 递增延迟
        
        return last_operation
    
    def copy_file(self, 
                 source_path: str, 
                 target_path: str,
                 progress_callback: Optional[Callable[[int, int], None]] = None,
                 use_retry: bool = True,
                 auto_rename: bool = True) -> CopyOperation:
        """复制文件（主要接口）"""
        if use_retry:
            return self.copy_file_with_retry(source_path, target_path, progress_callback, auto_rename)
        else:
            return self.copy_file_with_progress(source_path, target_path, progress_callback, auto_rename)
    
    def get_copy_speed_mbps(self, operation: CopyOperation) -> float:
        """计算复制速度（MB/s）"""
        if operation.time_taken <= 0:
            return 0.0
        
        mb_copied = operation.bytes_copied / (1024 * 1024)
        return round(mb_copied / operation.time_taken, 2)
    
    def print_operation_result(self, operation: CopyOperation):
        """打印操作结果"""
        speed = self.get_copy_speed_mbps(operation)
        size_mb = round(operation.bytes_copied / (1024 * 1024), 2)
        
        print(f"复制操作结果:")
        print(f"  源文件: {operation.source_path}")
        print(f"  目标文件: {operation.target_path}")
        print(f"  结果: {operation.result.value}")
        print(f"  大小: {size_mb} MB")
        print(f"  耗时: {operation.time_taken:.2f} 秒")
        print(f"  速度: {speed} MB/s")
        print(f"  重试次数: {operation.retry_count}")
        
        if operation.error_message:
            print(f"  错误信息: {operation.error_message}")


if __name__ == "__main__":
    # 测试文件复制器
    copier = FileCopier(verify_copy=True)
    
    def progress_callback(copied, total):
        percent = (copied / total) * 100 if total > 0 else 0
        print(f"\r复制进度: {percent:.1f}% ({copied}/{total} 字节)", end="")
    
    # 这里可以添加测试代码
    print("文件复制器已初始化")
    
    # 获取当前目录的磁盘空间信息
    free_bytes, total_bytes = copier.get_disk_space(".")
    print(f"当前目录可用空间: {round(free_bytes / (1024**3), 2)} GB")
    print(f"当前目录总空间: {round(total_bytes / (1024**3), 2)} GB")