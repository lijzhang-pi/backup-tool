#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代码质量分析工具
用于检测代码重复、类型注解缺失、公共逻辑提取机会等
"""

import ast
import os
import sys
import hashlib
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple, Any, Optional
from dataclasses import dataclass
from collections import defaultdict, Counter
import argparse


@dataclass
class CodeIssue:
    """代码问题数据类"""
    file_path: str
    line_number: int
    issue_type: str
    severity: str  # 'high', 'medium', 'low'
    description: str
    suggestion: str = ""
    code_snippet: str = ""


@dataclass
class DuplicateCode:
    """重复代码数据类"""
    hash_value: str
    locations: List[Tuple[str, int, int]]  # (file_path, start_line, end_line)
    code_snippet: str
    similarity_score: float


@dataclass
class RefactorOpportunity:
    """重构机会数据类"""
    opportunity_type: str
    description: str
    files_involved: List[str]
    estimated_benefit: str
    suggested_action: str


class CodeQualityAnalyzer:
    """代码质量分析器"""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.python_files = []
        self.issues = []
        self.duplicates = []
        self.refactor_opportunities = []
        self.function_signatures = defaultdict(list)
        self.class_methods = defaultdict(list)
        self.import_patterns = defaultdict(list)
        
    def analyze_project(self) -> Dict[str, Any]:
        """分析整个项目"""
        print("开始代码质量分析...")
        
        # 扫描Python文件
        self._scan_python_files()
        print(f"找到 {len(self.python_files)} 个Python文件")
        
        # 分析各个方面
        self._analyze_type_annotations()
        self._analyze_code_duplication()
        self._analyze_function_complexity()
        self._analyze_import_patterns()
        self._analyze_naming_conventions()
        self._identify_refactor_opportunities()
        
        return self._generate_report()
    
    def _scan_python_files(self):
        """扫描Python文件"""
        for file_path in self.project_root.rglob("*.py"):
            if self._should_analyze_file(file_path):
                self.python_files.append(file_path)
    
    def _should_analyze_file(self, file_path: Path) -> bool:
        """判断是否应该分析该文件"""
        # 跳过测试文件、虚拟环境等
        skip_patterns = [
            '__pycache__',
            '.venv',
            'venv',
            '.git',
            'build',
            'dist',
            '.pytest_cache'
        ]
        
        path_str = str(file_path)
        return not any(pattern in path_str for pattern in skip_patterns)
    
    def _analyze_type_annotations(self):
        """分析类型注解"""
        print("分析类型注解...")
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                visitor = TypeAnnotationVisitor(str(file_path))
                visitor.visit(tree)
                self.issues.extend(visitor.issues)
                
            except Exception as e:
                self.issues.append(CodeIssue(
                    file_path=str(file_path),
                    line_number=1,
                    issue_type="parse_error",
                    severity="medium",
                    description=f"无法解析文件: {e}"
                ))
    
    def _analyze_code_duplication(self):
        """分析代码重复"""
        print("分析代码重复...")
        
        code_blocks = defaultdict(list)
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                
                # 分析函数级别的重复
                tree = ast.parse(''.join(lines))
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        func_lines = lines[node.lineno-1:node.end_lineno]
                        func_code = ''.join(func_lines).strip()
                        
                        # 标准化代码（移除空白、注释）
                        normalized = self._normalize_code(func_code)
                        if len(normalized) > 100:  # 只检查较长的函数
                            code_hash = hashlib.md5(normalized.encode()).hexdigest()
                            code_blocks[code_hash].append((
                                str(file_path), node.lineno, node.end_lineno, func_code
                            ))
                
            except Exception as e:
                continue
        
        # 找出重复的代码块
        for code_hash, locations in code_blocks.items():
            if len(locations) > 1:
                self.duplicates.append(DuplicateCode(
                    hash_value=code_hash,
                    locations=[(loc[0], loc[1], loc[2]) for loc in locations],
                    code_snippet=locations[0][3][:200] + "...",
                    similarity_score=1.0
                ))
    
    def _normalize_code(self, code: str) -> str:
        """标准化代码用于重复检测"""
        # 移除注释
        code = re.sub(r'#.*', '', code)
        # 移除多余空白
        code = re.sub(r'\s+', ' ', code)
        # 移除字符串字面量
        code = re.sub(r'"[^"]*"', '""', code)
        code = re.sub(r"'[^']*'", "''", code)
        return code.strip()
    
    def _analyze_function_complexity(self):
        """分析函数复杂度"""
        print("分析函数复杂度...")
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                visitor = ComplexityVisitor(str(file_path))
                visitor.visit(tree)
                self.issues.extend(visitor.issues)
                
            except Exception:
                continue
    
    def _analyze_import_patterns(self):
        """分析导入模式"""
        print("分析导入模式...")
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                visitor = ImportVisitor(str(file_path))
                visitor.visit(tree)
                
                # 收集导入信息
                for imp in visitor.imports:
                    self.import_patterns[imp].append(str(file_path))
                
            except Exception:
                continue
        
        # 检查未使用的导入
        self._check_unused_imports()
    
    def _check_unused_imports(self):
        """检查未使用的导入"""
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                visitor = UnusedImportVisitor(str(file_path))
                visitor.visit(tree)
                self.issues.extend(visitor.issues)
                
            except Exception:
                continue
    
    def _analyze_naming_conventions(self):
        """分析命名约定"""
        print("分析命名约定...")
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                visitor = NamingConventionVisitor(str(file_path))
                visitor.visit(tree)
                self.issues.extend(visitor.issues)
                
            except Exception:
                continue
    
    def _identify_refactor_opportunities(self):
        """识别重构机会"""
        print("识别重构机会...")
        
        # 1. 检查重复的导入模式
        common_imports = {imp: files for imp, files in self.import_patterns.items() 
                         if len(files) >= 3}
        
        if common_imports:
            self.refactor_opportunities.append(RefactorOpportunity(
                opportunity_type="common_imports",
                description="多个文件使用相同的导入模式",
                files_involved=list(set().union(*common_imports.values())),
                estimated_benefit="减少代码重复，提高维护性",
                suggested_action="考虑创建公共的导入模块或基类"
            ))
        
        # 2. 检查相似的函数签名
        self._find_similar_functions()
        
        # 3. 检查长文件
        self._find_long_files()
    
    def _find_similar_functions(self):
        """查找相似的函数"""
        signature_groups = defaultdict(list)
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                tree = ast.parse(content)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        # 简化的函数签名
                        signature = f"{node.name}({len(node.args.args)})"
                        signature_groups[signature].append(str(file_path))
                        
            except Exception:
                continue
        
        # 找出在多个文件中出现的相似函数
        for signature, files in signature_groups.items():
            if len(set(files)) >= 2:  # 在至少2个不同文件中出现
                self.refactor_opportunities.append(RefactorOpportunity(
                    opportunity_type="similar_functions",
                    description=f"函数 '{signature}' 在多个文件中出现",
                    files_involved=list(set(files)),
                    estimated_benefit="减少代码重复",
                    suggested_action="考虑提取到公共模块"
                ))
    
    def _find_long_files(self):
        """查找过长的文件"""
        long_files = []
        
        for file_path in self.python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    line_count = len(f.readlines())
                
                if line_count > 500:  # 超过500行认为过长
                    long_files.append((str(file_path), line_count))
                    
            except Exception:
                continue
        
        if long_files:
            self.refactor_opportunities.append(RefactorOpportunity(
                opportunity_type="long_files",
                description=f"发现 {len(long_files)} 个过长的文件",
                files_involved=[f[0] for f in long_files],
                estimated_benefit="提高代码可读性和维护性",
                suggested_action="考虑拆分为多个模块"
            ))
    
    def _generate_report(self) -> Dict[str, Any]:
        """生成分析报告"""
        # 按严重程度分组问题
        issues_by_severity = defaultdict(list)
        for issue in self.issues:
            issues_by_severity[issue.severity].append(issue)
        
        # 按类型分组问题
        issues_by_type = defaultdict(list)
        for issue in self.issues:
            issues_by_type[issue.issue_type].append(issue)
        
        return {
            'summary': {
                'total_files': len(self.python_files),
                'total_issues': len(self.issues),
                'duplicates_found': len(self.duplicates),
                'refactor_opportunities': len(self.refactor_opportunities)
            },
            'issues_by_severity': dict(issues_by_severity),
            'issues_by_type': dict(issues_by_type),
            'duplicates': self.duplicates,
            'refactor_opportunities': self.refactor_opportunities
        }
    
    def print_report(self, report: Dict[str, Any]):
        """打印分析报告"""
        print("\n" + "=" * 60)
        print("代码质量分析报告")
        print("=" * 60)
        
        # 摘要
        summary = report['summary']
        print(f"\n📊 分析摘要:")
        print(f"  • 分析文件数: {summary['total_files']}")
        print(f"  • 发现问题数: {summary['total_issues']}")
        print(f"  • 重复代码块: {summary['duplicates_found']}")
        print(f"  • 重构机会: {summary['refactor_opportunities']}")
        
        # 按严重程度统计
        print(f"\n🚨 问题严重程度分布:")
        for severity in ['high', 'medium', 'low']:
            count = len(report['issues_by_severity'].get(severity, []))
            if count > 0:
                print(f"  • {severity.upper()}: {count} 个")
        
        # 按类型统计
        print(f"\n📋 问题类型分布:")
        for issue_type, issues in report['issues_by_type'].items():
            print(f"  • {issue_type}: {len(issues)} 个")
        
        # 重复代码
        if report['duplicates']:
            print(f"\n🔄 重复代码:")
            for i, dup in enumerate(report['duplicates'][:5], 1):
                print(f"  {i}. 在 {len(dup.locations)} 个位置发现重复代码:")
                for loc in dup.locations:
                    print(f"     - {loc[0]}:{loc[1]}-{loc[2]}")
        
        # 重构机会
        if report['refactor_opportunities']:
            print(f"\n🔧 重构机会:")
            for i, opp in enumerate(report['refactor_opportunities'], 1):
                print(f"  {i}. {opp.description}")
                print(f"     建议: {opp.suggested_action}")
                print(f"     预期收益: {opp.estimated_benefit}")


class TypeAnnotationVisitor(ast.NodeVisitor):
    """类型注解检查访问器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.issues = []
    
    def visit_FunctionDef(self, node):
        # 检查函数参数类型注解
        for arg in node.args.args:
            if arg.annotation is None and arg.arg != 'self':
                self.issues.append(CodeIssue(
                    file_path=self.file_path,
                    line_number=node.lineno,
                    issue_type="missing_type_annotation",
                    severity="medium",
                    description=f"函数 '{node.name}' 的参数 '{arg.arg}' 缺少类型注解",
                    suggestion="添加类型注解以提高代码可读性"
                ))
        
        # 检查返回值类型注解
        if node.returns is None:
            self.issues.append(CodeIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                issue_type="missing_return_annotation",
                severity="low",
                description=f"函数 '{node.name}' 缺少返回值类型注解",
                suggestion="添加返回值类型注解"
            ))
        
        self.generic_visit(node)


