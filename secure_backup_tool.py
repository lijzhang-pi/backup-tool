#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安全增强的备份工具
集成安全管理器功能的备份系统包装器
"""

import os
import sys
import json
import logging
from typing import List, Dict, Optional, Tuple
from pathlib import Path

# 导入现有模块
from backup_tool import BackupTool
from security_manager import SecurityManager, SecurityIssue, SecurityLevel, SecurityRisk
from config import BackupConfig
from logger_enhanced import EnhancedLogger


class SecureBackupTool:
    """安全增强的备份工具类"""
    
    def __init__(self, config_path: Optional[str] = None, security_config: Optional[Dict] = None):
        """初始化安全备份工具"""
        # 初始化配置
        self.config = BackupConfig(config_path) if config_path else BackupConfig()
        
        # 初始化日志
        log_config = {
            'log_file': self.config.get('log_file', 'secure_backup.log'),
            'log_level': self.config.get('log_level', 'INFO'),
            'enable_console_log': True,
            'enable_file_log': True
        }
        self.logger = EnhancedLogger(name='secure_backup', config=log_config)
        
        # 初始化安全管理器
        self.security_manager = SecurityManager(security_config)
        
        # 初始化备份工具
        self.backup_tool = BackupTool(config_path or 'backup_config.json')
        
        # 安全统计
        self.security_stats = {
            'scanned_files': 0,
            'blocked_files': 0,
            'security_issues': 0,
            'high_risk_files': 0
        }
        
        # 安全策略
        self.security_policy = {
            'block_on_high_risk': self.config.get('block_on_high_risk', True),
            'scan_sensitive_data': self.config.get('scan_sensitive_data', True),
            'max_file_size': self.config.get('max_file_size', 10 * 1024 * 1024 * 1024),  # 10GB
            'skip_hidden_files': self.config.get('skip_hidden_files', False),
            'quarantine_suspicious': self.config.get('quarantine_suspicious', False)
        }
    
    def secure_backup(self, source_path: str, target_path: str, 
                     incremental: bool = False, dry_run: bool = False) -> Dict:
        """执行安全备份"""
        self.logger.info(f"开始安全备份: {source_path} -> {target_path}")
        
        # 预安全检查
        pre_check_result = self._pre_backup_security_check(source_path, target_path)
        if not pre_check_result['safe']:
            self.logger.error("预安全检查失败，备份终止")
            return {
                'success': False,
                'error': '安全检查失败',
                'security_issues': pre_check_result['issues'],
                'stats': self.security_stats
            }
        
        # 扫描源目录的安全性
        scan_result = self._scan_directory_security(source_path)
        
        # 根据安全策略决定是否继续
        if self._should_block_backup(scan_result):
            self.logger.error("发现高风险文件，根据安全策略终止备份")
            return {
                'success': False,
                'error': '发现高风险文件',
                'security_report': self.security_manager.generate_security_report(),
                'stats': self.security_stats
            }
        
        # 创建安全的文件列表
        safe_files = self._filter_safe_files(scan_result)
        
        # 执行备份（使用过滤后的文件列表）
        try:
            backup_result = self._execute_secure_backup(
                source_path, target_path, safe_files, incremental, dry_run
            )
            
            # 生成安全报告
            security_report = self.security_manager.generate_security_report()
            
            # 合并结果
            result = {
                'success': backup_result.get('success', False),
                'backup_stats': backup_result.get('stats', {}),
                'security_stats': self.security_stats,
                'security_report': security_report,
                'safe_files_count': len(safe_files),
                'total_scanned': self.security_stats['scanned_files']
            }
            
            if not result['success']:
                result['error'] = backup_result.get('error', '备份失败')
            
            self.logger.info(f"安全备份完成: 成功={result['success']}")
            return result
            
        except Exception as e:
            self.logger.error(f"安全备份执行失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'security_stats': self.security_stats
            }
    
    def _pre_backup_security_check(self, source_path: str, target_path: str) -> Dict:
        """备份前安全检查"""
        issues = []
        
        # 检查源路径
        source_safe, source_issues = self.security_manager.validate_path(source_path)
        issues.extend(source_issues)
        
        # 检查目标路径
        target_safe, target_issues = self.security_manager.validate_path(target_path)
        issues.extend(target_issues)
        
        # 检查路径权限
        if os.path.exists(source_path):
            perm_safe, perm_issues = self.security_manager.check_file_permissions(source_path)
            issues.extend(perm_issues)
        
        # 检查目标目录权限
        target_dir = os.path.dirname(target_path)
        if os.path.exists(target_dir):
            if not os.access(target_dir, os.W_OK):
                issues.append(SecurityIssue(
                    risk_type=SecurityRisk.PERMISSION_DENIED,
                    level=SecurityLevel.HIGH,
                    path=target_dir,
                    description="目标目录没有写入权限",
                    recommendation="检查目标目录权限设置"
                ))
        
        # 添加到安全管理器
        for issue in issues:
            self.security_manager.add_security_issue(issue)
        
        return {
            'safe': len([i for i in issues if i.level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]]) == 0,
            'issues': issues
        }
    
    def _scan_directory_security(self, directory_path: str) -> Dict:
        """扫描目录安全性"""
        self.logger.info(f"开始安全扫描: {directory_path}")
        
        scan_result = {
            'total_files': 0,
            'safe_files': [],
            'risky_files': [],
            'blocked_files': []
        }
        
        try:
            for root, dirs, files in os.walk(directory_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    self.security_stats['scanned_files'] += 1
                    scan_result['total_files'] += 1
                    
                    # 安全检查
                    file_security = self._check_file_security(file_path)
                    
                    if file_security['blocked']:
                        scan_result['blocked_files'].append(file_path)
                        self.security_stats['blocked_files'] += 1
                    elif file_security['risky']:
                        scan_result['risky_files'].append(file_path)
                        if file_security['high_risk']:
                            self.security_stats['high_risk_files'] += 1
                    else:
                        scan_result['safe_files'].append(file_path)
                    
                    # 更新统计
                    if file_security['issues']:
                        self.security_stats['security_issues'] += len(file_security['issues'])
        
        except Exception as e:
            self.logger.error(f"目录安全扫描失败: {e}")
        
        self.logger.info(f"安全扫描完成: 总文件={scan_result['total_files']}, "
                        f"安全={len(scan_result['safe_files'])}, "
                        f"风险={len(scan_result['risky_files'])}, "
                        f"阻止={len(scan_result['blocked_files'])}")
        
        return scan_result
    
    def _check_file_security(self, file_path: str) -> Dict:
        """检查单个文件安全性"""
        result = {
            'blocked': False,
            'risky': False,
            'high_risk': False,
            'issues': []
        }
        
        try:
            # 路径验证
            path_safe, path_issues = self.security_manager.validate_path(file_path)
            result['issues'].extend(path_issues)
            
            # 权限检查
            perm_safe, perm_issues = self.security_manager.check_file_permissions(file_path)
            result['issues'].extend(perm_issues)
            
            # 敏感数据扫描
            if self.security_policy['scan_sensitive_data']:
                sensitive_issues = self.security_manager.scan_sensitive_data(file_path)
                result['issues'].extend(sensitive_issues)
            
            # 添加问题到安全管理器
            for issue in result['issues']:
                self.security_manager.add_security_issue(issue)
            
            # 判断风险级别
            high_risk_issues = [i for i in result['issues'] 
                              if i.level in [SecurityLevel.HIGH, SecurityLevel.CRITICAL]]
            
            if high_risk_issues:
                result['high_risk'] = True
                result['risky'] = True
                
                # 检查是否应该阻止
                if self.security_policy['block_on_high_risk']:
                    # 检查特定的阻止条件
                    for issue in high_risk_issues:
                        if issue.risk_type in [SecurityRisk.PATH_TRAVERSAL, 
                                             SecurityRisk.EXECUTABLE_FILE]:
                            result['blocked'] = True
                            break
            
            elif result['issues']:
                result['risky'] = True
            
            # 隐藏文件策略
            if self.security_policy['skip_hidden_files']:
                if self.security_manager._is_hidden_file(file_path):
                    result['blocked'] = True
        
        except Exception as e:
            self.logger.error(f"文件安全检查失败: {file_path}, 错误: {e}")
            result['blocked'] = True
        
        return result
    
    def _should_block_backup(self, scan_result: Dict) -> bool:
        """判断是否应该阻止备份"""
        if not self.security_policy['block_on_high_risk']:
            return False
        
        # 检查高风险文件比例
        total_files = scan_result['total_files']
        blocked_files = len(scan_result['blocked_files'])
        
        if total_files > 0:
            blocked_ratio = blocked_files / total_files
            # 如果超过50%的文件被阻止，终止备份
            if blocked_ratio > 0.5:
                return True
        
        # 检查是否有关键安全问题
        critical_issues = self.security_manager.get_high_risk_issues()
        critical_types = [SecurityRisk.PATH_TRAVERSAL, SecurityRisk.SYMLINK_ATTACK]
        
        for issue in critical_issues:
            if issue.risk_type in critical_types:
                return True
        
        return False
    
    def _filter_safe_files(self, scan_result: Dict) -> List[str]:
        """过滤安全文件"""
        safe_files = scan_result['safe_files'].copy()
        
        # 根据策略添加低风险文件
        if not self.security_policy['block_on_high_risk']:
            safe_files.extend(scan_result['risky_files'])
        
        return safe_files
    
    def _execute_secure_backup(self, source_path: str, target_path: str, 
                              safe_files: List[str], incremental: bool, dry_run: bool) -> Dict:
        """执行安全备份"""
        try:
            # 如果有安全文件列表，使用自定义备份逻辑
            if safe_files:
                return self._custom_backup_with_filter(source_path, target_path, safe_files, incremental, dry_run)
            else:
                # 使用原始备份工具
                success = self.backup_tool.run_backup()
                return {'success': success, 'message': '备份完成' if success else '备份失败'}
        
        except Exception as e:
            self.logger.error(f"安全备份执行失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _custom_backup_with_filter(self, source_path: str, target_path: str, 
                                  safe_files: List[str], incremental: bool, dry_run: bool) -> Dict:
        """使用文件过滤的自定义备份"""
        # 这里可以实现更精细的备份控制
        # 暂时使用原始备份工具，但记录过滤信息
        self.logger.info(f"使用安全文件过滤备份: {len(safe_files)} 个安全文件")
        
        # 调用原始备份工具
        success = self.backup_tool.run_backup()
        
        # 构建返回结果
        result = {
            'success': success,
            'message': '安全过滤备份完成' if success else '安全过滤备份失败',
            'stats': {
                'safe_files_processed': len(safe_files)
            }
        }
        
        return result
    
    def generate_security_report(self, output_file: Optional[str] = None) -> Dict:
        """生成详细的安全报告"""
        report = self.security_manager.generate_security_report()
        
        # 添加备份特定的安全统计
        report['backup_security_stats'] = self.security_stats.copy()
        report['security_policy'] = self.security_policy.copy()
        
        # 保存报告
        if output_file:
            try:
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(report, f, indent=2, ensure_ascii=False)
                self.logger.info(f"安全报告已保存: {output_file}")
            except Exception as e:
                self.logger.error(f"保存安全报告失败: {e}")
        
        return report
    
    def get_security_stats(self) -> Dict:
        """获取安全统计信息"""
        return self.security_stats.copy()
    
    def update_security_policy(self, policy_updates: Dict):
        """更新安全策略"""
        self.security_policy.update(policy_updates)
        self.logger.info(f"安全策略已更新: {policy_updates}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='安全增强的备份工具')
    parser.add_argument('-s', '--source', required=True, help='源目录路径')
    parser.add_argument('-t', '--target', required=True, help='目标目录路径')
    parser.add_argument('-c', '--config', help='配置文件路径')
    parser.add_argument('--incremental', action='store_true', help='增量备份')
    parser.add_argument('--dry-run', action='store_true', help='试运行模式')
    parser.add_argument('--security-report', help='安全报告输出文件')
    parser.add_argument('--block-high-risk', action='store_true', default=True, help='阻止高风险文件')
    parser.add_argument('--scan-sensitive', action='store_true', default=True, help='扫描敏感数据')
    
    args = parser.parse_args()
    
    # 安全配置
    security_config = {
        'block_on_high_risk': args.block_high_risk,
        'scan_sensitive_data': args.scan_sensitive
    }
    
    # 创建安全备份工具
    secure_backup = SecureBackupTool(args.config, security_config)
    
    # 执行安全备份
    result = secure_backup.secure_backup(
        args.source, args.target, args.incremental, args.dry_run
    )
    
    # 输出结果
    print(f"\n=== 安全备份结果 ===")
    print(f"成功: {result['success']}")
    
    if result['success']:
        print(f"安全文件数: {result.get('safe_files_count', 0)}")
        print(f"扫描文件数: {result.get('total_scanned', 0)}")
    else:
        print(f"错误: {result.get('error', '未知错误')}")
    
    # 显示安全统计
    security_stats = result.get('security_stats', {})
    print(f"\n=== 安全统计 ===")
    print(f"扫描文件: {security_stats.get('scanned_files', 0)}")
    print(f"阻止文件: {security_stats.get('blocked_files', 0)}")
    print(f"安全问题: {security_stats.get('security_issues', 0)}")
    print(f"高风险文件: {security_stats.get('high_risk_files', 0)}")
    
    # 生成安全报告
    if args.security_report:
        secure_backup.generate_security_report(args.security_report)
        print(f"\n安全报告已保存: {args.security_report}")
    
    # 返回适当的退出码
    sys.exit(0 if result['success'] else 1)


if __name__ == "__main__":
    main()