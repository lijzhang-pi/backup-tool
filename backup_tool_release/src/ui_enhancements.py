#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户界面增强模块
提供彩色输出、美观的进度显示和交互式配置向导
"""

import os
import sys
import time
import json
import shutil
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
from dataclasses import dataclass
from enum import Enum


class Color(Enum):
    """颜色枚举"""
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    BRIGHT_BLACK = '\033[90m'
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    UNDERLINE = '\033[4m'


class ProgressStyle(Enum):
    """进度条样式"""
    CLASSIC = 'classic'
    MODERN = 'modern'
    MINIMAL = 'minimal'
    FANCY = 'fancy'


@dataclass
class ProgressConfig:
    """进度条配置"""
    width: int = 50
    style: ProgressStyle = ProgressStyle.MODERN
    show_percentage: bool = True
    show_eta: bool = True
    show_speed: bool = True
    show_count: bool = True
    color: Color = Color.CYAN
    complete_color: Color = Color.GREEN
    animation: bool = True


class ColoredOutput:
    """彩色输出工具"""
    
    def __init__(self, enable_color: bool = None):
        if enable_color is None:
            # 自动检测是否支持颜色
            self.enable_color = self._supports_color()
        else:
            self.enable_color = enable_color
    
    def _supports_color(self) -> bool:
        """检测终端是否支持颜色"""
        if not hasattr(sys.stdout, 'isatty') or not sys.stdout.isatty():
            return False
        
        # 检查环境变量
        if os.environ.get('NO_COLOR'):
            return False
        
        if os.environ.get('FORCE_COLOR'):
            return True
        
        # 检查TERM环境变量
        term = os.environ.get('TERM', '')
        if 'color' in term or term in ['xterm', 'xterm-256color', 'screen']:
            return True
        
        return False
    
    def colorize(self, text: str, color: Color, bold: bool = False) -> str:
        """给文本添加颜色"""
        if not self.enable_color:
            return text
        
        prefix = color.value
        if bold:
            prefix += Color.BOLD.value
        
        return f"{prefix}{text}{Color.RESET.value}"
    
    def success(self, text: str) -> str:
        """成功消息"""
        return self.colorize(f"✓ {text}", Color.BRIGHT_GREEN, bold=True)
    
    def error(self, text: str) -> str:
        """错误消息"""
        return self.colorize(f"✗ {text}", Color.BRIGHT_RED, bold=True)
    
    def warning(self, text: str) -> str:
        """警告消息"""
        return self.colorize(f"⚠ {text}", Color.BRIGHT_YELLOW, bold=True)
    
    def info(self, text: str) -> str:
        """信息消息"""
        return self.colorize(f"ℹ {text}", Color.BRIGHT_BLUE)
    
    def highlight(self, text: str) -> str:
        """高亮文本"""
        return self.colorize(text, Color.BRIGHT_CYAN, bold=True)
    
    def dim(self, text: str) -> str:
        """暗淡文本"""
        return self.colorize(text, Color.BRIGHT_BLACK)


class EnhancedProgressBar:
    """增强的进度条"""
    
    def __init__(self, total: int, config: ProgressConfig = None, colored_output: ColoredOutput = None):
        self.total = total
        self.current = 0
        self.config = config or ProgressConfig()
        self.colored_output = colored_output or ColoredOutput()
        self.start_time = time.time()
        self.last_update = 0
        self.animation_chars = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
        self.animation_index = 0
    
    def update(self, increment: int = 1, description: str = ""):
        """更新进度"""
        self.current = min(self.current + increment, self.total)
        current_time = time.time()
        
        # 限制更新频率
        if current_time - self.last_update < 0.1 and self.current < self.total:
            return
        
        self.last_update = current_time
        self._render(description)
    
    def set_progress(self, value: int, description: str = ""):
        """设置进度值"""
        self.current = min(value, self.total)
        self._render(description)
    
    def finish(self, description: str = "完成"):
        """完成进度条"""
        self.current = self.total
        self._render(description, force_complete=True)
        print()  # 换行
    
    def _render(self, description: str = "", force_complete: bool = False):
        """渲染进度条"""
        if self.total == 0:
            return
        
        percentage = (self.current / self.total) * 100
        elapsed_time = time.time() - self.start_time
        
        # 计算ETA
        if self.current > 0 and not force_complete:
            eta = (elapsed_time / self.current) * (self.total - self.current)
        else:
            eta = 0
        
        # 计算速度
        speed = self.current / elapsed_time if elapsed_time > 0 else 0
        
        # 构建进度条
        bar = self._build_progress_bar(percentage, force_complete)
        
        # 构建信息字符串
        info_parts = []
        
        if self.config.show_percentage:
            info_parts.append(f"{percentage:.1f}%")
        
        if self.config.show_count:
            info_parts.append(f"{self.current}/{self.total}")
        
        if self.config.show_speed and speed > 0:
            info_parts.append(f"{speed:.1f}/s")
        
        if self.config.show_eta and eta > 0:
            eta_str = self._format_time(eta)
            info_parts.append(f"ETA: {eta_str}")
        
        info_str = " | ".join(info_parts)
        
        # 动画字符
        animation = ""
        if self.config.animation and not force_complete:
            animation = self.animation_chars[self.animation_index]
            self.animation_index = (self.animation_index + 1) % len(self.animation_chars)
        
        # 构建完整的进度行
        if description:
            desc_part = f"{animation} {description}: " if animation else f"{description}: "
        else:
            desc_part = f"{animation} " if animation else ""
        
        progress_line = f"\r{desc_part}{bar} {info_str}"
        
        # 清除行末
        terminal_width = shutil.get_terminal_size().columns
        if len(progress_line) < terminal_width:
            progress_line += " " * (terminal_width - len(progress_line) - 1)
        
        print(progress_line, end='', flush=True)
    
    def _build_progress_bar(self, percentage: float, force_complete: bool = False) -> str:
        """构建进度条字符串"""
        filled_width = int((percentage / 100) * self.config.width)
        
        if self.config.style == ProgressStyle.CLASSIC:
            filled = "=" * filled_width
            empty = "-" * (self.config.width - filled_width)
            bar = f"[{filled}{empty}]"
        
        elif self.config.style == ProgressStyle.MODERN:
            filled = "█" * filled_width
            empty = "░" * (self.config.width - filled_width)
            bar = f"{filled}{empty}"
        
        elif self.config.style == ProgressStyle.MINIMAL:
            filled = "#" * filled_width
            empty = "." * (self.config.width - filled_width)
            bar = f"{filled}{empty}"
        
        elif self.config.style == ProgressStyle.FANCY:
            if filled_width == 0:
                filled = ""
            elif filled_width == self.config.width:
                filled = "█" * filled_width
            else:
                filled = "█" * (filled_width - 1) + "▓"
            empty = "░" * (self.config.width - filled_width)
            bar = f"{filled}{empty}"
        
        # 应用颜色
        if force_complete or percentage >= 100:
            return self.colored_output.colorize(bar, self.config.complete_color)
        else:
            return self.colored_output.colorize(bar, self.config.color)
    
    def _format_time(self, seconds: float) -> str:
        """格式化时间"""
        if seconds < 60:
            return f"{seconds:.0f}s"
        elif seconds < 3600:
            minutes = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{minutes}m{secs}s"
        else:
            hours = int(seconds // 3600)
            minutes = int((seconds % 3600) // 60)
            return f"{hours}h{minutes}m"


class InteractiveConfigWizard:
    """交互式配置向导"""
    
    def __init__(self, colored_output: ColoredOutput = None):
        self.colored_output = colored_output or ColoredOutput()
        self.config = {}
    
    def run_wizard(self) -> Dict[str, Any]:
        """运行配置向导"""
        print(self.colored_output.highlight("\n=== 备份工具配置向导 ==="))
        print(self.colored_output.info("请按照提示配置您的备份设置\n"))
        
        # 基本配置
        self._configure_basic_settings()
        
        # 高级配置
        if self._ask_yes_no("是否配置高级选项？", default=False):
            self._configure_advanced_settings()
        
        # 安全配置
        if self._ask_yes_no("是否配置安全选项？", default=False):
            self._configure_security_settings()
        
        # 显示配置摘要
        self._show_config_summary()
        
        # 确认保存
        if self._ask_yes_no("是否保存此配置？", default=True):
            config_file = self._ask_string("配置文件名", default="backup_config.json")
            self._save_config(config_file)
            print(self.colored_output.success(f"配置已保存到 {config_file}"))
        
        return self.config
    
    def _configure_basic_settings(self):
        """配置基本设置"""
        print(self.colored_output.highlight("\n--- 基本设置 ---"))
        
        # 源目录
        source_dir = self._ask_directory("源目录（要备份的目录）")
        self.config['source_directory'] = source_dir
        
        # 目标目录
        target_dir = self._ask_directory("目标目录（备份存储位置）")
        self.config['target_directory'] = target_dir
        
        # 备份模式
        backup_mode = self._ask_choice(
            "备份模式",
            choices=['full', 'incremental'],
            descriptions=['完整备份', '增量备份'],
            default='incremental'
        )
        self.config['backup_mode'] = backup_mode
        
        # 文件过滤
        if self._ask_yes_no("是否设置文件过滤？", default=True):
            include_patterns = self._ask_list("包含模式（如 *.txt,*.doc）")
            exclude_patterns = self._ask_list("排除模式（如 *.tmp,*.log）")
            
            self.config['file_filters'] = {
                'include_patterns': include_patterns,
                'exclude_patterns': exclude_patterns
            }
    
    def _configure_advanced_settings(self):
        """配置高级设置"""
        print(self.colored_output.highlight("\n--- 高级设置 ---"))
        
        # 并发设置
        max_workers = self._ask_integer("最大并发数", default=4, min_val=1, max_val=16)
        self.config['max_workers'] = max_workers
        
        # 内存设置
        chunk_size = self._ask_choice(
            "文件块大小",
            choices=['1MB', '4MB', '8MB', '16MB'],
            default='8MB'
        )
        self.config['chunk_size'] = chunk_size
        
        # 重试设置
        max_retries = self._ask_integer("最大重试次数", default=3, min_val=0, max_val=10)
        self.config['max_retries'] = max_retries
        
        # 日志设置
        log_level = self._ask_choice(
            "日志级别",
            choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
            default='INFO'
        )
        self.config['log_level'] = log_level
    
    def _configure_security_settings(self):
        """配置安全设置"""
        print(self.colored_output.highlight("\n--- 安全设置 ---"))
        
        # 权限检查
        check_permissions = self._ask_yes_no("启用文件权限检查？", default=True)
        self.config['check_permissions'] = check_permissions
        
        # 敏感数据扫描
        scan_sensitive = self._ask_yes_no("启用敏感数据扫描？", default=True)
        self.config['scan_sensitive_data'] = scan_sensitive
        
        # 阻止高风险文件
        block_high_risk = self._ask_yes_no("阻止高风险文件备份？", default=False)
        self.config['block_high_risk_files'] = block_high_risk
    
    def _ask_string(self, prompt: str, default: str = None) -> str:
        """询问字符串输入"""
        if default:
            prompt_text = f"{prompt} [{default}]: "
        else:
            prompt_text = f"{prompt}: "
        
        while True:
            response = input(self.colored_output.colorize(prompt_text, Color.CYAN)).strip()
            if response:
                return response
            elif default:
                return default
            else:
                print(self.colored_output.error("请输入有效值"))
    
    def _ask_integer(self, prompt: str, default: int = None, min_val: int = None, max_val: int = None) -> int:
        """询问整数输入"""
        while True:
            try:
                response = self._ask_string(prompt, str(default) if default else None)
                value = int(response)
                
                if min_val is not None and value < min_val:
                    print(self.colored_output.error(f"值必须大于等于 {min_val}"))
                    continue
                
                if max_val is not None and value > max_val:
                    print(self.colored_output.error(f"值必须小于等于 {max_val}"))
                    continue
                
                return value
            except ValueError:
                print(self.colored_output.error("请输入有效的整数"))
    
    def _ask_yes_no(self, prompt: str, default: bool = None) -> bool:
        """询问是/否输入"""
        if default is True:
            prompt_text = f"{prompt} [Y/n]: "
        elif default is False:
            prompt_text = f"{prompt} [y/N]: "
        else:
            prompt_text = f"{prompt} [y/n]: "
        
        while True:
            response = input(self.colored_output.colorize(prompt_text, Color.CYAN)).strip().lower()
            
            if response in ['y', 'yes', '是']:
                return True
            elif response in ['n', 'no', '否']:
                return False
            elif not response and default is not None:
                return default
            else:
                print(self.colored_output.error("请输入 y/yes/是 或 n/no/否"))
    
    def _ask_choice(self, prompt: str, choices: List[str], descriptions: List[str] = None, default: str = None) -> str:
        """询问选择输入"""
        print(f"\n{self.colored_output.colorize(prompt + ':', Color.CYAN)}")
        
        for i, choice in enumerate(choices, 1):
            desc = f" - {descriptions[i-1]}" if descriptions and len(descriptions) >= i else ""
            default_marker = " (默认)" if choice == default else ""
            print(f"  {i}. {choice}{desc}{default_marker}")
        
        while True:
            try:
                response = input("请选择 [1-{}]: ".format(len(choices))).strip()
                
                if not response and default:
                    return default
                
                index = int(response) - 1
                if 0 <= index < len(choices):
                    return choices[index]
                else:
                    print(self.colored_output.error(f"请输入 1 到 {len(choices)} 之间的数字"))
            except ValueError:
                print(self.colored_output.error("请输入有效的数字"))
    
    def _ask_list(self, prompt: str, separator: str = ",") -> List[str]:
        """询问列表输入"""
        response = self._ask_string(f"{prompt}（用{separator}分隔）", "")
        if not response:
            return []
        return [item.strip() for item in response.split(separator) if item.strip()]
    
    def _ask_directory(self, prompt: str) -> str:
        """询问目录输入"""
        while True:
            path = self._ask_string(prompt)
            path_obj = Path(path).expanduser().resolve()
            
            if path_obj.exists() and path_obj.is_dir():
                return str(path_obj)
            elif self._ask_yes_no(f"目录 {path_obj} 不存在，是否创建？", default=True):
                try:
                    path_obj.mkdir(parents=True, exist_ok=True)
                    return str(path_obj)
                except Exception as e:
                    print(self.colored_output.error(f"创建目录失败: {e}"))
            else:
                print(self.colored_output.error("请输入有效的目录路径"))
    
    def _show_config_summary(self):
        """显示配置摘要"""
        print(self.colored_output.highlight("\n--- 配置摘要 ---"))
        
        def print_config(config_dict: Dict, indent: int = 0):
            for key, value in config_dict.items():
                prefix = "  " * indent
                if isinstance(value, dict):
                    print(f"{prefix}{self.colored_output.colorize(key + ':', Color.YELLOW)}")
                    print_config(value, indent + 1)
                else:
                    print(f"{prefix}{self.colored_output.colorize(key + ':', Color.YELLOW)} {value}")
        
        print_config(self.config)
    
    def _save_config(self, filename: str):
        """保存配置到文件"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(self.colored_output.error(f"保存配置失败: {e}"))
            raise


