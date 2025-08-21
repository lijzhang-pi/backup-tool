#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件检测模块
用于检测文件是否需要备份，基于文件大小和修改时间判断
"""

import os
import json
import hashlib
from pathlib import Path
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime

@dataclass
class FileInfo:
    """文件信息数据类"""
    path: str
    size: int
    mtime: float  # 修改时间戳
    name: str
    hash_md5: Optional[str] = None  # 文件MD5哈希值
    
    def __post_init__(self):
        """初始化后处理"""
        self.path = os.path.normpath(self.path)
        self.name = os.path.basename(self.path)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'path': self.path,
            'size': self.size,
            'mtime': self.mtime,
            'name': self.name,
            'hash_md5': self.hash_md5
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'FileInfo':
        """从字典创建实例"""
        return cls(
            path=data['path'],
            size=data['size'],
            mtime=data['mtime'],
            name=data['name'],
            hash_md5=data.get('hash_md5')
        )
    
    def is_same_content(self, other: 'FileInfo') -> bool:
        """判断两个文件是否内容相同（优先使用哈希值，其次使用大小和修改时间）"""
        # 如果两个文件都有哈希值，优先使用哈希值比较
        if self.hash_md5 and other.hash_md5:
            return self.hash_md5 == other.hash_md5
        
        # 否则使用大小和修改时间比较
        return self.size == other.size and abs(self.mtime - other.mtime) < 1.0
    
    def calculate_hash(self) -> Optional[str]:
        """计算文件MD5哈希值"""
        try:
            if not os.path.exists(self.path):
                return None
            
            hash_md5 = hashlib.md5()
            with open(self.path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            
            self.hash_md5 = hash_md5.hexdigest()
            return self.hash_md5
        except (OSError, IOError) as e:
            print(f"计算文件哈希失败 {self.path}: {e}")
            return None

class FileDetector:
    """文件检测器类"""
    
    def __init__(self, backup_index_file: str = "backup_index.json"):
        self.backup_index_file = backup_index_file
        self.backup_index = self.load_backup_index()
        # 清理重复的备份记录
        self.cleanup_duplicate_records()
    
    def load_backup_index(self) -> Dict[str, Dict]:
        """加载备份索引文件"""
        if os.path.exists(self.backup_index_file):
            try:
                with open(self.backup_index_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 转换为FileInfo对象
                    index = {}
                    for key, value in data.items():
                        if isinstance(value, dict):
                            index[key] = FileInfo.from_dict(value)
                        else:
                            # 兼容旧格式
                            index[key] = value
                    return index
            except (json.JSONDecodeError, IOError) as e:
                print(f"备份索引文件加载失败: {e}，创建新索引")
                return {}
        return {}
    
    def save_backup_index(self) -> bool:
        """保存备份索引文件"""
        try:
            # 转换FileInfo对象为字典
            data = {}
            for key, value in self.backup_index.items():
                if isinstance(value, FileInfo):
                    data[key] = value.to_dict()
                else:
                    data[key] = value
            
            with open(self.backup_index_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True
        except IOError as e:
            print(f"备份索引文件保存失败: {e}")
            return False
    
    def get_file_info(self, file_path: str, calculate_hash: bool = False) -> Optional[FileInfo]:
        """获取文件信息
        
        Args:
            file_path: 文件路径
            calculate_hash: 是否计算文件哈希值（用于精确比较）
        """
        try:
            if not os.path.exists(file_path):
                return None
            
            stat = os.stat(file_path)
            file_info = FileInfo(
                path=file_path,
                size=stat.st_size,
                mtime=stat.st_mtime,
                name=os.path.basename(file_path)
            )
            
            # 如果需要，计算文件哈希值
            if calculate_hash:
                file_info.calculate_hash()
            
            return file_info
        except OSError as e:
            print(f"获取文件信息失败 {file_path}: {e}")
            return None
    
    def is_file_backed_up(self, file_path: str, expected_backup_path: str = None) -> Tuple[bool, Optional[str]]:
        """检查文件是否已备份
        
        Args:
            file_path: 源文件路径
            expected_backup_path: 期望的备份路径（用于基于路径的检查）
        
        Returns:
            Tuple[bool, Optional[str]]: (是否已备份, 备份文件路径)
        """
        # 获取当前文件信息并计算哈希值
        current_file_info = self.get_file_info(file_path, calculate_hash=True)
        if not current_file_info:
            return False, None
        
        # 收集需要删除的无效备份路径
        invalid_paths = []
        
        # 如果提供了期望的备份路径，优先检查该路径
        if expected_backup_path:
            # 首先检查期望路径是否已存在且内容相同
            if expected_backup_path in self.backup_index:
                backup_info = self.backup_index[expected_backup_path]
                if isinstance(backup_info, FileInfo):
                    if os.path.exists(expected_backup_path):
                        backup_file_info = self.get_file_info(expected_backup_path, calculate_hash=True)
                        if backup_file_info and current_file_info.is_same_content(backup_file_info):
                            return True, expected_backup_path
                    else:
                        # 备份文件不存在，标记为需要删除
                        invalid_paths.append(expected_backup_path)
            
            # 检查是否有其他路径备份了相同的源文件（避免重复备份）
            existing_backup_path = None
            for backup_path, backup_info in list(self.backup_index.items()):
                if isinstance(backup_info, FileInfo) and backup_info.path == file_path:
                    if os.path.exists(backup_path):
                        backup_file_info = self.get_file_info(backup_path, calculate_hash=True)
                        if backup_file_info and current_file_info.is_same_content(backup_file_info):
                            existing_backup_path = backup_path
                            break
                    else:
                        # 备份文件不存在，标记为需要删除
                        invalid_paths.append(backup_path)
            
            # 如果找到了现有的有效备份，且不是期望路径，需要决定是否使用现有备份
            if existing_backup_path and existing_backup_path != expected_backup_path:
                # 删除现有备份记录，让文件备份到期望路径
                invalid_paths.append(existing_backup_path)
            
            # 删除无效的备份记录
            for path in invalid_paths:
                if path in self.backup_index:
                    del self.backup_index[path]
            
            # 如果有现有备份且是期望路径，返回已备份
            if existing_backup_path == expected_backup_path:
                return True, expected_backup_path
            
            return False, None
        
        # 如果没有提供期望路径，则检查是否有相同源文件路径的备份记录
        # 这种情况主要用于向后兼容
        for backup_path, backup_info in list(self.backup_index.items()):
            if isinstance(backup_info, FileInfo):
                # 只有当备份记录的源路径与当前文件路径完全匹配时才认为已备份
                if backup_info.path == file_path:
                    if os.path.exists(backup_path):
                        backup_file_info = self.get_file_info(backup_path, calculate_hash=True)
                        if backup_file_info and current_file_info.is_same_content(backup_file_info):
                            return True, backup_path
                    else:
                        # 备份文件不存在，标记为需要删除
                        invalid_paths.append(backup_path)
        
        # 删除无效的备份记录
        for path in invalid_paths:
            if path in self.backup_index:
                del self.backup_index[path]
        
        return False, None
    
    def cleanup_duplicate_records(self):
        """清理重复的备份记录，保留最新的备份路径"""
        source_to_backups = {}
        
        # 按源文件路径分组备份记录
        for backup_path, backup_info in list(self.backup_index.items()):
            if isinstance(backup_info, FileInfo):
                source_path = backup_info.path
                if source_path not in source_to_backups:
                    source_to_backups[source_path] = []
                source_to_backups[source_path].append((backup_path, backup_info))
        
        # 对于每个源文件，只保留一个最新的有效备份记录
        for source_path, backups in source_to_backups.items():
            if len(backups) > 1:
                # 找到最新的有效备份
                valid_backups = []
                for backup_path, backup_info in backups:
                    if os.path.exists(backup_path):
                        backup_file_info = self.get_file_info(backup_path)
                        if backup_file_info and backup_file_info.is_same_content(backup_info):
                            valid_backups.append((backup_path, backup_info, backup_file_info.mtime))
                
                if valid_backups:
                    # 按修改时间排序，保留最新的
                    valid_backups.sort(key=lambda x: x[2], reverse=True)
                    keep_backup = valid_backups[0][0]
                    
                    # 删除其他重复的备份记录
                    for backup_path, backup_info in backups:
                        if backup_path != keep_backup and backup_path in self.backup_index:
                            del self.backup_index[backup_path]
                            print(f"清理重复备份记录: {backup_path}")
                else:
                    # 如果没有有效备份，删除所有记录
                    for backup_path, backup_info in backups:
                        if backup_path in self.backup_index:
                            del self.backup_index[backup_path]
                            print(f"清理无效备份记录: {backup_path}")
        
        # 保存清理后的索引
        self.save_backup_index()
    
    def add_backup_record(self, source_path: str, backup_path: str) -> bool:
        """添加备份记录"""
        # 获取源文件信息并计算哈希值
        source_info = self.get_file_info(source_path, calculate_hash=True)
        if not source_info:
            return False
        
        # 记录备份文件信息
        self.backup_index[backup_path] = source_info
        return self.save_backup_index()
    
    def remove_backup_record(self, backup_path: str) -> bool:
        """移除备份记录"""
        if backup_path in self.backup_index:
            del self.backup_index[backup_path]
            return self.save_backup_index()
        return True
    
    def find_duplicate_files(self, file_path: str) -> list:
        """查找重复文件"""
        current_file_info = self.get_file_info(file_path)
        if not current_file_info:
            return []
        
        duplicates = []
        for backup_path, backup_info in self.backup_index.items():
            if isinstance(backup_info, FileInfo):
                if current_file_info.is_same_content(backup_info):
                    if os.path.exists(backup_path):
                        duplicates.append(backup_path)
        
        return duplicates
    
    def cleanup_invalid_records(self) -> int:
        """清理无效的备份记录"""
        invalid_paths = []
        
        # 先收集所有无效路径，避免在迭代时修改字典
        for backup_path in list(self.backup_index.keys()):
            if not os.path.exists(backup_path):
                invalid_paths.append(backup_path)
        
        # 删除无效记录
        for path in invalid_paths:
            if path in self.backup_index:
                del self.backup_index[path]
        
        if invalid_paths:
            self.save_backup_index()
        
        return len(invalid_paths)
    
    def get_backup_stats(self) -> Dict:
        """获取备份统计信息"""
        total_files = len(self.backup_index)
        total_size = 0
        valid_files = 0
        
        for backup_path, backup_info in self.backup_index.items():
            if isinstance(backup_info, FileInfo):
                if os.path.exists(backup_path):
                    valid_files += 1
                    total_size += backup_info.size
        
        return {
            'total_files': total_files,
            'valid_files': valid_files,
            'invalid_files': total_files - valid_files,
            'total_size_bytes': total_size,
            'total_size_mb': round(total_size / (1024 * 1024), 2)
        }
    
    def print_stats(self):
        """打印统计信息"""
        stats = self.get_backup_stats()
        print("备份统计信息:")
        print(f"  总文件数: {stats['total_files']}")
        print(f"  有效文件数: {stats['valid_files']}")
        print(f"  无效文件数: {stats['invalid_files']}")
        print(f"  总大小: {stats['total_size_mb']} MB")


if __name__ == "__main__":
    # 测试文件检测器
    detector = FileDetector()
    detector.print_stats()
    
    # 清理无效记录
    cleaned = detector.cleanup_invalid_records()
    if cleaned > 0:
        print(f"\n清理了 {cleaned} 个无效记录")
        detector.print_stats()