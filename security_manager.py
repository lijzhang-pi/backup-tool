#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安全管理器模块
提供文件权限检查、路径遍历防护和敏感信息保护功能
"""

import os
import stat
import re
import hashlib
import logging
from pathlib import Path
from typing import List, Dict, Set, Optional, Tuple
from dataclasses import dataclass
from enum import Enum


class SecurityLevel(Enum):
    """安全级别枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SecurityRisk(Enum):
    """安全风险类型"""
    PATH_TRAVERSAL = "path_traversal"
    PERMISSION_DENIED = "permission_denied"
    SENSITIVE_DATA = "sensitive_data"
    SYMLINK_ATTACK = "symlink_attack"
    EXECUTABLE_FILE = "executable_file"
    HIDDEN_FILE = "hidden_file"
    LARGE_FILE = "large_file"


@dataclass
class SecurityIssue:
    """安全问题数据类"""
    risk_type: SecurityRisk
    level: SecurityLevel
    path: str
    description: str
    recommendation: str
    details: Optional[Dict] = None


class SecurityManager:
    """安全管理器类"""
    
    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        
        # 默认安全配置
        self.max_file_size = self.config.get('max_file_size', 10 * 1024 * 1024 * 1024)  # 10GB
        self.allowed_extensions = set(self.config.get('allowed_extensions', []))
        self.blocked_extensions = set(self.config.get('blocked_extensions', [
            '.exe', '.bat', '.cmd', '.com', '.scr', '.pif', '.vbs', '.js', '.jar'
        ]))
        # 敏感数据检测模式
        default_patterns = [
            r'password\s*[=:]\s*\S+',
            r'api[_-]?key\s*[=:]\s*\S+',
            r'secret\s*[=:]\s*\S+',
            r'token\s*[=:]\s*\S+',
            r'private[_-]?key\s*[=:]\s*\S+',
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
            r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b',  # Credit card
            r'\b\d{3}-\d{2}-\d{4}\b'  # SSN
        ]
        self.sensitive_patterns = self.config.get('sensitive_patterns', default_patterns)
        
        # 编译正则表达式
        self.compiled_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in self.sensitive_patterns]
        
        # 安全问题收集器
        self.security_issues: List[SecurityIssue] = []
    
    def validate_path(self, path: str, base_path: Optional[str] = None) -> Tuple[bool, List[SecurityIssue]]:
        """验证路径安全性"""
        issues = []
        
        try:
            # 规范化路径
            normalized_path = os.path.normpath(os.path.abspath(path))
            
            # 检查路径遍历攻击
            if self._check_path_traversal(normalized_path, base_path):
                issues.append(SecurityIssue(
                    risk_type=SecurityRisk.PATH_TRAVERSAL,
                    level=SecurityLevel.HIGH,
                    path=path,
                    description="检测到路径遍历攻击尝试",
                    recommendation="使用安全的路径处理方法，避免使用相对路径",
                    details={"normalized_path": normalized_path, "base_path": base_path}
                ))
            
            # 检查符号链接攻击
            if os.path.islink(path):
                link_target = os.readlink(path)
                if self._check_symlink_security(path, link_target, base_path):
                    issues.append(SecurityIssue(
                        risk_type=SecurityRisk.SYMLINK_ATTACK,
                        level=SecurityLevel.MEDIUM,
                        path=path,
                        description="检测到潜在的符号链接攻击",
                        recommendation="验证符号链接目标的安全性",
                        details={"link_target": link_target}
                    ))
            
            # 检查隐藏文件
            if self._is_hidden_file(path):
                issues.append(SecurityIssue(
                    risk_type=SecurityRisk.HIDDEN_FILE,
                    level=SecurityLevel.LOW,
                    path=path,
                    description="检测到隐藏文件",
                    recommendation="确认是否需要备份隐藏文件"
                ))
            
        except Exception as e:
            self.logger.error(f"路径验证失败: {path}, 错误: {e}")
            return False, issues
        
        return len(issues) == 0, issues
    
    def check_file_permissions(self, file_path: str) -> Tuple[bool, List[SecurityIssue]]:
        """检查文件权限"""
        issues = []
        
        try:
            if not os.path.exists(file_path):
                return False, [SecurityIssue(
                    risk_type=SecurityRisk.PERMISSION_DENIED,
                    level=SecurityLevel.MEDIUM,
                    path=file_path,
                    description="文件不存在",
                    recommendation="检查文件路径是否正确"
                )]
            
            # 检查读取权限
            if not os.access(file_path, os.R_OK):
                issues.append(SecurityIssue(
                    risk_type=SecurityRisk.PERMISSION_DENIED,
                    level=SecurityLevel.HIGH,
                    path=file_path,
                    description="没有文件读取权限",
                    recommendation="检查文件权限设置"
                ))
            
            # 获取文件状态
            file_stat = os.stat(file_path)
            file_mode = file_stat.st_mode
            
            # 检查可执行文件
            if stat.S_ISREG(file_mode) and (file_mode & stat.S_IEXEC):
                file_ext = os.path.splitext(file_path)[1].lower()
                if file_ext in self.blocked_extensions:
                    issues.append(SecurityIssue(
                        risk_type=SecurityRisk.EXECUTABLE_FILE,
                        level=SecurityLevel.HIGH,
                        path=file_path,
                        description="检测到可执行文件",
                        recommendation="谨慎处理可执行文件，考虑是否需要备份",
                        details={"extension": file_ext, "permissions": oct(file_mode)}
                    ))
            
            # 检查文件大小
            if file_stat.st_size > self.max_file_size:
                issues.append(SecurityIssue(
                    risk_type=SecurityRisk.LARGE_FILE,
                    level=SecurityLevel.MEDIUM,
                    path=file_path,
                    description="文件过大",
                    recommendation="考虑是否需要备份大文件",
                    details={"size": file_stat.st_size, "max_size": self.max_file_size}
                ))
            
        except Exception as e:
            self.logger.error(f"权限检查失败: {file_path}, 错误: {e}")
            return False, issues
        
        return len(issues) == 0, issues
    
    def scan_sensitive_data(self, file_path: str, max_scan_size: int = 1024 * 1024) -> List[SecurityIssue]:
        """扫描敏感数据"""
        issues = []
        
        try:
            # 检查文件扩展名
            file_ext = os.path.splitext(file_path)[1].lower()
            text_extensions = {'.txt', '.log', '.conf', '.config', '.ini', '.json', '.xml', '.yaml', '.yml', '.py', '.js', '.sql'}
            
            if file_ext not in text_extensions:
                return issues
            
            # 检查文件大小
            file_size = os.path.getsize(file_path)
            if file_size > max_scan_size:
                self.logger.warning(f"文件过大，跳过敏感数据扫描: {file_path}")
                return issues
            
            # 读取文件内容
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read(max_scan_size)
            except UnicodeDecodeError:
                # 尝试其他编码
                with open(file_path, 'r', encoding='latin-1', errors='ignore') as f:
                    content = f.read(max_scan_size)
            
            # 扫描敏感模式
            for i, pattern in enumerate(self.compiled_patterns):
                matches = pattern.findall(content)
                if matches:
                    # 计算匹配内容的哈希值（用于去重和隐私保护）
                    match_hashes = [hashlib.md5(match.encode()).hexdigest()[:8] for match in matches]
                    
                    issues.append(SecurityIssue(
                        risk_type=SecurityRisk.SENSITIVE_DATA,
                        level=SecurityLevel.HIGH,
                        path=file_path,
                        description=f"检测到敏感数据模式 #{i+1}",
                        recommendation="检查文件是否包含敏感信息，考虑加密或排除备份",
                        details={
                            "pattern_index": i,
                            "match_count": len(matches),
                            "match_hashes": match_hashes
                        }
                    ))
        
        except Exception as e:
            self.logger.error(f"敏感数据扫描失败: {file_path}, 错误: {e}")
        
        return issues
    
    def _check_path_traversal(self, path: str, base_path: Optional[str] = None) -> bool:
        """检查路径遍历攻击"""
        # 检查危险的路径模式
        dangerous_patterns = ['../', '..\\', '%2e%2e%2f', '%2e%2e%5c']
        path_lower = path.lower()
        
        for pattern in dangerous_patterns:
            if pattern in path_lower:
                return True
        
        # 如果提供了基础路径，检查是否超出范围
        if base_path:
            try:
                base_real = os.path.realpath(base_path)
                path_real = os.path.realpath(path)
                return not path_real.startswith(base_real)
            except Exception:
                return True
        
        return False
    
    def _check_symlink_security(self, link_path: str, target_path: str, base_path: Optional[str] = None) -> bool:
        """检查符号链接安全性"""
        try:
            # 检查目标路径是否安全
            if self._check_path_traversal(target_path, base_path):
                return True
            
            # 检查是否指向系统敏感目录
            sensitive_dirs = ['/etc', '/sys', '/proc', '/dev', '/root']
            target_real = os.path.realpath(target_path)
            
            for sensitive_dir in sensitive_dirs:
                if target_real.startswith(sensitive_dir):
                    return True
            
            return False
        except Exception:
            return True
    
    def _is_hidden_file(self, path: str) -> bool:
        """检查是否为隐藏文件"""
        filename = os.path.basename(path)
        return filename.startswith('.') and filename not in ['.', '..']
    
    def generate_security_report(self) -> Dict:
        """生成安全报告"""
        report = {
            "total_issues": len(self.security_issues),
            "issues_by_level": {},
            "issues_by_type": {},
            "recommendations": [],
            "issues": []
        }
        
        # 按级别统计
        for level in SecurityLevel:
            count = sum(1 for issue in self.security_issues if issue.level == level)
            report["issues_by_level"][level.value] = count
        
        # 按类型统计
        for risk_type in SecurityRisk:
            count = sum(1 for issue in self.security_issues if issue.risk_type == risk_type)
            report["issues_by_type"][risk_type.value] = count
        
        # 收集建议
        recommendations = set()
        for issue in self.security_issues:
            recommendations.add(issue.recommendation)
        report["recommendations"] = list(recommendations)
        
        # 详细问题列表
        for issue in self.security_issues:
            report["issues"].append({
                "type": issue.risk_type.value,
                "level": issue.level.value,
                "path": issue.path,
                "description": issue.description,
                "recommendation": issue.recommendation,
                "details": issue.details
            })
        
        return report
    
    def add_security_issue(self, issue: SecurityIssue):
        """添加安全问题"""
        self.security_issues.append(issue)
    
    def clear_issues(self):
        """清除所有安全问题"""
        self.security_issues.clear()
    
    def get_high_risk_issues(self) -> List[SecurityIssue]:
        """获取高风险问题"""
        return [issue for issue in self.security_issues 
                if issue.level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]]
    
    def is_path_safe(self, path: str, base_path: Optional[str] = None) -> bool:
        """快速检查路径是否安全"""
        is_safe, _ = self.validate_path(path, base_path)
        return is_safe
    
    def sanitize_path(self, path: str) -> str:
        """清理路径"""
        # 移除危险字符
        sanitized = re.sub(r'[<>:"|?*]', '_', path)
        
        # 规范化路径
        sanitized = os.path.normpath(sanitized)
        
        # 移除多余的点和斜杠
        sanitized = re.sub(r'\.{2,}', '.', sanitized)
        sanitized = re.sub(r'[/\\]{2,}', os.sep, sanitized)
        
        return sanitized


def main():
    """主函数 - 用于测试"""
    # 创建安全管理器
    security_manager = SecurityManager()
    
    # 测试路径
    test_paths = [
        "/Users/test/normal_file.txt",
        "/Users/test/../../../etc/passwd",
        "/Users/test/.hidden_file",
        "/Users/test/script.exe"
    ]
    
    print("=== 安全检查测试 ===")
    for path in test_paths:
        print(f"\n检查路径: {path}")
        
        # 路径验证
        is_safe, issues = security_manager.validate_path(path)
        print(f"路径安全: {is_safe}")
        
        if issues:
            for issue in issues:
                print(f"  - {issue.level.value}: {issue.description}")
                security_manager.add_security_issue(issue)
    
    # 生成报告
    report = security_manager.generate_security_report()
    print(f"\n=== 安全报告 ===")
    print(f"总问题数: {report['total_issues']}")
    print(f"按级别统计: {report['issues_by_level']}")
    print(f"按类型统计: {report['issues_by_type']}")


if __name__ == "__main__":
    main()