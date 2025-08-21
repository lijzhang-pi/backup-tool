#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置验证模块
提供配置文件schema验证和友好的错误提示
"""

import os
import json
from pathlib import Path
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from enum import Enum


class ValidationLevel(Enum):
    """验证级别"""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    infos: List[str]
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []
        if self.infos is None:
            self.infos = []
    
    def add_message(self, level: ValidationLevel, message: str):
        """添加验证消息"""
        if level == ValidationLevel.ERROR:
            self.errors.append(message)
            self.is_valid = False
        elif level == ValidationLevel.WARNING:
            self.warnings.append(message)
        elif level == ValidationLevel.INFO:
            self.infos.append(message)
    
    def has_issues(self) -> bool:
        """是否有问题"""
        return len(self.errors) > 0 or len(self.warnings) > 0
    
    def get_summary(self) -> str:
        """获取验证摘要"""
        summary = []
        if self.errors:
            summary.append(f"错误: {len(self.errors)} 个")
        if self.warnings:
            summary.append(f"警告: {len(self.warnings)} 个")
        if self.infos:
            summary.append(f"信息: {len(self.infos)} 个")
        
        if not summary:
            return "配置验证通过"
        return "配置验证结果: " + ", ".join(summary)


class ConfigValidator:
    """配置验证器"""
    
    def __init__(self):
        """初始化验证器"""
        self.schema = self._get_config_schema()
    
    def _get_config_schema(self) -> Dict[str, Any]:
        """获取配置schema"""
        return {
            "source_directory": {
                "type": "string",
                "required": True,
                "description": "源目录路径",
                "validator": self._validate_directory_path
            },
            "target_directory": {
                "type": "string",
                "required": True,
                "description": "目标目录路径",
                "validator": self._validate_target_directory
            },
            "log_file": {
                "type": "string",
                "required": False,
                "default": "backup.log",
                "description": "日志文件路径",
                "validator": self._validate_log_file
            },
            "enable_logging": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否启用日志"
            },
            "show_progress": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否显示进度"
            },
            "backup_hidden_files": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否备份隐藏文件"
            },
            "max_log_size_mb": {
                "type": "number",
                "required": False,
                "default": 10,
                "min": 1,
                "max": 1000,
                "description": "最大日志文件大小(MB)"
            },
            "exclude_extensions": {
                "type": "array",
                "required": False,
                "default": [".tmp", ".temp"],
                "description": "排除的文件扩展名",
                "validator": self._validate_extensions
            },
            "exclude_directories": {
                "type": "array",
                "required": False,
                "default": [".git", "__pycache__"],
                "description": "排除的目录名"
            },
            "max_workers": {
                "type": "integer",
                "required": False,
                "default": 4,
                "min": 1,
                "max": 32,
                "description": "最大工作线程数"
            },
            "use_batch_mode": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否使用批量模式"
            },
            "verify_copy": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否验证复制"
            },
            "buffer_size_mb": {
                "type": "number",
                "required": False,
                "default": 1,
                "min": 0.1,
                "max": 100,
                "description": "缓冲区大小(MB)"
            },
            "scan_chunk_size": {
                "type": "integer",
                "required": False,
                "default": 1000,
                "min": 100,
                "max": 10000,
                "description": "扫描分块大小"
            },
            "use_streaming_mode": {
                "type": "boolean",
                "required": False,
                "default": False,
                "description": "是否使用流式模式"
            },
            "memory_limit_mb": {
                "type": "integer",
                "required": False,
                "default": 512,
                "min": 128,
                "max": 8192,
                "description": "内存限制(MB)"
            },
            "enable_recovery": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否启用错误恢复"
            },
            "auto_resume": {
                "type": "boolean",
                "required": False,
                "default": True,
                "description": "是否自动恢复备份"
            },
            "max_retry_attempts": {
                "type": "integer",
                "required": False,
                "default": 3,
                "min": 1,
                "max": 10,
                "description": "最大重试次数"
            },
            "retry_delay_seconds": {
                "type": "number",
                "required": False,
                "default": 2,
                "min": 0.1,
                "max": 60,
                "description": "重试延迟(秒)"
            }
        }
    
    def validate_config(self, config: Dict[str, Any]) -> ValidationResult:
        """验证配置"""
        result = ValidationResult(is_valid=True, errors=[], warnings=[], infos=[])
        
        # 检查必需字段
        self._validate_required_fields(config, result)
        
        # 验证每个字段
        for key, value in config.items():
            if key in self.schema:
                self._validate_field(key, value, result)
            else:
                result.add_message(
                    ValidationLevel.WARNING,
                    f"未知的配置项: '{key}'，将被忽略"
                )
        
        # 检查字段间的依赖关系
        self._validate_field_dependencies(config, result)
        
        # 性能建议
        self._provide_performance_suggestions(config, result)
        
        return result
    
    def _validate_required_fields(self, config: Dict[str, Any], result: ValidationResult):
        """验证必需字段"""
        for key, schema in self.schema.items():
            if schema.get("required", False) and key not in config:
                result.add_message(
                    ValidationLevel.ERROR,
                    f"缺少必需的配置项: '{key}' - {schema.get('description', '')}"
                )
    
    def _validate_field(self, key: str, value: Any, result: ValidationResult):
        """验证单个字段"""
        schema = self.schema[key]
        field_type = schema.get("type")
        description = schema.get("description", key)
        
        # 类型验证
        if not self._validate_type(value, field_type):
            result.add_message(
                ValidationLevel.ERROR,
                f"配置项 '{key}' 类型错误: 期望 {field_type}，实际 {type(value).__name__}"
            )
            return
        
        # 范围验证
        if field_type in ["number", "integer"]:
            self._validate_numeric_range(key, value, schema, result)
        
        # 自定义验证器
        if "validator" in schema:
            try:
                schema["validator"](key, value, result)
            except Exception as e:
                result.add_message(
                    ValidationLevel.ERROR,
                    f"验证配置项 '{key}' 时发生错误: {e}"
                )
    
    def _validate_type(self, value: Any, expected_type: str) -> bool:
        """验证类型"""
        type_mapping = {
            "string": str,
            "integer": int,
            "number": (int, float),
            "boolean": bool,
            "array": list,
            "object": dict
        }
        
        expected_python_type = type_mapping.get(expected_type)
        if expected_python_type is None:
            return True
        
        return isinstance(value, expected_python_type)
    
    def _validate_numeric_range(self, key: str, value: Union[int, float], 
                              schema: Dict[str, Any], result: ValidationResult):
        """验证数值范围"""
        min_val = schema.get("min")
        max_val = schema.get("max")
        
        if min_val is not None and value < min_val:
            result.add_message(
                ValidationLevel.ERROR,
                f"配置项 '{key}' 值 {value} 小于最小值 {min_val}"
            )
        
        if max_val is not None and value > max_val:
            result.add_message(
                ValidationLevel.ERROR,
                f"配置项 '{key}' 值 {value} 大于最大值 {max_val}"
            )
    
    def _validate_directory_path(self, key: str, value: str, result: ValidationResult):
        """验证目录路径"""
        path = Path(value)
        
        if not path.exists():
            result.add_message(
                ValidationLevel.ERROR,
                f"源目录不存在: {value}"
            )
        elif not path.is_dir():
            result.add_message(
                ValidationLevel.ERROR,
                f"路径不是目录: {value}"
            )
        elif not os.access(path, os.R_OK):
            result.add_message(
                ValidationLevel.ERROR,
                f"没有读取权限: {value}"
            )
    
    def _validate_target_directory(self, key: str, value: str, result: ValidationResult):
        """验证目标目录路径"""
        path = Path(value)
        
        # 检查父目录是否存在
        parent_dir = path.parent
        if not parent_dir.exists():
            result.add_message(
                ValidationLevel.ERROR,
                f"目标目录的父目录不存在: {parent_dir}"
            )
            return
        
        # 如果目标目录不存在，检查是否可以创建
        if not path.exists():
            try:
                path.mkdir(parents=True, exist_ok=True)
                result.add_message(
                    ValidationLevel.INFO,
                    f"将创建目标目录: {value}"
                )
            except Exception as e:
                result.add_message(
                    ValidationLevel.ERROR,
                    f"无法创建目标目录 {value}: {e}"
                )
        else:
            # 检查写入权限
            if not os.access(path, os.W_OK):
                result.add_message(
                    ValidationLevel.ERROR,
                    f"没有写入权限: {value}"
                )
    
    def _validate_log_file(self, key: str, value: str, result: ValidationResult):
        """验证日志文件路径"""
        log_path = Path(value)
        
        # 检查父目录
        parent_dir = log_path.parent
        if not parent_dir.exists():
            try:
                parent_dir.mkdir(parents=True, exist_ok=True)
                result.add_message(
                    ValidationLevel.INFO,
                    f"将创建日志目录: {parent_dir}"
                )
            except Exception as e:
                result.add_message(
                    ValidationLevel.ERROR,
                    f"无法创建日志目录 {parent_dir}: {e}"
                )
        elif not os.access(parent_dir, os.W_OK):
            result.add_message(
                ValidationLevel.ERROR,
                f"日志目录没有写入权限: {parent_dir}"
            )
    
    def _validate_extensions(self, key: str, value: List[str], result: ValidationResult):
        """验证文件扩展名"""
        for ext in value:
            if not isinstance(ext, str):
                result.add_message(
                    ValidationLevel.ERROR,
                    f"文件扩展名必须是字符串: {ext}"
                )
            elif not ext.startswith('.'):
                result.add_message(
                    ValidationLevel.WARNING,
                    f"文件扩展名建议以'.'开头: {ext}"
                )
    
    def _validate_field_dependencies(self, config: Dict[str, Any], result: ValidationResult):
        """验证字段间的依赖关系"""
        # 检查流式模式和批量模式的冲突
        if config.get("use_streaming_mode") and config.get("use_batch_mode"):
            result.add_message(
                ValidationLevel.WARNING,
                "同时启用流式模式和批量模式可能导致性能问题"
            )
        
        # 检查内存限制和工作线程数的合理性
        memory_limit = config.get("memory_limit_mb", 512)
        max_workers = config.get("max_workers", 4)
        if memory_limit < max_workers * 50:  # 每个线程至少需要50MB
            result.add_message(
                ValidationLevel.WARNING,
                f"内存限制 {memory_limit}MB 对于 {max_workers} 个工作线程可能不足"
            )
    
    def _provide_performance_suggestions(self, config: Dict[str, Any], result: ValidationResult):
        """提供性能建议"""
        # 大文件建议
        buffer_size = config.get("buffer_size_mb", 1)
        if buffer_size < 1:
            result.add_message(
                ValidationLevel.INFO,
                "对于大文件备份，建议增加缓冲区大小以提高性能"
            )
        
        # 多线程建议
        max_workers = config.get("max_workers", 4)
        if max_workers == 1:
            result.add_message(
                ValidationLevel.INFO,
                "启用多线程可以显著提高备份性能"
            )
        
        # 验证建议
        if not config.get("verify_copy", True):
            result.add_message(
                ValidationLevel.WARNING,
                "禁用复制验证可能导致数据完整性问题"
            )
    
    def get_config_template(self) -> Dict[str, Any]:
        """获取配置模板"""
        template = {}
        for key, schema in self.schema.items():
            if "default" in schema:
                template[key] = schema["default"]
            else:
                # 根据类型提供示例值
                field_type = schema.get("type")
                if field_type == "string":
                    template[key] = f"<{schema.get('description', key)}>"
                elif field_type == "boolean":
                    template[key] = True
                elif field_type in ["integer", "number"]:
                    template[key] = schema.get("min", 1)
                elif field_type == "array":
                    template[key] = []
                elif field_type == "object":
                    template[key] = {}
        
        return template
    
    def generate_config_documentation(self) -> str:
        """生成配置文档"""
        doc = "# 备份工具配置文档\n\n"
        
        for key, schema in self.schema.items():
            doc += f"## {key}\n"
            doc += f"- **类型**: {schema.get('type')}\n"
            doc += f"- **描述**: {schema.get('description', '无描述')}\n"
            doc += f"- **必需**: {'是' if schema.get('required') else '否'}\n"
            
            if "default" in schema:
                doc += f"- **默认值**: {schema['default']}\n"
            
            if "min" in schema or "max" in schema:
                range_info = []
                if "min" in schema:
                    range_info.append(f"最小值: {schema['min']}")
                if "max" in schema:
                    range_info.append(f"最大值: {schema['max']}")
                doc += f"- **范围**: {', '.join(range_info)}\n"
            
            doc += "\n"
        
        return doc