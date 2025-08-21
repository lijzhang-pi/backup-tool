# 增强备份工具 v2.0
一个功能强大、安全可靠的文件备份工具，集成了高性能备份、安全扫描、美观UI和智能配置等特性。
#备注：
{
  "source_directory": "/Users/zhanglijun/Downloads/006.轻松入门AWS云计算",
  "target_directory": "/Volumes/G-DRIVE ZhangLijun/MactoDrive",
  "backup_mode": "incremental"
}

{
  "source_directory": "/Users/zhanglijun/Downloads",
  "target_directory": "/Volumes/G-DRIVE ZhangLijun/MactoDrive",
  "backup_mode": "incremental"
}

{
  "source_directory": "/Users/zhanglijun/Documents/copy/test_multilevel",
  "target_directory": "/Volumes/G-DRIVE ZhangLijun/MactoDrive",
  "backup_mode": "incremental"
}

{
  "source_directory": "/Users/zhanglijun/Documents/copy/test_large_files",
  "target_directory": "/Users/zhanglijun/Documents/copy/test_performance_backup",
  "backup_mode": "incremental",
  "max_workers": 2,
  "buffer_size_mb": 4,
  "scan_chunk_size": 500,
  "use_streaming_mode": true,
  "memory_limit_mb": 256,
  "max_retry_attempts": 2,
  "retry_delay_seconds": 1,
  "verify_copy": false,
  "use_batch_mode": true,
  "log_level": "INFO",
  "enable_recovery": true,
  "auto_resume": true
}

## ✨ 主要特性

### 🚀 高性能备份
- **多线程并发处理** - 支持多线程文件复制，显著提升备份速度
- **异步I/O操作** - 优化大文件处理性能
- **智能增量备份** - 只备份变更的文件，节省时间和存储空间
- **断点续传** - 支持备份中断后的恢复功能
- **内存优化** - 流式处理大目录，避免内存溢出

### 🔒 安全防护
- **敏感数据扫描** - 自动检测和标记敏感信息（密码、密钥、个人信息等）
- **高风险文件阻止** - 可配置阻止高风险文件的备份
- **路径遍历防护** - 防止恶意路径访问
- **文件权限检查** - 验证文件访问权限
- **安全报告生成** - 详细的安全扫描报告

### 🎨 美观用户界面
- **彩色输出** - 支持彩色终端输出，提升用户体验
- **多样化进度条** - 4种进度条样式可选（经典、现代、简约、华丽）
- **交互式配置向导** - 友好的配置文件生成向导
- **实时状态显示** - 实时显示备份进度和统计信息

### ⚙️ 智能配置
- **JSON配置文件** - 灵活的配置文件支持
- **配置验证** - 自动验证配置文件格式和内容
- **多环境支持** - 支持开发、测试、生产等多种环境配置
- **热重载** - 支持配置文件热重载

### 📊 完善监控
- **结构化日志** - 支持JSON格式的结构化日志
- **日志轮转** - 自动日志文件轮转和清理
- **性能监控** - 详细的性能指标收集
- **错误追踪** - 完善的错误处理和追踪机制

## 📦 安装

### 系统要求
- Python 3.8+
- 支持的操作系统：Windows、macOS、Linux

### 依赖安装

```bash
# 克隆项目
git clone <repository-url>
cd enhanced-backup-tool

# 安装依赖
pip install -r requirements.txt
```

### requirements.txt
```
aiofiles>=23.0.0
psutil>=5.9.0
colorama>=0.4.6
tqdm>=4.65.0
pyyaml>=6.0
jsonschema>=4.17.0
watchdog>=3.0.0
```

## 🚀 快速开始

### 1. 运行配置向导

首次使用建议运行配置向导来创建配置文件：

```bash
python enhanced_backup_tool.py --wizard
```

### 2. 基本备份

```bash
# 使用配置文件进行备份
python enhanced_backup_tool.py -c backup_config.json

# 直接指定源和目标目录
python enhanced_backup_tool.py -s /path/to/source -t /path/to/target

# 增量备份
python enhanced_backup_tool.py -c backup_config.json --incremental
```

### 3. 安全备份

```bash
# 启用安全扫描
python enhanced_backup_tool.py --secure --scan-sensitive

# 阻止高风险文件并生成安全报告
python enhanced_backup_tool.py --secure --block-high-risk --security-report security_report.json
```

### 4. 试运行

```bash
# 试运行模式（不实际复制文件）
python enhanced_backup_tool.py -c backup_config.json --dry-run
```

## ⚙️ 配置文件

### 基本配置示例