class ComplexityVisitor(ast.NodeVisitor):
    """复杂度检查访问器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.issues = []
    
    def visit_FunctionDef(self, node):
        # 计算圈复杂度
        complexity = self._calculate_complexity(node)
        
        if complexity > 10:
            self.issues.append(CodeIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                issue_type="high_complexity",
                severity="high" if complexity > 15 else "medium",
                description=f"函数 '{node.name}' 复杂度过高 (复杂度: {complexity})",
                suggestion="考虑拆分函数或简化逻辑"
            ))
        
        # 检查函数长度
        if hasattr(node, 'end_lineno'):
            length = node.end_lineno - node.lineno
            if length > 50:
                self.issues.append(CodeIssue(
                    file_path=self.file_path,
                    line_number=node.lineno,
                    issue_type="long_function",
                    severity="medium",
                    description=f"函数 '{node.name}' 过长 ({length} 行)",
                    suggestion="考虑拆分为多个小函数"
                ))
        
        self.generic_visit(node)
    
    def _calculate_complexity(self, node):
        """计算圈复杂度"""
        complexity = 1  # 基础复杂度
        
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(child, ast.ExceptHandler):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
        
        return complexity


class ImportVisitor(ast.NodeVisitor):
    """导入检查访问器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.imports = []
    
    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append(alias.name)
    
    def visit_ImportFrom(self, node):
        if node.module:
            for alias in node.names:
                self.imports.append(f"{node.module}.{alias.name}")


