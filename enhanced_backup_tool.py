#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强的备份工具主程序
集成UI增强、安全功能和所有优化
"""

import os
import sys
import argparse
import time
import json
from pathlib import Path
from typing import Dict, List, Optional

# 导入核心模块
from backup_tool import BackupTool
from secure_backup_tool import SecureBackupTool
from ui_enhancements import (
    ColoredOutput, EnhancedProgressBar, ProgressConfig, ProgressStyle,
    InteractiveConfigWizard, Color
)
from config import BackupConfig
from logger_enhanced import EnhancedLogger


class EnhancedBackupApplication:
    """增强的备份应用程序"""
    
    def __init__(self):
        self.colored_output = ColoredOutput()
        self.config = None
        self.backup_tool = None
        self.secure_backup_tool = None
        self.logger = None
    
    def run(self, args):
        """运行应用程序"""
        try:
            # 显示欢迎信息
            self._show_welcome()
            
            # 处理配置向导
            if args.wizard:
                self._run_config_wizard()
                return
            
            # 加载配置
            self._load_config(args.config)
            
            # 处理命令行参数覆盖配置文件设置
            if args.source:
                print(self.colored_output.info(f"命令行参数覆盖源目录: {args.source}"))
                self.config.config['source_directory'] = args.source
            if args.target:
                print(self.colored_output.info(f"命令行参数覆盖目标目录: {args.target}"))
                self.config.config['target_directory'] = args.target
            
            # 初始化工具
            self._initialize_tools()
            
            # 执行备份
            if args.secure:
                self._run_secure_backup(args)
            else:
                self._run_standard_backup(args)
            
        except KeyboardInterrupt:
            print(self.colored_output.warning("\n用户中断操作"))
            sys.exit(1)
        except Exception as e:
            print(self.colored_output.error(f"应用程序错误: {e}"))
            sys.exit(1)
    
    def _show_welcome(self):
        """显示欢迎信息"""
        welcome_text = """
