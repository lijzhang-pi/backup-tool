#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置生成工具
帮助用户创建和验证配置文件
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any, Optional

from config_validator import ConfigValidator, ValidationLevel
from config import BackupConfig


class ConfigGenerator:
    """配置生成器"""
    
    def __init__(self):
        """初始化配置生成器"""
        self.validator = ConfigValidator()
        self.config = {}
    
    def interactive_setup(self) -> Dict[str, Any]:
        """交互式配置设置"""
        print("=== 备份工具配置向导 ===")
        print("请按照提示输入配置信息，直接回车使用默认值\n")
        
        # 获取配置模板
        template = self.validator.get_config_template()
        schema = self.validator.schema
        
        # 必需配置项
        required_fields = [k for k, v in schema.items() if v.get("required", False)]
        
        print("=== 必需配置项 ===")
        for field in required_fields:
            self._prompt_field(field, schema[field], template)
        
        print("\n=== 可选配置项 ===")
        optional_fields = [k for k, v in schema.items() if not v.get("required", False)]
        
        for field in optional_fields:
            if self._ask_yes_no(f"是否配置 {field} ({schema[field].get('description', '')})?", False):
                self._prompt_field(field, schema[field], template)
            else:
                # 使用默认值
                if "default" in schema[field]:
                    self.config[field] = schema[field]["default"]
        
        return self.config
    
    def _prompt_field(self, field_name: str, field_schema: Dict[str, Any], template: Dict[str, Any]):
        """提示用户输入字段值"""
        description = field_schema.get("description", field_name)
        field_type = field_schema.get("type", "string")
        default_value = field_schema.get("default")
        
        while True:
            # 构建提示信息
            prompt = f"{description}"
            if default_value is not None:
                prompt += f" [默认: {default_value}]"
            
            # 添加范围信息
            if "min" in field_schema or "max" in field_schema:
                range_info = []
                if "min" in field_schema:
                    range_info.append(f"最小: {field_schema['min']}")
                if "max" in field_schema:
                    range_info.append(f"最大: {field_schema['max']}")
                prompt += f" ({', '.join(range_info)})"
            
            prompt += ": "
            
            user_input = input(prompt).strip()
            
            # 如果用户直接回车，使用默认值
            if not user_input and default_value is not None:
                self.config[field_name] = default_value
                break
            
            # 如果用户输入了值，进行类型转换和验证
            if user_input:
                try:
                    value = self._convert_value(user_input, field_type)
                    
                    # 临时验证这个字段
                    temp_config = {field_name: value}
                    result = self.validator.validate_config(temp_config)
                    
                    # 检查这个字段的错误
                    field_errors = [err for err in result.errors if field_name in err]
                    if field_errors:
                        print(f"输入错误: {'; '.join(field_errors)}")
                        continue
                    
                    self.config[field_name] = value
                    
                    # 显示警告（如果有）
                    field_warnings = [warn for warn in result.warnings if field_name in warn]
                    if field_warnings:
                        for warning in field_warnings:
                            print(f"警告: {warning}")
                    
                    break
                    
                except ValueError as e:
                    print(f"输入格式错误: {e}")
                    continue
            else:
                print("此字段为必需项，请输入值")
    
    def _convert_value(self, value: str, field_type: str):
        """转换用户输入的值"""
        if field_type == "string":
            return value
        elif field_type == "integer":
            return int(value)
        elif field_type == "number":
            return float(value)
        elif field_type == "boolean":
            return value.lower() in ['true', 'yes', 'y', '1', 'on']
        elif field_type == "array":
            # 简单的数组解析，用逗号分隔
            return [item.strip() for item in value.split(',') if item.strip()]
        else:
            return value
    
    def _ask_yes_no(self, question: str, default: bool = True) -> bool:
        """询问是/否问题"""
        default_text = "Y/n" if default else "y/N"
        while True:
            answer = input(f"{question} [{default_text}]: ").strip().lower()
            if not answer:
                return default
            if answer in ['y', 'yes', 'true', '1']:
                return True
            elif answer in ['n', 'no', 'false', '0']:
                return False
            else:
                print("请输入 y/yes 或 n/no")
    
    def validate_and_save(self, config: Dict[str, Any], output_file: str) -> bool:
        """验证并保存配置"""
        print("\n=== 验证配置 ===")
        
        # 验证配置
        result = self.validator.validate_config(config)
        
        # 显示验证结果
        print(result.get_summary())
        
        if result.errors:
            print("\n错误详情:")
            for error in result.errors:
                print(f"  ❌ {error}")
        
        if result.warnings:
            print("\n警告详情:")
            for warning in result.warnings:
                print(f"  ⚠️  {warning}")
        
        if result.infos:
            print("\n信息详情:")
            for info in result.infos:
                print(f"  ℹ️  {info}")
        
        if not result.is_valid:
            print("\n配置验证失败，无法保存")
            return False
        
        # 询问是否保存
        if result.warnings:
            if not self._ask_yes_no("\n配置有警告，是否仍要保存?", True):
                return False
        
        # 保存配置
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            print(f"\n✅ 配置已保存到: {output_file}")
            return True
        except Exception as e:
            print(f"\n❌ 保存配置失败: {e}")
            return False
    
    def validate_existing_config(self, config_file: str) -> bool:
        """验证现有配置文件"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except FileNotFoundError:
            print(f"❌ 配置文件不存在: {config_file}")
            return False
        except json.JSONDecodeError as e:
            print(f"❌ 配置文件格式错误: {e}")
            return False
        except Exception as e:
            print(f"❌ 读取配置文件失败: {e}")
            return False
        
        print(f"=== 验证配置文件: {config_file} ===")
        
        result = self.validator.validate_config(config)
        
        # 显示验证结果
        print(result.get_summary())
        
        if result.errors:
            print("\n❌ 错误详情:")
            for error in result.errors:
                print(f"  - {error}")
        
        if result.warnings:
            print("\n⚠️  警告详情:")
            for warning in result.warnings:
                print(f"  - {warning}")
        
        if result.infos:
            print("\nℹ️  信息详情:")
            for info in result.infos:
                print(f"  - {info}")
        
        return result.is_valid
    
    def generate_template(self, output_file: str) -> bool:
        """生成配置模板"""
        template = self.validator.get_config_template()
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(template, f, indent=2, ensure_ascii=False)
            print(f"✅ 配置模板已生成: {output_file}")
            return True
        except Exception as e:
            print(f"❌ 生成模板失败: {e}")
            return False
    
    def generate_documentation(self, output_file: str) -> bool:
        """生成配置文档"""
        doc = self.validator.generate_config_documentation()
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(doc)
            print(f"✅ 配置文档已生成: {output_file}")
            return True
        except Exception as e:
            print(f"❌ 生成文档失败: {e}")
            return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="备份工具配置生成器")
    parser.add_argument("--interactive", "-i", action="store_true", 
                       help="交互式配置生成")
    parser.add_argument("--validate", "-v", type=str, 
                       help="验证指定的配置文件")
    parser.add_argument("--template", "-t", type=str, 
                       help="生成配置模板到指定文件")
    parser.add_argument("--docs", "-d", type=str, 
                       help="生成配置文档到指定文件")
    parser.add_argument("--output", "-o", type=str, default="backup_config.json",
                       help="输出配置文件路径（默认: backup_config.json）")
    
    args = parser.parse_args()
    
    generator = ConfigGenerator()
    
    if args.interactive:
        # 交互式配置生成
        config = generator.interactive_setup()
        generator.validate_and_save(config, args.output)
    
    elif args.validate:
        # 验证现有配置
        is_valid = generator.validate_existing_config(args.validate)
        sys.exit(0 if is_valid else 1)
    
    elif args.template:
        # 生成配置模板
        generator.generate_template(args.template)
    
    elif args.docs:
        # 生成配置文档
        generator.generate_documentation(args.docs)
    
    else:
        # 显示帮助
        parser.print_help()


if __name__ == "__main__":
    main()