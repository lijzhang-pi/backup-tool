#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
备份工具主程序
整合所有功能模块，提供完整的文件备份解决方案
"""

import os
import sys
import argparse
import time
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime

# 导入自定义模块
from config import BackupConfig
from file_detector import FileDetector
from file_scanner import FileScanner, ScanResult
from file_scanner_enhanced import EnhancedFileScanner
from file_copier import FileCopier, CopyResult
from file_copier_enhanced import EnhancedFileCopier, BatchCopyResult
from logger import BackupLogger, BackupProgressManager
from logger_enhanced import get_logger, log_performance
from error_handler import ErrorHandler, RecoveryAction
from config_validator import ConfigValidator

class BackupTool:
    """备份工具主类"""
    
    def __init__(self, config_file: str = "backup_config.json"):
        """初始化备份工具"""
        self.config = BackupConfig(config_file)
        self.config_validator = ConfigValidator()
        self.detector = FileDetector()
        self.scanner = FileScanner(
            include_hidden=self.config.get("backup_hidden_files", True),
            exclude_extensions=self.config.get("exclude_extensions", []),
            exclude_directories=self.config.get("exclude_directories", [])
        )
        
        # 初始化增强版扫描器（内存优化）
        self.enhanced_scanner = EnhancedFileScanner(
            exclude_extensions=set(self.config.get("exclude_extensions", [])),
            exclude_directories=set(self.config.get("exclude_directories", [])),
            backup_hidden_files=self.config.get("backup_hidden_files", True),
            chunk_size=self.config.get("scan_chunk_size", 1000)
        )
        self.copier = FileCopier(
            verify_copy=True,
            preserve_timestamps=True
        )
        # 增强版复制器（用于批量操作）
        self.enhanced_copier = EnhancedFileCopier(
            max_workers=self.config.get("max_workers", 4),
            verify_copy=self.config.get("verify_copy", True),
            preserve_timestamps=True,
            progress_callback=self._copy_progress_callback
        )
        
        # 初始化错误处理器
        target_dir = self.config.get_target_directory()
        self.error_handler = ErrorHandler(
            state_file=os.path.join(target_dir, "backup_state.json"),
            error_log_file=os.path.join(target_dir, "backup_errors.json")
        )
        # 原有日志器（保持兼容性）
        self.logger = BackupLogger(
            log_file=self.config.get("log_file", "backup.log"),
            max_log_size_mb=self.config.get("max_log_size_mb", 10)
        )
        # 增强版日志器
        log_config = {
            "log_level": self.config.get("log_level", "INFO"),
            "log_format": self.config.get("log_format", "text"),
            "log_file": self.config.get("log_file", "backup.log"),
            "max_log_size_mb": self.config.get("max_log_size_mb", 10),
            "log_backup_count": self.config.get("log_backup_count", 5),
            "enable_console_log": self.config.get("enable_console_log", True),
            "enable_file_log": self.config.get("enable_file_log", True),
            "separate_error_log": self.config.get("separate_error_log", True)
        }
        self.enhanced_logger = get_logger("backup_tool", log_config)
        self.progress_manager = BackupProgressManager(
            self.logger,
            show_progress_bar=self.config.get("show_progress", True)
        )
        
        # 统计信息
        self.stats = {
            'total_files': 0,
            'success_count': 0,
            'skipped_count': 0,
            'error_count': 0,
            'total_size_bytes': 0,
            'copied_size_bytes': 0,
            'start_time': 0,
            'end_time': 0
        }
    
    def validate_environment(self) -> bool:
        """验证运行环境"""
        self.logger.info("验证运行环境...")
        
        # 验证配置
        config_dict = self.config.get_all_config()
        validation_result = self.config_validator.validate_config(config_dict)
        if not validation_result.is_valid:
            self.enhanced_logger.error("配置验证失败", validation_errors=validation_result.errors)
            for error in validation_result.errors:
                self.logger.error(f"  - {error}")
                self.enhanced_logger.error(f"配置错误: {error}")
            if validation_result.warnings:
                for warning in validation_result.warnings:
                    self.logger.warning(f"  - {warning}")
                    self.enhanced_logger.warning(f"配置警告: {warning}")
            return False
        
        # 显示配置警告和信息（如果有）
        if validation_result.warnings:
            for warning in validation_result.warnings:
                self.logger.warning(f"配置警告: {warning}")
                self.enhanced_logger.warning(f"配置警告: {warning}")
        
        if validation_result.infos:
            for info in validation_result.infos:
                self.logger.info(f"配置信息: {info}")
                self.enhanced_logger.info(f"配置信息: {info}")
        
        # 检查源目录
        source_dir = self.config.get_source_directory()
        if not os.path.exists(source_dir):
            self.logger.error(f"源目录不存在: {source_dir}")
            return False
        
        # 检查目标目录
        if not self.config.is_target_directory_available():
            self.logger.error(f"目标目录不可用，请检查移动硬盘是否连接: {self.config.get_target_directory()}")
            return False
        
        self.logger.info("环境验证通过")
        return True
    
    def scan_source_directory(self) -> ScanResult:
        """扫描源目录"""
        source_dir = self.config.get_source_directory()
        self.logger.info(f"开始扫描源目录: {source_dir}")
        
        def progress_callback(file_path, count):
            if count % 100 == 0:
                self.logger.debug(f"已扫描 {count} 个文件...")
        
        def error_callback(error_msg, file_path):
            self.logger.warning(f"扫描错误: {error_msg}")
        
        scan_result = self.scanner.scan_directory(
            source_dir,
            progress_callback=progress_callback,
            error_callback=error_callback
        )
        
        self.logger.info(f"扫描完成: 找到 {scan_result.total_files} 个文件，总大小 {scan_result.get_total_size_mb()} MB")
        return scan_result
    
    def generate_base_backup_path(self, source_file: str) -> str:
        """生成基础备份文件路径，保持目录结构（不处理重复文件）"""
        # 使用时间戳创建基础目录
        timestamp = datetime.now().strftime("%Y%m%d")
        base_target_dir = os.path.join(self.config.get_target_directory(), timestamp)
        
        # 获取源目录
        source_dir = self.config.get_source_directory()
        
        # 计算相对路径
        try:
            # 获取源文件相对于源目录的路径
            relative_path = os.path.relpath(source_file, source_dir)
            # 构建完整的备份路径
            backup_path = os.path.join(base_target_dir, relative_path)
        except ValueError:
            # 如果无法计算相对路径，回退到原来的方法
            filename = os.path.basename(source_file)
            backup_path = os.path.join(base_target_dir, filename)
        
        return backup_path
    
    def generate_unique_backup_path(self, base_backup_path: str) -> str:
        """为已存在的文件生成唯一的备份路径"""
        backup_path = base_backup_path
        
        # 如果文件已存在，添加序号（保持扩展名）
        if os.path.exists(backup_path):
            dir_path = os.path.dirname(backup_path)
            filename = os.path.basename(backup_path)
            name, ext = os.path.splitext(filename)
            counter = 1
            
            while os.path.exists(backup_path):
                new_filename = f"{name}_{counter}{ext}"
                backup_path = os.path.join(dir_path, new_filename)
                counter += 1
        
        return backup_path
    
    def backup_file(self, source_file: str) -> Tuple[bool, str]:
        """备份单个文件
        
        Returns:
            Tuple[bool, str]: (是否成功, 消息)
        """
        try:
            # 生成基础备份路径（不处理重复）
            base_backup_path = self.generate_base_backup_path(source_file)
            
            # 检查文件是否已备份（基于期望的备份路径）
            is_backed_up, existing_backup = self.detector.is_file_backed_up(source_file, base_backup_path)
            
            if is_backed_up:
                self.stats['skipped_count'] += 1
                # 跳过的文件也要统计大小
                try:
                    file_size = os.path.getsize(source_file)
                    self.stats['copied_size_bytes'] += file_size
                except OSError:
                    pass
                self.logger.log_file_operation(
                    "SKIP", source_file, existing_backup, "ALREADY_BACKED_UP"
                )
                return True, f"已备份: {existing_backup}"
            
            # 文件需要备份，使用基础备份路径
            backup_path = base_backup_path
            
            # 如果基础路径已存在，检查是否为相同内容的文件
            if os.path.exists(backup_path):
                # 获取源文件和现有备份文件的信息（计算哈希值进行精确比较）
                source_info = self.detector.get_file_info(source_file, calculate_hash=True)
                backup_info = self.detector.get_file_info(backup_path, calculate_hash=True)
                
                if source_info and backup_info and source_info.is_same_content(backup_info):
                    # 文件内容相同，跳过备份并更新索引
                    self.detector.add_backup_record(source_file, backup_path)
                    self.stats['skipped_count'] += 1
                    self.stats['copied_size_bytes'] += source_info.size
                    self.logger.log_file_operation(
                        "SKIP", source_file, backup_path, "SAME_CONTENT"
                    )
                    return True, f"内容相同，跳过: {backup_path}"
                else:
                    # 文件内容不同，生成唯一路径
                    backup_path = self.generate_unique_backup_path(base_backup_path)
            
            # 执行复制
            def copy_progress(copied, total):
                # 这里可以添加单文件复制进度回调
                pass
            
            copy_operation = self.copier.copy_file(
                source_file, backup_path, copy_progress, auto_rename=False
            )
            
            if copy_operation.result == CopyResult.SUCCESS:
                # 记录备份成功
                self.detector.add_backup_record(source_file, backup_path)
                self.stats['success_count'] += 1
                self.stats['copied_size_bytes'] += copy_operation.bytes_copied
                
                self.logger.log_file_operation(
                    "COPY", source_file, backup_path, "SUCCESS"
                )
                self.enhanced_logger.log_file_operation(
                    "COPY", source_file, "SUCCESS", 
                    file_size=copy_operation.bytes_copied, target_path=backup_path
                )
                return True, f"备份成功: {backup_path}"
            
            elif copy_operation.result == CopyResult.SKIPPED:
                self.stats['skipped_count'] += 1
                self.logger.log_file_operation(
                    "COPY", source_file, backup_path, "SKIPPED", copy_operation.error_message
                )
                return True, f"跳过: {copy_operation.error_message}"
            
            elif copy_operation.result == CopyResult.DISK_FULL:
                self.logger.log_disk_space_warning(0, copy_operation.bytes_copied / (1024*1024))
                self.stats['error_count'] += 1
                return False, "磁盘空间不足"
            
            else:
                self.stats['error_count'] += 1
                self.logger.log_file_operation(
                    "COPY", source_file, backup_path, "ERROR", copy_operation.error_message
                )
                self.enhanced_logger.log_file_operation(
                    "COPY", source_file, "ERROR", 
                    error_message=copy_operation.error_message, target_path=backup_path
                )
                return False, copy_operation.error_message
        
        except Exception as e:
            self.stats['error_count'] += 1
            error_msg = f"备份文件时发生异常: {str(e)}"
            self.logger.error(error_msg)
            return False, error_msg
    
    def _copy_progress_callback(self, source_path: str, target_path: str, bytes_copied: int):
        """复制进度回调函数"""
        # 更新进度管理器
        self.progress_manager.update_progress(
            os.path.basename(source_path),
            bytes_copied
        )
    
    def _run_batch_backup(self, file_list: List[str]):
        """运行批量备份"""
        try:
            # 准备需要备份的文件对（传入的文件列表已经是过滤后需要备份的文件）
            file_pairs = []
            
            for file_path in file_list:
                try:
                    # 生成基础备份路径
                    base_backup_path = self.generate_base_backup_path(file_path)
                    
                    # 检查文件是否已备份（基于期望的备份路径）
                    is_backed_up, existing_backup = self.detector.is_file_backed_up(file_path, base_backup_path)
                    
                    if is_backed_up:
                        # 文件已备份，跳过
                        self.stats['skipped_count'] += 1
                        try:
                            file_size = os.path.getsize(file_path)
                            self.stats['copied_size_bytes'] += file_size
                        except OSError:
                            pass
                        self.logger.log_file_operation(
                            "SKIP", file_path, existing_backup, "ALREADY_BACKED_UP"
                        )
                        continue
                    
                    # 文件需要备份，使用基础备份路径
                    backup_path = base_backup_path
                    
                    # 如果基础路径已存在，检查是否为相同内容的文件
                    if os.path.exists(backup_path):
                        # 获取源文件和现有备份文件的信息（计算哈希值进行精确比较）
                        source_info = self.detector.get_file_info(file_path, calculate_hash=True)
                        backup_info = self.detector.get_file_info(backup_path, calculate_hash=True)
                        
                        if source_info and backup_info and source_info.is_same_content(backup_info):
                            # 文件内容相同，跳过备份并更新索引
                            self.detector.add_backup_record(file_path, backup_path)
                            self.stats['skipped_count'] += 1
                            self.stats['copied_size_bytes'] += source_info.size
                            self.logger.log_file_operation(
                                "SKIP", file_path, backup_path, "SAME_CONTENT"
                            )
                            continue
                        else:
                            # 文件内容不同，生成唯一路径
                            backup_path = self.generate_unique_backup_path(base_backup_path)
                    
                    file_pairs.append((file_path, backup_path))
                
                except Exception as e:
                    error_msg = f"准备备份文件 {file_path} 时发生错误: {str(e)}"
                    self.logger.error(error_msg)
                    self.stats['error_count'] += 1
            
            if not file_pairs:
                self.logger.info("没有文件需要备份")
                return
            
            self.logger.info(f"开始批量备份 {len(file_pairs)} 个文件...")
            
            # 执行批量复制
            batch_result = self.enhanced_copier.copy_files_batch(file_pairs)
            
            # 处理批量复制结果
            for operation in batch_result.operations:
                if operation.result == CopyResult.SUCCESS:
                    self.stats['success_count'] += 1
                    self.stats['copied_size_bytes'] += operation.bytes_copied
                    
                    # 添加备份记录
                    self.detector.add_backup_record(operation.source_path, operation.target_path)
                    
                    self.logger.log_file_operation(
                        "COPY", operation.source_path, operation.target_path, "SUCCESS"
                    )
                else:
                    self.stats['error_count'] += 1
                    self.logger.log_file_operation(
                        "COPY", operation.source_path, operation.target_path, 
                        operation.result.value.upper(), operation.error_message
                    )
            
            # 记录批量操作统计
            self.logger.info(
                f"批量备份完成: 成功 {batch_result.successful_files}, "
                f"失败 {batch_result.failed_files}, 跳过 {batch_result.skipped_files}, "
                f"平均速度 {batch_result.get_average_speed_mbps():.2f} MB/s"
            )
            
        except Exception as e:
            error_msg = f"批量备份过程中发生错误: {str(e)}"
            self.logger.error(error_msg)
            self.stats['error_count'] += len(file_pairs) if 'file_pairs' in locals() else 0
    
    @log_performance()
    def run_streaming_backup(self) -> bool:
        """执行流式备份（内存优化版本）"""
        self.stats['start_time'] = time.time()
        
        try:
            # 验证环境
            if not self.validate_environment():
                return False
            
            # 记录备份开始
            self.logger.log_backup_start(
                self.config.get_source_directory(),
                self.config.get_target_directory()
            )
            self.enhanced_logger.log_operation("流式备份任务", "开始", 
                                             source=self.config.get_source_directory(),
                                             target=self.config.get_target_directory())
            
            source_dir = self.config.get_source_directory()
            self.logger.info(f"开始流式备份: {source_dir}")
            
            # 快速获取目录统计信息
            dir_stats = self.enhanced_scanner.get_directory_stats(source_dir)
            self.logger.info(f"发现 {dir_stats.total_files} 个文件，总大小: {dir_stats.total_size / (1024*1024):.2f} MB")
            
            if dir_stats.errors:
                for error in dir_stats.errors:
                    self.logger.warning(f"扫描错误: {error}")
            
            if dir_stats.total_files == 0:
                self.logger.info("源目录中没有找到需要备份的文件")
                return True
            
            # 更新统计信息
            self.stats['total_files'] = dir_stats.total_files
            self.stats['total_size_bytes'] = dir_stats.total_size
            
            # 开始进度管理
            self.progress_manager.start_backup(
                dir_stats.total_files,
                dir_stats.total_size
            )
            
            # 流式处理文件（优化分块大小）
            processed_count = 0
            chunk_size = self.config.get("scan_chunk_size", 500)  # 减少分块大小以优化内存
            
            for file_chunk in self.enhanced_scanner.scan_files_chunked(source_dir, chunk_size=chunk_size):
                # 过滤需要备份的文件
                files_to_backup = []
                skipped_count = 0
                
                for file_path in file_chunk:
                    backup_path = self.generate_base_backup_path(file_path)
                    is_backed_up, existing_backup = self.detector.is_file_backed_up(file_path, backup_path)
                    
                    if not is_backed_up:
                        files_to_backup.append(file_path)
                    else:
                        skipped_count += 1
                        try:
                            file_size = os.path.getsize(file_path)
                            self.stats['copied_size_bytes'] += file_size
                        except OSError:
                            pass
                        self.logger.log_file_operation(
                            "SKIP", file_path, existing_backup or backup_path, "ALREADY_BACKED_UP"
                        )
                
                self.stats['skipped_count'] += skipped_count
                
                # 批量备份这一块文件
                if files_to_backup:
                    self._run_batch_backup(files_to_backup)
                
                processed_count += len(file_chunk)
                
                # 更新进度（减少日志频率）
                if processed_count % 200 == 0 and dir_stats.total_files > 0:
                    progress = (processed_count / dir_stats.total_files) * 100
                    self.logger.info(f"处理进度: {progress:.1f}% ({processed_count}/{dir_stats.total_files})，已复制: {self.stats['success_count']}，跳过: {self.stats['skipped_count']}")
                
                # 定期内存清理
                if processed_count % 1000 == 0:
                    import gc
                    gc.collect()
            
            # 完成备份
            backup_stats = self.progress_manager.finish_backup()
            
            # 更新最终统计
            self.stats['end_time'] = time.time()
            self.stats.update(backup_stats)
            
            # 记录备份结束
            final_stats = {
                'total_files': self.stats['total_files'],
                'success_count': self.stats['success_count'],
                'skipped_count': self.stats['skipped_count'],
                'error_count': self.stats['error_count'],
                'total_size_mb': self.stats['total_size_bytes'] / (1024 * 1024),
                'copied_size_mb': self.stats['copied_size_bytes'] / (1024 * 1024),
                'total_time': self.stats['end_time'] - self.stats['start_time']
            }
            
            self.logger.log_backup_end(final_stats)
            
            # 清理无效记录
            cleaned_count = self.detector.cleanup_invalid_records()
            if cleaned_count > 0:
                self.logger.info(f"清理了 {cleaned_count} 个无效的备份记录")
            
            self.logger.info("流式备份完成")
            
            # 显示备份摘要
            self.print_summary()
            
            return True
            
        except Exception as e:
            self.logger.critical(f"流式备份过程中发生严重错误: {str(e)}")
            return False
    
    @log_performance()
    def run_backup_with_recovery(self) -> bool:
        """执行带错误处理和断点续传的备份"""
        self.stats['start_time'] = time.time()
        
        try:
            # 验证环境
            if not self.validate_environment():
                return False
            
            self.enhanced_logger.log_operation("恢复备份任务", "开始", 
                                             source=self.config.get_source_directory(),
                                             target=self.config.get_target_directory())
            
            # 检查是否可以恢复之前的备份
            if self.error_handler.can_resume_backup():
                resume_info = self.error_handler.get_resume_info()
                self.logger.info(f"发现未完成的备份会话: {resume_info['session_id']}")
                self.logger.info(f"进度: {resume_info['progress']:.1f}% ({resume_info['completed_files']}/{resume_info['completed_files'] + resume_info['pending_files']})")
                
                # 询问用户是否恢复（在实际应用中可以通过配置控制）
                should_resume = self.config.get("auto_resume", True)
                if should_resume:
                    return self._resume_backup()
            
            # 开始新的备份会话
            return self._start_new_backup_with_recovery()
            
        except Exception as e:
            self.logger.critical(f"备份过程中发生严重错误: {str(e)}")
            return False
    
    def _resume_backup(self) -> bool:
        """恢复备份"""
        self.logger.info("恢复之前的备份会话...")
        
        backup_state = self.error_handler.backup_state
        if not backup_state:
            self.logger.error("无法获取备份状态")
            return False
        
        # 更新统计信息
        self.stats['total_files'] = backup_state.total_files
        self.stats['total_size_bytes'] = backup_state.total_size
        self.stats['success_count'] = len(backup_state.completed_files)
        self.stats['error_count'] = len(backup_state.failed_files)
        
        # 开始进度管理
        self.progress_manager.start_backup(
            backup_state.total_files,
            backup_state.total_size
        )
        
        # 处理待备份文件
        pending_files = [Path(f) for f in backup_state.pending_files]
        return self._backup_files_with_recovery(pending_files)
    
    def _start_new_backup_with_recovery(self) -> bool:
        """开始新的带恢复功能的备份"""
        # 记录备份开始
        source_dir = self.config.get_source_directory()
        self.logger.log_backup_start(source_dir, self.config.get_target_directory())
        self.logger.info(f"开始备份: {source_dir}")
        
        # 扫描文件
        scan_result = self.scan_source_directory()
        
        if scan_result.total_files == 0:
            self.logger.info("源目录中没有找到需要备份的文件")
            return True
        
        # 过滤需要备份的文件
        files_to_backup = []
        for file_path in scan_result.files:
            backup_path = self.generate_base_backup_path(file_path)
            is_backed_up, existing_backup = self.detector.is_file_backed_up(file_path, backup_path)
            
            if not is_backed_up:
                files_to_backup.append(file_path)
            else:
                self.stats['skipped_count'] += 1
                try:
                    file_size = os.path.getsize(file_path)
                    self.stats['copied_size_bytes'] += file_size
                except OSError:
                    pass
        
        # 更新统计信息
        self.stats['total_files'] = scan_result.total_files
        self.stats['total_size_bytes'] = scan_result.total_size
        
        # 开始备份会话
        session_id = self.error_handler.start_backup_session(
            len(files_to_backup),
            sum(os.path.getsize(f) for f in files_to_backup if os.path.exists(f)),
            [str(f) for f in files_to_backup]
        )
        
        self.logger.info(f"开始备份会话: {session_id}")
        self.logger.info(f"需要备份 {len(files_to_backup)} 个文件")
        
        # 开始进度管理
        self.progress_manager.start_backup(
            len(files_to_backup),
            sum(os.path.getsize(f) for f in files_to_backup if os.path.exists(f))
        )
        
        # 执行备份
        return self._backup_files_with_recovery(files_to_backup)
    
    def _backup_files_with_recovery(self, files_to_backup: List[str]) -> bool:
        """执行带恢复功能的文件备份"""
        success_count = 0
        
        for file_path in files_to_backup:
            try:
                # 生成目标路径
                backup_path = self.generate_base_backup_path(file_path)
                
                # 执行文件复制
                result = self._copy_file_with_recovery(file_path, backup_path)
                
                if result:
                    success_count += 1
                    self.stats['success_count'] += 1
                    
                    # 更新检查点
                    try:
                        file_size = os.path.getsize(file_path)
                        self.error_handler.update_checkpoint(str(file_path), file_size)
                        self.stats['copied_size_bytes'] += file_size
                    except OSError:
                        pass
                    
                    # 添加到检测器
                    self.detector.add_backup_record(file_path, backup_path)
                    self.logger.log_file_operation("COPY", file_path, backup_path, "SUCCESS")
                else:
                    self.stats['error_count'] += 1
                    self.error_handler.mark_file_failed(str(file_path))
                    self.logger.log_file_operation("COPY", file_path, backup_path, "FAILED")
                
            except Exception as e:
                self.logger.error(f"处理文件时发生错误 {file_path}: {e}")
                self.stats['error_count'] += 1
                self.error_handler.mark_file_failed(str(file_path))
        
        # 完成备份
        backup_stats = self.progress_manager.finish_backup()
        self.stats['end_time'] = time.time()
        self.stats.update(backup_stats)
        
        # 结束备份会话
        self.error_handler.finish_backup_session()
        
        # 记录备份结束
        final_stats = {
            'total_files': self.stats['total_files'],
            'success_count': self.stats['success_count'],
            'skipped_count': self.stats['skipped_count'],
            'error_count': self.stats['error_count'],
            'total_size_mb': self.stats['total_size_bytes'] / (1024 * 1024),
            'copied_size_mb': self.stats['copied_size_bytes'] / (1024 * 1024),
            'total_time': self.stats['end_time'] - self.stats['start_time']
        }
        
        self.logger.log_backup_end(final_stats)
        
        # 显示错误摘要
        error_summary = self.error_handler.get_error_summary()
        if error_summary['total_errors'] > 0:
            self.logger.warning(f"备份过程中遇到 {error_summary['total_errors']} 个错误")
            for error_type, count in error_summary['error_types'].items():
                self.logger.warning(f"  {error_type}: {count} 个")
        
        # 清理无效记录
        cleaned_count = self.detector.cleanup_invalid_records()
        if cleaned_count > 0:
            self.logger.info(f"清理了 {cleaned_count} 个无效的备份记录")
        
        self.logger.info("备份完成")
        
        # 显示备份摘要
        self.print_summary()
        
        return success_count > 0 or self.stats['skipped_count'] > 0
    
    def _copy_file_with_recovery(self, source_path: str, target_path: str) -> bool:
        """带恢复功能的文件复制"""
        max_attempts = 3
        attempt = 0
        
        while attempt < max_attempts:
            try:
                # 执行文件复制
                def copy_progress(copied, total):
                    # 这里可以添加单文件复制进度回调
                    pass
                
                copy_operation = self.copier.copy_file(
                    source_path, target_path, copy_progress
                )
                
                if copy_operation.result == CopyResult.SUCCESS:
                    return True
                elif copy_operation.result == CopyResult.SKIPPED:
                    return True
                else:
                    attempt += 1
                    if attempt < max_attempts:
                        time.sleep(1)  # 等待1秒后重试
                    
            except Exception as e:
                # 使用错误处理器处理错误
                recovery_action = self.error_handler.handle_error(e, str(source_path), str(target_path))
                
                if recovery_action == RecoveryAction.RETRY:
                    attempt += 1
                    if attempt < max_attempts:
                        self.logger.warning(f"重试复制文件 {source_path} (尝试 {attempt}/{max_attempts})")
                        time.sleep(2 ** attempt)  # 指数退避
                    continue
                elif recovery_action == RecoveryAction.SKIP:
                    self.logger.warning(f"跳过文件 {source_path}: {e}")
                    return False
                elif recovery_action == RecoveryAction.ABORT:
                    self.logger.error(f"严重错误，中止备份: {e}")
                    raise
                elif recovery_action == RecoveryAction.MANUAL_INTERVENTION:
                    self.logger.error(f"需要手动干预的错误 {source_path}: {e}")
                    return False
                
                break
        
        return False
    
    @log_performance()
    def run_backup(self) -> bool:
        """执行备份任务"""
        self.stats['start_time'] = time.time()
        
        try:
            # 验证环境
            if not self.validate_environment():
                return False
            
            # 记录备份开始
            self.logger.log_backup_start(
                self.config.get_source_directory(),
                self.config.get_target_directory()
            )
            self.enhanced_logger.log_operation("备份任务", "开始", 
                                             source=self.config.get_source_directory(),
                                             target=self.config.get_target_directory())
            
            # 扫描源目录
            scan_result = self.scan_source_directory()
            if scan_result.total_files == 0:
                self.logger.info("源目录中没有找到需要备份的文件")
                return True
            
            # 计算实际需要备份的文件数量
            files_to_backup = []
            for file_path in scan_result.files:
                backup_path = self.generate_base_backup_path(file_path)
                is_backed_up, existing_backup = self.detector.is_file_backed_up(file_path, backup_path)
                if not is_backed_up:
                    files_to_backup.append(file_path)
                else:
                    self.stats['skipped_count'] += 1
                    try:
                        file_size = os.path.getsize(file_path)
                        self.stats['copied_size_bytes'] += file_size
                    except OSError:
                        pass
                    self.logger.log_file_operation(
                        "SKIP", file_path, existing_backup or backup_path, "ALREADY_BACKED_UP"
                    )
            
            # 更新统计信息
            self.stats['total_files'] = scan_result.total_files
            self.stats['total_size_bytes'] = scan_result.total_size
            
            # 开始进度管理（使用实际需要备份的文件数量）
            actual_backup_count = len(files_to_backup)
            if actual_backup_count == 0:
                self.logger.info("所有文件都已备份，无需处理")
                return True
                
            self.progress_manager.start_backup(
                actual_backup_count,
                sum(os.path.getsize(f) for f in files_to_backup if os.path.exists(f))
            )
            
            # 检查是否使用批量模式
            use_batch_mode = self.config.get("use_batch_mode", True) and len(files_to_backup) > 10
            
            if use_batch_mode:
                # 批量备份模式
                self._run_batch_backup(files_to_backup)
            else:
                # 逐个备份文件
                for i, file_path in enumerate(files_to_backup, 1):
                    try:
                        file_size = os.path.getsize(file_path)
                        success, message = self.backup_file(file_path)
                        
                        # 更新进度
                        self.progress_manager.update_progress(
                            file_path,
                            file_size if success else 0
                        )
                        
                        if not success:
                            self.progress_manager.add_error(f"{file_path}: {message}")
                    
                    except Exception as e:
                        error_msg = f"处理文件 {file_path} 时发生错误: {str(e)}"
                        self.progress_manager.add_error(error_msg)
                        self.stats['error_count'] += 1
            
            # 完成备份
            backup_stats = self.progress_manager.finish_backup()
            
            # 更新最终统计
            self.stats['end_time'] = time.time()
            self.stats.update(backup_stats)
            
            # 记录备份结束
            final_stats = {
                'total_files': self.stats['total_files'],
                'success_count': self.stats['success_count'],
                'skipped_count': self.stats['skipped_count'],
                'error_count': self.stats['error_count'],
                'total_size_mb': self.stats['total_size_bytes'] / (1024 * 1024),
                'copied_size_mb': self.stats['copied_size_bytes'] / (1024 * 1024),
                'total_time': self.stats['end_time'] - self.stats['start_time']
            }
            
            self.logger.log_backup_end(final_stats)
            
            # 清理无效记录
            cleaned_count = self.detector.cleanup_invalid_records()
            if cleaned_count > 0:
                self.logger.info(f"清理了 {cleaned_count} 个无效的备份记录")
            
            return True
        
        except Exception as e:
            self.logger.critical(f"备份过程中发生严重错误: {str(e)}")
            return False
    
    def print_summary(self):
        """打印备份摘要"""
        print("\n" + "=" * 60)
        print("备份摘要")
        print("=" * 60)
        print(f"总文件数: {self.stats['total_files']}")
        print(f"成功备份: {self.stats['success_count']}")
        print(f"跳过文件: {self.stats['skipped_count']}")
        print(f"失败文件: {self.stats['error_count']}")
        print(f"总大小: {self.stats['total_size_bytes'] / (1024*1024):.2f} MB")
        print(f"已处理: {self.stats['copied_size_bytes'] / (1024*1024):.2f} MB")
        
        if self.stats['end_time'] > self.stats['start_time']:
            duration = self.stats['end_time'] - self.stats['start_time']
            print(f"耗时: {duration:.2f} 秒")
            
            if self.stats['copied_size_bytes'] > 0:
                speed = (self.stats['copied_size_bytes'] / (1024*1024)) / duration
                print(f"平均速度: {speed:.2f} MB/s")
        
        print("=" * 60)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="文件备份工具")
    parser.add_argument("-c", "--config", default="backup_config.json",
                       help="配置文件路径")
    parser.add_argument("-s", "--source", help="源目录路径")
    parser.add_argument("-t", "--target", help="目标目录路径")
    parser.add_argument("--dry-run", action="store_true",
                       help="试运行模式，不实际复制文件")
    parser.add_argument("--cleanup", action="store_true",
                       help="清理无效的备份记录")
    parser.add_argument("--stats", action="store_true",
                       help="显示备份统计信息")
    parser.add_argument("--validate-config", action="store_true",
                       help="仅验证配置文件")
    parser.add_argument("--generate-config", action="store_true",
                       help="生成配置文件")
    
    args = parser.parse_args()
    
    try:
        # 如果只是验证配置
        if args.validate_config:
            try:
                backup_tool = BackupTool(args.config)
                config_dict = backup_tool.config.get_all_config()
                validation_result = backup_tool.config_validator.validate_config(config_dict)
                
                if validation_result.is_valid:
                    print("✅ 配置文件验证通过")
                    if validation_result.warnings:
                        print("⚠️ 配置警告:")
                        for warning in validation_result.warnings:
                            print(f"  - {warning}")
                    if validation_result.infos:
                        print("ℹ️ 配置信息:")
                        for info in validation_result.infos:
                            print(f"  - {info}")
                    sys.exit(0)
                else:
                    print("❌ 配置文件验证失败:")
                    for error in validation_result.errors:
                        print(f"  - {error}")
                    print("\n💡 修复建议:")
                    print("  1. 检查源目录和目标目录路径是否正确")
                    print("  2. 确保目标目录有足够的写入权限")
                    print("  3. 检查排除规则的语法是否正确")
                    print(f"  4. 运行 'python {sys.argv[0]} --generate-config' 重新生成配置")
                    sys.exit(1)
            except Exception as e:
                print(f"❌ 配置文件加载失败: {e}")
                print(f"💡 提示: 运行 'python {sys.argv[0]} --generate-config' 生成新的配置文件")
                sys.exit(1)
        
        # 如果是生成配置
        if args.generate_config:
            print("🔧 开始生成配置文件...")
            print("💡 提示: 请根据提示输入配置信息，按 Ctrl+C 可随时退出")
            # 这里可以添加交互式配置生成逻辑
            print(f"配置文件将保存到: {args.config}")
            return
        
        # 创建备份工具实例
        backup_tool = BackupTool(args.config)
        
        # 处理命令行参数
        if args.source:
            backup_tool.config.set_source_directory(args.source)
        
        if args.target:
            backup_tool.config.set_target_directory(args.target)
        
        # 处理特殊命令
        if args.cleanup:
            print("清理无效备份记录...")
            cleaned = backup_tool.detector.cleanup_invalid_records()
            print(f"清理了 {cleaned} 个无效记录")
            return
        
        if args.stats:
            print("备份统计信息:")
            backup_tool.detector.print_stats()
            return
        
        if args.dry_run:
            print("试运行模式 - 不会实际复制文件")
            # 这里可以添加试运行逻辑
            scan_result = backup_tool.scan_source_directory()
            print(f"将要备份 {scan_result.total_files} 个文件，总大小 {scan_result.get_total_size_mb()} MB")
            return
        
        # 执行备份前进行详细的配置验证
        print("🔍 验证配置...")
        config_dict = backup_tool.config.get_all_config()
        validation_result = backup_tool.config_validator.validate_config(config_dict)
        
        if not validation_result.is_valid:
            print("❌ 配置验证失败，无法开始备份:")
            for error in validation_result.errors:
                print(f"  - {error}")
            print("\n💡 修复建议:")
            print("  1. 检查源目录和目标目录路径是否正确")
            print("  2. 确保目标目录有足够的写入权限")
            print("  3. 检查排除规则的语法是否正确")
            print(f"  4. 运行 'python {sys.argv[0]} --validate-config -c {args.config}' 详细检查配置")
            print(f"  5. 运行 'python {sys.argv[0]} --generate-config' 重新生成配置")
            sys.exit(1)
        
        # 显示配置警告（如果有）
        if validation_result.warnings:
            print("⚠️ 配置警告:")
            for warning in validation_result.warnings:
                print(f"  - {warning}")
        
        # 执行备份
        print("开始备份任务...")
        
        # 初始化增强版日志系统
        from logger_enhanced import LoggerManager
        logger_manager = LoggerManager()
        logger_manager.configure_all_loggers(backup_tool.config.get_all_config())
        
        if backup_tool.config.get("enable_recovery", True):
            # 使用带错误恢复的备份模式
            success = backup_tool.run_backup_with_recovery()
        elif backup_tool.config.get("use_streaming_mode", False):
            # 使用流式备份模式（内存优化）
            success = backup_tool.run_streaming_backup()
        else:
            success = backup_tool.run_backup()
        
        # 显示摘要
        backup_tool.print_summary()
        
        if success:
            print("\n✅ 备份任务完成！")
            sys.exit(0)
        else:
            print("\n❌ 备份任务失败！")
            print(f"💡 提示: 运行 'python {sys.argv[0]} --validate-config -c {args.config}' 检查配置")
            sys.exit(1)
    
    except KeyboardInterrupt:
        print("\n⚠️ 用户中断备份任务")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 程序发生错误: {str(e)}")
        print(f"💡 提示: 运行 'python {sys.argv[0]} --validate-config -c {args.config}' 检查配置")
        sys.exit(1)

if __name__ == "__main__":
    main()