def demo_progress_bar():
    """演示进度条"""
    colored_output = ColoredOutput()
    
    print(colored_output.highlight("\n=== 进度条演示 ==="))
    
    # 经典样式
    print("\n经典样式:")
    config = ProgressConfig(style=ProgressStyle.CLASSIC, width=40)
    progress = EnhancedProgressBar(100, config, colored_output)
    for i in range(101):
        progress.update(1, "处理文件")
        time.sleep(0.02)
    progress.finish("完成")
    
    # 现代样式
    print("\n现代样式:")
    config = ProgressConfig(style=ProgressStyle.MODERN, width=40)
    progress = EnhancedProgressBar(50, config, colored_output)
    for i in range(51):
        progress.update(1, "备份数据")
        time.sleep(0.03)
    progress.finish("备份完成")
    
    # 花哨样式
    print("\n花哨样式:")
    config = ProgressConfig(style=ProgressStyle.FANCY, width=40, color=Color.MAGENTA)
    progress = EnhancedProgressBar(75, config, colored_output)
    for i in range(76):
        progress.update(1, "同步文件")
        time.sleep(0.02)
    progress.finish("同步完成")


def demo_colored_output():
    """演示彩色输出"""
    colored_output = ColoredOutput()
    
    print(colored_output.highlight("\n=== 彩色输出演示 ==="))
    print(colored_output.success("操作成功完成"))
    print(colored_output.error("发生错误"))
    print(colored_output.warning("警告信息"))
    print(colored_output.info("提示信息"))
    print(colored_output.dim("次要信息"))
    
    print("\n颜色测试:")
    for color in [Color.RED, Color.GREEN, Color.BLUE, Color.YELLOW, Color.MAGENTA, Color.CYAN]:
        print(colored_output.colorize(f"这是 {color.name} 颜色", color))


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="UI增强演示")
    parser.add_argument('--demo', choices=['progress', 'colors', 'wizard'], 
                       help="运行演示")
    
    args = parser.parse_args()
    
    if args.demo == 'progress':
        demo_progress_bar()
    elif args.demo == 'colors':
        demo_colored_output()
    elif args.demo == 'wizard':
        wizard = InteractiveConfigWizard()
        wizard.run_wizard()
    else:
        print("请使用 --demo 参数选择演示类型")
        print("可选项: progress, colors, wizard")