╔══════════════════════════════════════════════════════════════╗
║                    增强备份工具 v2.0                        ║
║                                                              ║
║  ✨ 特性:                                                   ║
║    • 高性能多线程备份                                       ║
║    • 智能增量备份                                           ║
║    • 安全扫描与防护                                         ║
║    • 美观的用户界面                                         ║
║    • 断点续传支持                                           ║
║    • 交互式配置向导                                         ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""
        print(self.colored_output.colorize(welcome_text, Color.CYAN, bold=True))
    
    def _run_config_wizard(self):
        """运行配置向导"""
        wizard = InteractiveConfigWizard(self.colored_output)
        config_data = wizard.run_wizard()
        
        print(self.colored_output.success("\n配置向导完成！"))
        print(self.colored_output.info("您现在可以使用生成的配置文件运行备份。"))
    
    def _load_config(self, config_path: str):
        """加载配置"""
        try:
            if not config_path:
                print(self.colored_output.warning("未指定配置文件"))
                print(self.colored_output.info("使用默认配置或运行 --wizard 创建配置"))
                # 创建默认配置
                self.config = BackupConfig()
                print(self.colored_output.success("使用默认配置"))
                return
            
            if not os.path.exists(config_path):
                print(self.colored_output.warning(f"配置文件不存在: {config_path}"))
                print(self.colored_output.info("使用默认配置或运行 --wizard 创建配置"))
                # 创建默认配置
                self.config = BackupConfig()
                print(self.colored_output.success("使用默认配置"))
                return
            
            self.config = BackupConfig(config_path)
            print(self.colored_output.success(f"配置加载成功: {config_path}"))
            
        except Exception as e:
            print(self.colored_output.error(f"配置加载失败: {e}"))
            raise
    
    def _initialize_tools(self):
        """初始化工具"""
        try:
            # 初始化日志
            log_config = {
                'log_file': 'enhanced_backup.log',
                'log_level': self.config.get('log_level', 'INFO'),
                'max_file_size': 10 * 1024 * 1024,  # 10MB
                'backup_count': 5
            }
            
            self.logger = EnhancedLogger(
                name='enhanced_backup',
                config=log_config
            )
            
            # 创建临时配置文件以传递给BackupTool
            import tempfile
            import json
            
            # 创建临时配置文件
            temp_config = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
            json.dump(self.config.config, temp_config, indent=2)
            temp_config.close()
            
            # 初始化备份工具（使用修改后的配置）
            self.backup_tool = BackupTool(temp_config.name)
            
            # 初始化安全备份工具
            self.secure_backup_tool = SecureBackupTool()
            
            # 清理临时文件
            os.unlink(temp_config.name)
            
            print(self.colored_output.success("工具初始化完成"))
            
        except Exception as e:
            print(self.colored_output.error(f"工具初始化失败: {e}"))
            raise
    
    def _run_standard_backup(self, args):
        """运行标准备份"""
        print(self.colored_output.highlight("\n=== 开始标准备份 ==="))
        
        # 显示备份信息
        source = self.config.get_source_directory()
        target = self.config.get_target_directory()
        
        print(f"源目录: {self.colored_output.highlight(source)}")
        print(f"目标目录: {self.colored_output.highlight(target)}")
        print(f"模式: {self.colored_output.highlight('增量备份' if args.incremental else '完整备份')}")
        
        if args.dry_run:
            print(self.colored_output.warning("试运行模式 - 不会实际复制文件"))
        
        print()
        
        # 执行备份
        start_time = time.time()
        
        try:
            # 替换backup_tool的progress_manager为自定义的进度条
            original_progress_manager = self.backup_tool.progress_manager
            
            # 创建自定义进度管理器
            progress_bar = None
            
            class CustomProgressManager:
                 def __init__(self, colored_output):
                     self.total_files = 0
                     self.current_files = 0
                     self.errors = []
                     self.colored_output = colored_output
                 
                 def start_backup(self, total_files, total_bytes=0):
                     nonlocal progress_bar
                     self.total_files = total_files
                     self.current_files = 0
                     
                     if total_files > 0:
                         config = ProgressConfig(
                             style=ProgressStyle.MODERN,
                             width=50,
                             color=Color.CYAN,
                             complete_color=Color.GREEN
                         )
                         progress_bar = EnhancedProgressBar(total_files, config, self.colored_output)
                         # 初始化进度条显示
                         progress_bar.set_progress(0, "开始备份...")
                 
                 def update_progress(self, current_file, bytes_processed=0):
                     self.current_files += 1
                     if progress_bar:
                         progress_bar.set_progress(self.current_files, f"处理: {os.path.basename(current_file)}")
                 
                 def add_error(self, error_message):
                     self.errors.append(error_message)
                 
                 def finish_backup(self):
                     if progress_bar:
                         progress_bar.finish("备份完成")
                     
                     return {
                         'total_files': self.total_files,
                         'processed_files': self.current_files,
                         'error_count': len(self.errors)
                     }
            
            # 替换进度管理器
            self.backup_tool.progress_manager = CustomProgressManager(self.colored_output)
            
            # 执行备份
            success = self.backup_tool.run_backup()
            
            # 恢复原始进度管理器
            self.backup_tool.progress_manager = original_progress_manager
            
            elapsed_time = time.time() - start_time
            
            if success:
                print(self.colored_output.success(f"\n✓ 备份完成! 耗时: {elapsed_time:.2f}秒"))
                self._show_backup_stats()
            else:
                print(self.colored_output.error("\n✗ 备份失败"))
                
        except Exception as e:
            print(self.colored_output.error(f"\n备份过程中发生错误: {e}"))
            raise
    
    def _run_secure_backup(self, args):
        """运行安全备份"""
        print(self.colored_output.highlight("\n=== 开始安全备份 ==="))
        
        # 显示安全选项
        security_options = []
        if args.scan_sensitive:
            security_options.append("敏感数据扫描")
        if args.block_high_risk:
            security_options.append("阻止高风险文件")
        
        if security_options:
            print(f"安全选项: {self.colored_output.highlight(', '.join(security_options))}")
        
        # 显示备份信息
        source = self.config.get_source_directory()
        target = self.config.get_target_directory()
        
        print(f"源目录: {self.colored_output.highlight(source)}")
        print(f"目标目录: {self.colored_output.highlight(target)}")
        
        if args.dry_run:
            print(self.colored_output.warning("试运行模式 - 不会实际复制文件"))
        
        print()
        
        # 执行安全备份
        start_time = time.time()
        
        try:
            result = self.secure_backup_tool.secure_backup(
                source_path=source,
                target_path=target,
                incremental=args.incremental,
                dry_run=args.dry_run
            )
            
            elapsed_time = time.time() - start_time
            
            if result.get('success', False):
                print(self.colored_output.success(f"\n✓ 安全备份完成! 耗时: {elapsed_time:.2f}秒"))
                self._show_security_stats(result)
            else:
                error_msg = result.get('error', '未知错误')
                print(self.colored_output.error(f"\n✗ 安全备份失败: {error_msg}"))
            
            # 生成安全报告
            if args.security_report:
                report = self.secure_backup_tool.generate_security_report(args.security_report)
                print(self.colored_output.info(f"安全报告已保存: {args.security_report}"))
                
        except Exception as e:
            print(self.colored_output.error(f"\n安全备份过程中发生错误: {e}"))
            raise
    
    def _show_backup_stats(self):
        """显示备份统计信息"""
        if not hasattr(self.backup_tool, 'stats'):
            return
        
        stats = self.backup_tool.stats
        
        print(self.colored_output.highlight("\n=== 备份统计 ==="))
        print(f"总文件数: {self.colored_output.colorize(str(stats.get('total_files', 0)), Color.CYAN)}")
        print(f"成功备份: {self.colored_output.colorize(str(stats.get('success_count', 0)), Color.GREEN)}")
        print(f"跳过文件: {self.colored_output.colorize(str(stats.get('skipped_count', 0)), Color.YELLOW)}")
        print(f"失败文件: {self.colored_output.colorize(str(stats.get('error_count', 0)), Color.RED)}")
        
        total_size_mb = stats.get('total_size_bytes', 0) / (1024 * 1024)
        copied_size_mb = stats.get('copied_size_bytes', 0) / (1024 * 1024)
        
        print(f"总大小: {self.colored_output.colorize(f'{total_size_mb:.2f} MB', Color.CYAN)}")
        print(f"复制大小: {self.colored_output.colorize(f'{copied_size_mb:.2f} MB', Color.GREEN)}")
    
    def _show_security_stats(self, result: Dict):
        """显示安全统计信息"""
        security_stats = self.secure_backup_tool.get_security_stats()
        
        print(self.colored_output.highlight("\n=== 安全统计 ==="))
        print(f"扫描文件: {self.colored_output.colorize(str(security_stats.get('scanned_files', 0)), Color.CYAN)}")
        print(f"安全文件: {self.colored_output.colorize(str(result.get('safe_files_count', 0)), Color.GREEN)}")
        print(f"阻止文件: {self.colored_output.colorize(str(security_stats.get('blocked_files', 0)), Color.RED)}")
        print(f"安全问题: {self.colored_output.colorize(str(security_stats.get('security_issues', 0)), Color.YELLOW)}")
        print(f"高风险文件: {self.colored_output.colorize(str(security_stats.get('high_risk_files', 0)), Color.RED)}")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="增强的备份工具 - 集成UI增强、安全功能和性能优化",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  %(prog)s --wizard                           # 运行配置向导
  %(prog)s -c config.json                     # 使用指定配置文件
  %(prog)s -c config.json --secure            # 运行安全备份
  %(prog)s -s /source -t /target --dry-run    # 试运行备份
  %(prog)s --secure --scan-sensitive --block-high-risk  # 完整安全备份
