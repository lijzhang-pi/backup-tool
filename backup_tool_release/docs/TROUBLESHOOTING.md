# 故障排除手册

本手册提供增强备份工具常见问题的诊断和解决方案。

## 📋 目录

- [快速诊断](#快速诊断)
- [安装问题](#安装问题)
- [配置问题](#配置问题)
- [权限问题](#权限问题)
- [性能问题](#性能问题)
- [内存问题](#内存问题)
- [网络问题](#网络问题)
- [安全问题](#安全问题)
- [日志分析](#日志分析)
- [高级调试](#高级调试)

## 🔍 快速诊断

### 诊断检查清单

在深入排查问题之前，请先完成以下基本检查：

```bash
# 1. 检查Python版本
python --version
# 应该显示 Python 3.8 或更高版本

# 2. 检查依赖包
pip list | grep -E "aiofiles|psutil|colorama|tqdm"

# 3. 检查磁盘空间
df -h

# 4. 检查内存使用
free -h  # Linux
# 或
vm_stat  # macOS

# 5. 测试基本功能
python enhanced_backup_tool.py --help
```

### 常见错误代码

| 错误代码 | 含义 | 快速解决方案 |
|---------|------|-------------|
| E001 | 配置文件不存在 | 运行 `--wizard` 创建配置 |
| E002 | 权限不足 | 检查文件权限或使用管理员权限 |
| E003 | 磁盘空间不足 | 清理磁盘空间 |
| E004 | 内存不足 | 减少并发线程数 |
| E005 | 网络连接失败 | 检查网络连接 |
| E006 | 文件被占用 | 关闭占用文件的程序 |

## 📦 安装问题

### 问题1: Python版本不兼容

**症状**:
```
SyntaxError: invalid syntax
```

**原因**: Python版本低于3.8

**解决方案**:
```bash
# 检查Python版本
python --version

# 安装Python 3.8+
# macOS (使用Homebrew)
brew install python@3.9

# Ubuntu/Debian
sudo apt update
sudo apt install python3.9

# CentOS/RHEL
sudo yum install python39

# 创建虚拟环境
python3.9 -m venv backup_env
source backup_env/bin/activate  # Linux/macOS
# 或
backup_env\Scripts\activate  # Windows
```

### 问题2: 依赖包安装失败

**症状**:
```
ERROR: Could not install packages due to an EnvironmentError
```

**解决方案**:
```bash
# 升级pip
pip install --upgrade pip

# 使用国内镜像源
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple/

# 如果仍然失败，尝试单独安装
pip install aiofiles psutil colorama tqdm pyyaml jsonschema watchdog

# 检查系统依赖（Linux）
sudo apt install python3-dev build-essential
```

### 问题3: 模块导入错误

**症状**:
```
ModuleNotFoundError: No module named 'xxx'
```

**解决方案**:
```bash
# 检查当前Python路径
python -c "import sys; print(sys.path)"

# 检查已安装的包
pip list

# 重新安装缺失的包
pip install <missing_package>

# 检查虚拟环境是否激活
which python
```

## ⚙️ 配置问题

### 问题1: 配置文件格式错误

**症状**:
```
JSONDecodeError: Expecting ',' delimiter
```

**诊断**:
```bash
# 验证JSON格式
python -m json.tool backup_config.json
```

**解决方案**:
```bash
# 备份原配置
cp backup_config.json backup_config.json.bak

# 重新生成配置
python enhanced_backup_tool.py --wizard

# 或手动修复JSON格式
# 常见错误：
# - 缺少逗号
# - 多余的逗号
# - 引号不匹配
# - 中文字符问题
```

### 问题2: 路径配置错误

**症状**:
```
FileNotFoundError: [Errno 2] No such file or directory
```

**诊断**:
```bash
# 检查源目录
ls -la "/path/to/source"

# 检查目标目录
ls -la "/path/to/target"

# 检查路径权限
stat "/path/to/directory"
```

**解决方案**:
```json
{
  "source_directory": "/absolute/path/to/source",
  "target_directory": "/absolute/path/to/target"
}
```

### 问题3: 配置验证失败

**症状**:
```
ConfigError: Invalid configuration
```

**解决方案**:
```python
# 使用配置验证工具
from config import BackupConfig

config = BackupConfig()
try:
    config.validate_config(config_data)
except Exception as e:
    print(f"配置错误: {e}")
```

## 🔐 权限问题

### 问题1: 文件权限不足

**症状**:
```
PermissionError: [Errno 13] Permission denied
```

**诊断**:
```bash
# 检查文件权限
ls -la /path/to/file

# 检查目录权限
ls -ld /path/to/directory

# 检查当前用户
whoami
id
```

**解决方案**:
```bash
# 方案1: 修改文件权限（谨慎使用）
chmod 644 /path/to/file
chmod 755 /path/to/directory

# 方案2: 修改所有者
sudo chown $USER:$USER /path/to/file

# 方案3: 使用sudo运行（不推荐）
sudo python enhanced_backup_tool.py -c config.json

# 方案4: 添加用户到相应组
sudo usermod -a -G groupname username
```

### 问题2: 网络驱动器权限

**症状**:
```
OSError: [Errno 95] Operation not supported
```

**解决方案**:
```bash
# 检查挂载状态
mount | grep /path/to/network/drive

# 重新挂载网络驱动器
sudo umount /path/to/network/drive
sudo mount -t cifs //server/share /path/to/network/drive -o username=user,password=pass

# 或使用SMB协议
sudo mount -t smbfs //server/share /path/to/network/drive
```

### 问题3: macOS权限问题

**症状**:
在macOS上访问某些目录被拒绝

**解决方案**:
```bash
# 授予终端完全磁盘访问权限
# 系统偏好设置 > 安全性与隐私 > 隐私 > 完全磁盘访问权限
# 添加终端应用

# 或使用命令行授权
sudo spctl --master-disable
```

## ⚡ 性能问题

### 问题1: 备份速度慢

**症状**:
备份大文件或大量文件时速度很慢

**诊断**:
```bash
# 监控I/O性能
iostat -x 1

# 监控网络性能（网络备份）
iftop

# 检查磁盘使用率
df -h

# 检查CPU使用率
top
```

**解决方案**:
```json
{
  "performance": {
    "max_threads": 4,
    "chunk_size": 65536,
    "enable_async_io": true,
    "batch_size": 100
  }
}
```

### 问题2: CPU使用率过高

**症状**:
```
CPU使用率持续100%
```

**解决方案**:
```json
{
  "performance": {
    "max_threads": 2,  // 减少线程数
    "cpu_limit_percent": 80,
    "enable_throttling": true
  }
}
```

### 问题3: 磁盘I/O瓶颈

**症状**:
磁盘使用率100%，备份停滞

**解决方案**:
```bash
# 检查磁盘健康状态
sudo smartctl -a /dev/sda

# 优化I/O调度
echo deadline | sudo tee /sys/block/sda/queue/scheduler

# 调整配置
```

```json
{
  "performance": {
    "io_priority": "low",
    "sync_frequency": 1000,
    "buffer_size": 32768
  }
}
```

## 💾 内存问题

### 问题1: 内存不足

**症状**:
```
MemoryError
或
killed (进程被系统杀死)
```

**诊断**:
```bash
# 检查内存使用
free -h

# 监控进程内存使用
top -p $(pgrep -f enhanced_backup_tool)

# 检查交换空间
swapon --show
```

**解决方案**:
```json
{
  "performance": {
    "memory_limit_mb": 512,
    "max_threads": 2,
    "batch_size": 50,
    "enable_streaming": true
  }
}
```

### 问题2: 内存泄漏

**症状**:
内存使用持续增长，不释放

**诊断**:
```python
# 使用内存分析工具
from memory_profiler import profile

@profile
def backup_function():
    # 备份代码
    pass

# 运行分析
python -m memory_profiler enhanced_backup_tool.py
```

**解决方案**:
```python
# 显式释放大对象
large_data = None
gc.collect()

# 使用上下文管理器
with open(file_path, 'rb') as f:
    data = f.read()
    # 处理数据
# 文件自动关闭，内存释放
```

### 问题3: 大目录扫描内存溢出

**症状**:
扫描包含大量文件的目录时内存溢出

**解决方案**:
```python
# 使用生成器而不是列表
def scan_files_generator(directory):
    for root, dirs, files in os.walk(directory):
        for file in files:
            yield os.path.join(root, file)

# 分批处理
def process_files_in_batches(directory, batch_size=1000):
    batch = []
    for file_path in scan_files_generator(directory):
        batch.append(file_path)
        if len(batch) >= batch_size:
            process_batch(batch)
            batch = []
    
    if batch:
        process_batch(batch)
```

## 🌐 网络问题

### 问题1: 网络连接超时

**症状**:
```
TimeoutError: Connection timed out
```

**诊断**:
```bash
# 测试网络连接
ping target_server

# 测试端口连接
telnet target_server 22

# 检查DNS解析
nslookup target_server
```

**解决方案**:
```json
{
  "network": {
    "timeout": 60,
    "retry_count": 3,
    "retry_delay": 5,
    "keep_alive": true
  }
}
```

### 问题2: 网络备份中断

**症状**:
网络备份过程中连接断开

**解决方案**:
```json
{
  "backup_settings": {
    "enable_resume": true,
    "checkpoint_interval": 100,
    "verify_integrity": true
  },
  "network": {
    "auto_reconnect": true,
    "max_reconnect_attempts": 5
  }
}
```

### 问题3: 带宽限制

**症状**:
网络备份占用过多带宽

**解决方案**:
```json
{
  "network": {
    "bandwidth_limit_mbps": 10,
    "throttle_enabled": true,
    "priority": "low"
  }
}
```

## 🔒 安全问题

### 问题1: 敏感数据误报

**症状**:
正常文件被标记为敏感数据

**解决方案**:
```json
{
  "security": {
    "sensitive_patterns": {
      "passwords": ["password\\s*=\\s*['\"]([^'\"]+)['\"]"]
    },
    "whitelist_patterns": [
      "test_password",
      "example_key"
    ],
    "exclude_file_types": [".log", ".tmp"]
  }
}
```

### 问题2: 安全扫描性能问题

**症状**:
安全扫描导致备份速度极慢

**解决方案**:
```json
{
  "security": {
    "scan_file_size_limit_mb": 10,
    "scan_timeout_seconds": 30,
    "parallel_scan": true,
    "cache_scan_results": true
  }
}
```

### 问题3: 高风险文件阻止过度

**症状**:
过多文件被阻止备份

**解决方案**:
```json
{
  "security": {
    "block_threshold": 0.1,  // 10%以下才阻止
    "manual_review_required": true,
    "whitelist_directories": ["/safe/path"]
  }
}
```

## 📊 日志分析

### 日志级别说明

| 级别 | 含义 | 示例 |
|------|------|------|
| DEBUG | 调试信息 | 文件扫描详情 |
| INFO | 一般信息 | 备份开始/完成 |
| WARNING | 警告信息 | 文件跳过 |
| ERROR | 错误信息 | 文件复制失败 |
| CRITICAL | 严重错误 | 系统故障 |

### 常见日志模式

#### 成功备份
```
[INFO] 2024-01-01 10:00:00 - Backup started
[INFO] 2024-01-01 10:00:01 - Scanning source directory: /source
[INFO] 2024-01-01 10:00:05 - Found 1000 files to backup
[INFO] 2024-01-01 10:05:00 - Backup completed successfully
[INFO] 2024-01-01 10:05:00 - Files copied: 950, Skipped: 50, Errors: 0
```

#### 权限错误
```
[ERROR] 2024-01-01 10:02:30 - Permission denied: /source/protected_file.txt
[WARNING] 2024-01-01 10:02:30 - Skipping file due to permission error
```

#### 磁盘空间不足
```
[ERROR] 2024-01-01 10:03:45 - No space left on device: /target
[CRITICAL] 2024-01-01 10:03:45 - Backup aborted due to insufficient disk space
```

#### 内存警告
```
[WARNING] 2024-01-01 10:04:15 - Memory usage high: 85%
[WARNING] 2024-01-01 10:04:20 - Reducing batch size to conserve memory
```

### 日志分析工具

```bash
# 查看最新日志
tail -f backup.log

# 搜索错误
grep "ERROR" backup.log

# 统计错误类型
grep "ERROR" backup.log | cut -d':' -f3 | sort | uniq -c

# 分析性能
grep "duration" backup.log | awk '{print $NF}' | sort -n

# 查看特定时间段的日志
sed -n '/2024-01-01 10:00:00/,/2024-01-01 11:00:00/p' backup.log
```

## 🔧 高级调试

### 启用调试模式

```bash
# 设置环境变量
export DEBUG_MODE=true
export LOG_LEVEL=DEBUG

# 运行调试版本
python enhanced_backup_tool.py -c config.json --debug --verbose
```

### 性能分析

```python
# 使用cProfile分析性能
python -m cProfile -o backup_profile.prof enhanced_backup_tool.py

# 分析结果
python -c "
import pstats
p = pstats.Stats('backup_profile.prof')
p.sort_stats('cumulative').print_stats(20)
"
```

### 内存分析

```python
# 使用memory_profiler
pip install memory-profiler

# 分析内存使用
python -m memory_profiler enhanced_backup_tool.py

# 生成内存使用图表
mprof run enhanced_backup_tool.py
mprof plot
```

### 网络调试

```bash
# 监控网络连接
netstat -an | grep :22

# 抓包分析
sudo tcpdump -i any -w backup_traffic.pcap host target_server

# 分析网络延迟
ping -c 100 target_server | tail -1
```

### 系统调用跟踪

```bash
# Linux: 使用strace
strace -f -e trace=file python enhanced_backup_tool.py

# macOS: 使用dtruss
sudo dtruss -f python enhanced_backup_tool.py
```

## 🆘 紧急恢复

### 备份中断恢复

```bash
# 检查备份状态
python enhanced_backup_tool.py --status

# 恢复中断的备份
python enhanced_backup_tool.py --resume

# 强制重新开始
python enhanced_backup_tool.py --force-restart
```

### 配置文件恢复

```bash
# 恢复默认配置
python enhanced_backup_tool.py --reset-config

# 从备份恢复配置
cp backup_config.json.bak backup_config.json

# 重新生成配置
python enhanced_backup_tool.py --wizard
```

### 数据完整性检查

```bash
# 验证备份完整性
python enhanced_backup_tool.py --verify

# 生成校验和
find /backup/path -type f -exec md5sum {} \; > backup_checksums.md5

# 验证校验和
md5sum -c backup_checksums.md5
```

## 📞 获取帮助

### 收集诊断信息

运行以下脚本收集系统信息：

```bash
#!/bin/bash
# collect_diagnostics.sh

echo "=== 系统信息 ==="
uname -a
echo

echo "=== Python信息 ==="
python --version
pip --version
echo

echo "=== 依赖包信息 ==="
pip list | grep -E "aiofiles|psutil|colorama|tqdm|pyyaml|jsonschema|watchdog"
echo

echo "=== 磁盘空间 ==="
df -h
echo

echo "=== 内存信息 ==="
free -h 2>/dev/null || vm_stat
echo

echo "=== 最近错误日志 ==="
tail -20 backup.log 2>/dev/null || echo "日志文件不存在"
echo

echo "=== 配置文件 ==="
cat backup_config.json 2>/dev/null || echo "配置文件不存在"
```

### 提交问题报告

提交问题时请包含：

1. **系统信息**: 操作系统、Python版本
2. **错误信息**: 完整的错误堆栈
3. **配置文件**: 相关配置（隐藏敏感信息）
4. **日志文件**: 相关日志片段
5. **复现步骤**: 详细的操作步骤
6. **预期行为**: 期望的正确行为

### 社区支持

- **GitHub Issues**: 报告Bug和功能请求
- **讨论区**: 技术讨论和经验分享
- **文档**: 查看最新文档和FAQ

---

如果本手册未能解决您的问题，请提交详细的问题报告，我们会尽快协助解决。