#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
错误处理和恢复模块
提供细粒度的异常处理、断点续传和错误恢复机制
"""

import os
import json
import time
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, asdict
from enum import Enum


class ErrorType(Enum):
    """错误类型枚举"""
    PERMISSION_DENIED = "permission_denied"
    DISK_FULL = "disk_full"
    FILE_NOT_FOUND = "file_not_found"
    NETWORK_ERROR = "network_error"
    CORRUPTION_ERROR = "corruption_error"
    TIMEOUT_ERROR = "timeout_error"
    UNKNOWN_ERROR = "unknown_error"


class RecoveryAction(Enum):
    """恢复动作枚举"""
    RETRY = "retry"
    SKIP = "skip"
    ABORT = "abort"
    MANUAL_INTERVENTION = "manual_intervention"


@dataclass
class ErrorRecord:
    """错误记录"""
    timestamp: float
    error_type: ErrorType
    file_path: str
    target_path: str
    error_message: str
    retry_count: int = 0
    max_retries: int = 3
    recovery_action: Optional[RecoveryAction] = None
    resolved: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = asdict(self)
        result['error_type'] = self.error_type.value
        if self.recovery_action:
            result['recovery_action'] = self.recovery_action.value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ErrorRecord':
        """从字典创建"""
        data['error_type'] = ErrorType(data['error_type'])
        if data.get('recovery_action'):
            data['recovery_action'] = RecoveryAction(data['recovery_action'])
        return cls(**data)


@dataclass
class BackupState:
    """备份状态记录"""
    session_id: str
    start_time: float
    last_checkpoint: float
    completed_files: List[str]
    failed_files: List[str]
    pending_files: List[str]
    total_files: int
    total_size: int
    completed_size: int
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BackupState':
        """从字典创建"""
        return cls(**data)


class ErrorHandler:
    """错误处理器"""
    
    def __init__(self, state_file: str = "backup_state.json", 
                 error_log_file: str = "backup_errors.json"):
        """
        初始化错误处理器
        
        Args:
            state_file: 状态文件路径
            error_log_file: 错误日志文件路径
        """
        self.state_file = Path(state_file)
        self.error_log_file = Path(error_log_file)
        self.error_records: List[ErrorRecord] = []
        self.backup_state: Optional[BackupState] = None
        self.error_handlers: Dict[ErrorType, Callable] = {
            ErrorType.PERMISSION_DENIED: self._handle_permission_error,
            ErrorType.DISK_FULL: self._handle_disk_full_error,
            ErrorType.FILE_NOT_FOUND: self._handle_file_not_found_error,
            ErrorType.NETWORK_ERROR: self._handle_network_error,
            ErrorType.CORRUPTION_ERROR: self._handle_corruption_error,
            ErrorType.TIMEOUT_ERROR: self._handle_timeout_error,
            ErrorType.UNKNOWN_ERROR: self._handle_unknown_error
        }
        
        # 加载现有状态
        self._load_state()
        self._load_error_log()
    
    def _load_state(self):
        """加载备份状态"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.backup_state = BackupState.from_dict(data)
            except Exception as e:
                print(f"加载状态文件失败: {e}")
    
    def _load_error_log(self):
        """加载错误日志"""
        if self.error_log_file.exists():
            try:
                with open(self.error_log_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.error_records = [ErrorRecord.from_dict(record) for record in data]
            except Exception as e:
                print(f"加载错误日志失败: {e}")
    
    def save_state(self):
        """保存备份状态"""
        if self.backup_state:
            try:
                with open(self.state_file, 'w', encoding='utf-8') as f:
                    json.dump(self.backup_state.to_dict(), f, indent=2, ensure_ascii=False)
            except Exception as e:
                print(f"保存状态文件失败: {e}")
    
    def save_error_log(self):
        """保存错误日志"""
        try:
            with open(self.error_log_file, 'w', encoding='utf-8') as f:
                data = [record.to_dict() for record in self.error_records]
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存错误日志失败: {e}")
    
    def start_backup_session(self, total_files: int, total_size: int, 
                           pending_files: List[str]) -> str:
        """开始备份会话"""
        session_id = hashlib.md5(f"{time.time()}".encode()).hexdigest()[:8]
        
        self.backup_state = BackupState(
            session_id=session_id,
            start_time=time.time(),
            last_checkpoint=time.time(),
            completed_files=[],
            failed_files=[],
            pending_files=pending_files.copy(),
            total_files=total_files,
            total_size=total_size,
            completed_size=0
        )
        
        self.save_state()
        return session_id
    
    def update_checkpoint(self, completed_file: str, file_size: int):
        """更新检查点"""
        if self.backup_state:
            self.backup_state.completed_files.append(completed_file)
            if completed_file in self.backup_state.pending_files:
                self.backup_state.pending_files.remove(completed_file)
            self.backup_state.completed_size += file_size
            self.backup_state.last_checkpoint = time.time()
            self.save_state()
    
    def mark_file_failed(self, failed_file: str):
        """标记文件失败"""
        if self.backup_state:
            if failed_file not in self.backup_state.failed_files:
                self.backup_state.failed_files.append(failed_file)
            if failed_file in self.backup_state.pending_files:
                self.backup_state.pending_files.remove(failed_file)
            self.save_state()
    
    def can_resume_backup(self) -> bool:
        """检查是否可以恢复备份"""
        return (self.backup_state is not None and 
                len(self.backup_state.pending_files) > 0)
    
    def get_resume_info(self) -> Optional[Dict[str, Any]]:
        """获取恢复信息"""
        if not self.can_resume_backup():
            return None
        
        return {
            'session_id': self.backup_state.session_id,
            'start_time': self.backup_state.start_time,
            'completed_files': len(self.backup_state.completed_files),
            'failed_files': len(self.backup_state.failed_files),
            'pending_files': len(self.backup_state.pending_files),
            'progress': (len(self.backup_state.completed_files) / 
                        self.backup_state.total_files * 100) if self.backup_state.total_files > 0 else 0
        }
    
    def handle_error(self, error: Exception, file_path: str, 
                    target_path: str) -> RecoveryAction:
        """处理错误"""
        error_type = self._classify_error(error)
        
        # 创建错误记录
        error_record = ErrorRecord(
            timestamp=time.time(),
            error_type=error_type,
            file_path=file_path,
            target_path=target_path,
            error_message=str(error)
        )
        
        # 检查是否已有相同错误记录
        existing_record = self._find_existing_error(file_path, error_type)
        if existing_record:
            existing_record.retry_count += 1
            existing_record.timestamp = time.time()
            error_record = existing_record
        else:
            self.error_records.append(error_record)
        
        # 调用相应的错误处理器
        handler = self.error_handlers.get(error_type, self._handle_unknown_error)
        recovery_action = handler(error_record)
        
        error_record.recovery_action = recovery_action
        self.save_error_log()
        
        return recovery_action
    
    def _classify_error(self, error: Exception) -> ErrorType:
        """分类错误"""
        error_str = str(error).lower()
        
        if isinstance(error, PermissionError) or 'permission' in error_str:
            return ErrorType.PERMISSION_DENIED
        elif isinstance(error, FileNotFoundError) or 'not found' in error_str:
            return ErrorType.FILE_NOT_FOUND
        elif 'no space' in error_str or 'disk full' in error_str:
            return ErrorType.DISK_FULL
        elif 'network' in error_str or 'connection' in error_str:
            return ErrorType.NETWORK_ERROR
        elif 'timeout' in error_str:
            return ErrorType.TIMEOUT_ERROR
        elif 'corrupt' in error_str or 'checksum' in error_str:
            return ErrorType.CORRUPTION_ERROR
        else:
            return ErrorType.UNKNOWN_ERROR
    
    def _find_existing_error(self, file_path: str, 
                           error_type: ErrorType) -> Optional[ErrorRecord]:
        """查找现有错误记录"""
        for record in self.error_records:
            if (record.file_path == file_path and 
                record.error_type == error_type and 
                not record.resolved):
                return record
        return None
    
    def _handle_permission_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理权限错误"""
        if error_record.retry_count < error_record.max_retries:
            return RecoveryAction.RETRY
        else:
            return RecoveryAction.MANUAL_INTERVENTION
    
    def _handle_disk_full_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理磁盘空间不足错误"""
        return RecoveryAction.ABORT
    
    def _handle_file_not_found_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理文件未找到错误"""
        return RecoveryAction.SKIP
    
    def _handle_network_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理网络错误"""
        if error_record.retry_count < error_record.max_retries:
            return RecoveryAction.RETRY
        else:
            return RecoveryAction.SKIP
    
    def _handle_corruption_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理文件损坏错误"""
        if error_record.retry_count < 2:  # 损坏错误重试次数较少
            return RecoveryAction.RETRY
        else:
            return RecoveryAction.SKIP
    
    def _handle_timeout_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理超时错误"""
        if error_record.retry_count < error_record.max_retries:
            return RecoveryAction.RETRY
        else:
            return RecoveryAction.SKIP
    
    def _handle_unknown_error(self, error_record: ErrorRecord) -> RecoveryAction:
        """处理未知错误"""
        if error_record.retry_count < 1:  # 未知错误只重试一次
            return RecoveryAction.RETRY
        else:
            return RecoveryAction.SKIP
    
    def get_error_summary(self) -> Dict[str, Any]:
        """获取错误摘要"""
        summary = {
            'total_errors': len(self.error_records),
            'resolved_errors': len([r for r in self.error_records if r.resolved]),
            'unresolved_errors': len([r for r in self.error_records if not r.resolved]),
            'error_types': {}
        }
        
        for record in self.error_records:
            error_type = record.error_type.value
            if error_type not in summary['error_types']:
                summary['error_types'][error_type] = 0
            summary['error_types'][error_type] += 1
        
        return summary
    
    def cleanup_resolved_errors(self):
        """清理已解决的错误记录"""
        self.error_records = [r for r in self.error_records if not r.resolved]
        self.save_error_log()
    
    def finish_backup_session(self):
        """结束备份会话"""
        if self.backup_state:
            # 如果所有文件都已完成，清理状态文件
            if len(self.backup_state.pending_files) == 0:
                if self.state_file.exists():
                    self.state_file.unlink()
                self.backup_state = None
            else:
                self.save_state()