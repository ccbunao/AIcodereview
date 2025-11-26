# 本地代码 Diff 审查使用说明

## 功能简介

本地代码 Diff 审查功能允许你在本地 Git 仓库中直接进行代码审查，无需依赖 Webhook。支持以下场景：

1. **暂存区的改动**：审查已 `git add` 但未 `git commit` 的代码
2. **工作区的改动**：审查未 `git add` 的代码变更
3. **提交之间的差异**：审查两个提交之间的代码差异
4. **分支之间的差异**：审查两个分支之间的代码差异

## 使用方法

### 方式一：通过命令行工具菜单

```bash
python -m biz.cmd.review
```

然后在菜单中选择选项 `5`（Review 本地代码 Diff）

### 方式二：直接运行本地 Diff 审查

```bash
python -m biz.cmd.func.local_diff
```

### 方式三：在 Python 代码中使用

```python
from biz.utils.git_diff import GitDiffGetter, filter_changes
from biz.utils.code_reviewer import CodeReviewer

# 1. 初始化 Git Diff 获取器
git_diff = GitDiffGetter('/path/to/your/repo')  # 不传参数则使用当前目录

# 2. 获取代码变更（选择其中一种方式）
# 方式A: 获取暂存区的改动
changes = git_diff.get_diff_staged()

# 方式B: 获取工作区的改动
changes = git_diff.get_diff_unstaged()

# 方式C: 获取两个提交之间的差异
changes = git_diff.get_diff_commits('HEAD~1', 'HEAD')

# 方式D: 获取两个分支之间的差异
changes = git_diff.get_diff_branches('main', 'feature-branch')

# 3. 过滤文件类型
filtered_changes = filter_changes(changes)

# 4. 获取提交信息（如果需要）
commits = git_diff.get_commit_messages('HEAD~1', 'HEAD')
commits_text = ';'.join(c['title'] for c in commits)

# 5. 执行代码审查
code_reviewer = CodeReviewer()
review_result = code_reviewer.review_and_strip_code(str(filtered_changes), commits_text)
print(review_result)
```

## 验证测试

### 测试步骤

1. **准备测试环境**

```bash
# 进入项目目录
cd /home/ccbunao/work/AI-Codereview-Gitlab

# 确保配置了环境变量（至少需要 LLM 配置）
# 检查 conf/.env 文件是否存在并配置了 LLM_PROVIDER 和对应的 API_KEY
```

2. **创建测试 Git 仓库（如果还没有）**

```bash
# 在项目目录或任意目录创建一个测试仓库
mkdir test_repo && cd test_repo
git init

# 创建初始文件
echo "print('hello')" > test.py
git add test.py
git commit -m "Initial commit"

# 修改文件，创建一些改动
echo "print('hello')" >> test.py
echo "print('world')" >> test.py

# 现在你可以测试不同的 diff 场景
```

3. **测试暂存区改动**

```bash
cd test_repo

# 添加改动到暂存区
git add test.py

# 运行审查
python -m biz.cmd.func.local_diff
# 选择选项 1（暂存区的改动）
```

4. **测试工作区改动**

```bash
cd test_repo

# 确保有未暂存的改动
echo "# 新注释" >> test.py  # 不要 git add

# 运行审查
python -m biz.cmd.func.local_diff
# 选择选项 2（工作区的改动）
```

5. **测试提交之间的差异**

```bash
cd test_repo

# 提交一些改动
git commit -m "Add new feature"

# 运行审查
python -m biz.cmd.func.local_diff
# 选择选项 3（提交之间的差异）
# 输入: HEAD~1 和 HEAD
```

## 快速验证脚本

创建一个简单的验证脚本：

```python
# test_local_diff.py
import sys
import os
from pathlib import Path

# 添加项目路径到 sys.path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv("conf/.env")

from biz.utils.git_diff import GitDiffGetter, filter_changes

def test_git_diff_getter():
    """测试 Git Diff Getter 基本功能"""
    print("=" * 60)
    print("测试 Git Diff Getter")
    print("=" * 60)
    
    # 使用当前目录作为测试仓库
    try:
        git_diff = GitDiffGetter()
        print(f"✅ 成功初始化 Git 仓库: {git_diff.repo_path}")
        
        # 测试获取暂存区改动
        print("\n1. 测试获取暂存区改动...")
        staged_changes = git_diff.get_diff_staged()
        print(f"   暂存区改动文件数: {len(staged_changes)}")
        if staged_changes:
            for change in staged_changes[:3]:  # 只显示前3个
                print(f"   - {change.get('new_path', 'unknown')}")
        
        # 测试获取工作区改动
        print("\n2. 测试获取工作区改动...")
        unstaged_changes = git_diff.get_diff_unstaged()
        print(f"   工作区改动文件数: {len(unstaged_changes)}")
        if unstaged_changes:
            for change in unstaged_changes[:3]:
                print(f"   - {change.get('new_path', 'unknown')}")
        
        # 测试过滤功能
        print("\n3. 测试过滤功能...")
        all_changes = staged_changes + unstaged_changes
        filtered = filter_changes(all_changes)
        print(f"   原始文件数: {len(all_changes)}")
        print(f"   过滤后文件数: {len(filtered)}")
        
        # 测试获取提交信息
        print("\n4. 测试获取提交信息...")
        commits = git_diff.get_commit_messages(None, 'HEAD')
        print(f"   获取到的提交数: {len(commits)}")
        if commits:
            print(f"   最新提交: {commits[0].get('title', 'N/A')}")
        
        print("\n✅ 所有测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_git_diff_getter()
    sys.exit(0 if success else 1)
```

运行验证脚本：

```bash
cd /home/ccbunao/work/AI-Codereview-Gitlab
python test_local_diff.py
```

## 常见问题

### 1. 提示 "未找到 git 命令"

确保系统已安装 Git：
```bash
git --version
```

### 2. 提示 "不是一个有效的 Git 仓库"

确保在 Git 仓库目录下运行，或指定正确的仓库路径。

### 3. 没有检测到变更

- 检查是否有实际的代码改动
- 检查改动的文件是否在 `SUPPORTED_EXTENSIONS` 配置的文件类型列表中
- 确认 Git 状态：`git status`

### 4. LLM 调用失败

检查 `.env` 文件中的 LLM 配置：
- `LLM_PROVIDER` 是否正确设置
- 对应的 API_KEY 是否配置
- API 是否可访问

## 与 Webhook 版本的区别

| 特性 | Webhook 版本 | 本地版本 |
|------|-------------|---------|
| 触发方式 | GitLab/GitHub/Gitea Webhook | 手动执行命令 |
| 适用场景 | CI/CD 自动化 | 本地开发时即时审查 |
| 审查对象 | MR/PR/Push | 工作区/暂存区/提交/分支 |
| 结果保存 | 保存到数据库和 Git 平台 | 可选保存到本地文件 |
| 消息通知 | 支持钉钉/企业微信/飞书 | 不支持（本地场景） |

## 最佳实践

1. **在提交前审查**：使用"暂存区改动"功能审查即将提交的代码
2. **审查前一个提交**：使用 `HEAD~1..HEAD` 审查最后一次提交
3. **分支合并前审查**：使用"分支之间的差异"审查 feature 分支与 main 分支的差异
4. **保存审查结果**：审查完成后保存到文件，便于后续参考