"""
    )
    
    # 基本选项
    parser.add_argument('-c', '--config', 
                       help='配置文件路径')
    parser.add_argument('--wizard', action='store_true',
                       help='运行交互式配置向导')
    
    # 备份选项
    parser.add_argument('-s', '--source',
                       help='源目录路径')
    parser.add_argument('-t', '--target', 
                       help='目标目录路径')
    parser.add_argument('--incremental', action='store_true',
                       help='启用增量备份')
    parser.add_argument('--dry-run', action='store_true',
                       help='试运行模式（不实际复制文件）')
    
    # 安全选项
    parser.add_argument('--secure', action='store_true',
                       help='启用安全备份模式')
    parser.add_argument('--scan-sensitive', action='store_true',
                       help='扫描敏感数据')
    parser.add_argument('--block-high-risk', action='store_true',
                       help='阻止高风险文件备份')
    parser.add_argument('--security-report',
                       help='安全报告输出文件')
    
    # UI选项
    parser.add_argument('--no-color', action='store_true',
                       help='禁用彩色输出')
    parser.add_argument('--progress-style', 
                       choices=['classic', 'modern', 'minimal', 'fancy'],
                       default='modern',
                       help='进度条样式')
    
    # 调试选项
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='详细输出')
    parser.add_argument('--debug', action='store_true',
                       help='调试模式')
    
    args = parser.parse_args()
    
    # 创建应用程序实例
    app = EnhancedBackupApplication()
    
    # 如果禁用颜色，更新输出设置
    if args.no_color:
        app.colored_output = ColoredOutput(enable_color=False)
    
    # 运行应用程序
    app.run(args)


if __name__ == "__main__":
    main()