class UnusedImportVisitor(ast.NodeVisitor):
    """未使用导入检查访问器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.issues = []
        self.imports = set()
        self.used_names = set()
    
    def visit_Import(self, node):
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name.split('.')[0]
            self.imports.add((name, node.lineno))
    
    def visit_ImportFrom(self, node):
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            self.imports.add((name, node.lineno))
    
    def visit_Name(self, node):
        self.used_names.add(node.id)
    
    def visit_Attribute(self, node):
        if isinstance(node.value, ast.Name):
            self.used_names.add(node.value.id)
        self.generic_visit(node)
    
    def generic_visit(self, node):
        super().generic_visit(node)
        
        # 在访问完所有节点后检查未使用的导入
        if isinstance(node, ast.Module):
            for import_name, line_no in self.imports:
                if import_name not in self.used_names:
                    self.issues.append(CodeIssue(
                        file_path=self.file_path,
                        line_number=line_no,
                        issue_type="unused_import",
                        severity="low",
                        description=f"未使用的导入: {import_name}",
                        suggestion="移除未使用的导入"
                    ))


class NamingConventionVisitor(ast.NodeVisitor):
    """命名约定检查访问器"""
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        self.issues = []
    
    def visit_FunctionDef(self, node):
        # 检查函数命名（应该是snake_case）
        if not re.match(r'^[a-z_][a-z0-9_]*$', node.name):
            self.issues.append(CodeIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                issue_type="naming_convention",
                severity="low",
                description=f"函数 '{node.name}' 不符合snake_case命名约定",
                suggestion="使用snake_case命名函数"
            ))
        
        self.generic_visit(node)
    
    def visit_ClassDef(self, node):
        # 检查类命名（应该是PascalCase）
        if not re.match(r'^[A-Z][a-zA-Z0-9]*$', node.name):
            self.issues.append(CodeIssue(
                file_path=self.file_path,
                line_number=node.lineno,
                issue_type="naming_convention",
                severity="low",
                description=f"类 '{node.name}' 不符合PascalCase命名约定",
                suggestion="使用PascalCase命名类"
            ))
        
        self.generic_visit(node)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="代码质量分析工具")
    parser.add_argument("project_path", nargs="?", default=".", 
                       help="项目路径（默认为当前目录）")
    parser.add_argument("--output", "-o", help="输出报告到文件")
    parser.add_argument("--format", choices=["text", "json"], default="text",
                       help="输出格式")
    parser.add_argument("--severity", choices=["high", "medium", "low"], 
                       help="只显示指定严重程度的问题")
    
    args = parser.parse_args()
    
    # 创建分析器并运行分析
    analyzer = CodeQualityAnalyzer(args.project_path)
    report = analyzer.analyze_project()
    
    # 输出报告
    if args.format == "json":
        import json
        # 转换为可序列化的格式
        serializable_report = {
            'summary': report['summary'],
            'issues_by_severity': {k: [{
                'file_path': issue.file_path,
                'line_number': issue.line_number,
                'issue_type': issue.issue_type,
                'severity': issue.severity,
                'description': issue.description,
                'suggestion': issue.suggestion
            } for issue in v] for k, v in report['issues_by_severity'].items()},
            'duplicates': [{
                'locations': dup.locations,
                'code_snippet': dup.code_snippet,
                'similarity_score': dup.similarity_score
            } for dup in report['duplicates']],
            'refactor_opportunities': [{
                'opportunity_type': opp.opportunity_type,
                'description': opp.description,
                'files_involved': opp.files_involved,
                'estimated_benefit': opp.estimated_benefit,
                'suggested_action': opp.suggested_action
            } for opp in report['refactor_opportunities']]
        }
        
        output = json.dumps(serializable_report, indent=2, ensure_ascii=False)
    else:
        # 文本格式
        analyzer.print_report(report)
        return
    
    # 保存或打印输出
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"报告已保存到: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()