```json
{
  "source_directory": "/path/to/source",
  "target_directory": "/path/to/backup",
  "backup_settings": {
    "incremental": true,
    "compression": false,
    "verify_integrity": true,
    "max_threads": 4,
    "chunk_size": 8192
  },
  "filters": {
    "include_patterns": ["*.txt", "*.doc*", "*.pdf"],
    "exclude_patterns": ["*.tmp", "*.log", "__pycache__"],
    "exclude_directories": [".git", "node_modules", ".vscode"]
  },
  "security": {
    "scan_sensitive_data": true,
    "block_high_risk_files": false,
    "sensitive_patterns": {
      "passwords": ["password\\s*=\\s*['\"]([^'\"]+)['\"]"]
    }
  },
  "logging": {
    "log_level": "INFO",
    "log_file": "backup.log",
    "max_file_size": 10485760,
    "backup_count": 5
  }
}
```

## 📖 使用指南

### 命令行参数

```
使用方法: enhanced_backup_tool.py [选项]

基本选项:
  -c, --config CONFIG     配置文件路径
  --wizard               运行交互式配置向导
  -h, --help             显示帮助信息

备份选项:
  -s, --source SOURCE    源目录路径
  -t, --target TARGET    目标目录路径
  --incremental          启用增量备份
  --dry-run              试运行模式（不实际复制文件）

安全选项:
  --secure               启用安全备份模式
  --scan-sensitive       扫描敏感数据
  --block-high-risk      阻止高风险文件备份
  --security-report FILE 安全报告输出文件

UI选项:
  --no-color             禁用彩色输出
  --progress-style STYLE 进度条样式 (classic|modern|minimal|fancy)

调试选项:
  -v, --verbose          详细输出
  --debug                调试模式
```

## 🔧 开发者指南

### 项目结构

```
enhanced-backup-tool/
├── backup_tool.py              # 核心备份工具
├── secure_backup_tool.py       # 安全备份工具
├── enhanced_backup_tool.py     # 主程序入口
├── ui_enhancements.py          # UI增强功能
├── config.py                   # 配置管理
├── logger_enhanced.py          # 增强日志系统
├── security_manager.py         # 安全管理器
├── performance_monitor.py      # 性能监控
├── async_file_operations.py    # 异步文件操作
├── memory_optimizer.py         # 内存优化
├── error_handler.py            # 错误处理
├── tests/                      # 测试文件
└── README.md                   # 项目说明
```

### 测试

```bash
# 运行所有测试
python -m pytest tests/

# 运行特定测试
python -m pytest tests/test_backup_tool.py

# 生成覆盖率报告
python -m pytest --cov=. tests/
```

## 🐛 故障排除

### 常见问题

#### 1. 权限错误
**问题**: `PermissionError: [Errno 13] Permission denied`

**解决方案**:
```bash
# 检查文件权限
ls -la /path/to/file

# 修改权限（谨慎使用）
chmod 755 /path/to/directory
```

#### 2. 内存不足
**问题**: `MemoryError` 或系统内存耗尽

**解决方案**:
```json
{
  "performance": {
    "max_threads": 2,
    "memory_limit_mb": 256,
    "batch_size": 50
  }
}
```

#### 3. 配置文件错误
**问题**: `JSONDecodeError` 或配置验证失败

**解决方案**:
```bash
# 验证JSON格式
python -m json.tool backup_config.json

# 重新生成配置
python enhanced_backup_tool.py --wizard
```

### 调试技巧

#### 启用详细日志
```bash
python enhanced_backup_tool.py -c config.json --debug --verbose
```

#### 使用试运行模式
```bash
python enhanced_backup_tool.py -c config.json --dry-run
```

## 📈 性能优化

### 硬件建议
- **CPU**: 多核处理器（推荐4核以上）
- **内存**: 8GB以上（大文件备份推荐16GB+）
- **存储**: SSD硬盘（提升I/O性能）

### 配置优化

#### 小文件优化
```json
{
  "performance": {
    "max_threads": 8,
    "batch_size": 200,
    "chunk_size": 4096
  }
}
```

#### 大文件优化
```json
{
  "performance": {
    "max_threads": 2,
    "batch_size": 10,
    "chunk_size": 1048576,
    "enable_async_io": true
  }
}
```

## 🔒 安全最佳实践

### 敏感数据保护
1. **启用敏感数据扫描**
2. **定期更新扫描规则**
3. **审查安全报告**
4. **限制备份访问权限**

### 备份安全
1. **加密备份数据**
2. **验证备份完整性**
3. **异地备份存储**
4. **定期恢复测试**

## 📞 支持与贡献

### 获取帮助
- 查看文档和FAQ
- 提交Issue报告问题
- 参与社区讨论

### 贡献代码
1. Fork项目
2. 创建功能分支
3. 提交代码更改
4. 创建Pull Request

## 📄 许可证

本项目采用MIT许可证。

---

**增强备份工具 v2.0** - 让备份变得简单、安全、高效！# backup-tool
