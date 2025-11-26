"""
本地 Git 仓库的 Diff 获取工具
用于在本地执行代码审查时获取代码差异
"""
import os
import re
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple


class GitDiffGetter:
    """本地 Git 仓库 Diff 获取器"""
    
    def __init__(self, repo_path: str = None):
        """
        初始化 Git Diff 获取器
        
        Args:
            repo_path: Git 仓库路径，如果为 None 则使用当前工作目录
        """
        if repo_path is None:
            repo_path = os.getcwd()
        self.repo_path = Path(repo_path).resolve()
        self._validate_git_repo()
    
    def _validate_git_repo(self):
        """验证是否为有效的 Git 仓库"""
        git_dir = self.repo_path / '.git'
        if not git_dir.exists() and not (self.repo_path.parent / '.git').exists():
            raise ValueError(f"路径 {self.repo_path} 不是一个有效的 Git 仓库")
    
    def _run_git_command(self, args: List[str]) -> Tuple[str, int]:
        """
        执行 Git 命令
        
        Args:
            args: Git 命令参数列表
            
        Returns:
            (输出内容, 返回码)
        """
        try:
            # 切换到仓库目录执行 git 命令
            result = subprocess.run(
                ['git'] + args,
                cwd=str(self.repo_path),
                capture_output=True,
                text=True,
                check=False
            )
            return result.stdout, result.returncode
        except FileNotFoundError:
            raise RuntimeError("未找到 git 命令，请确保已安装 Git")
        except Exception as e:
            raise RuntimeError(f"执行 git 命令失败: {e}")
    
    def get_diff_working_tree(self, cached: bool = False) -> List[Dict[str, Any]]:
        """
        获取工作区与暂存区（或 HEAD）的差异
        
        Args:
            cached: 如果为 True，比较暂存区与 HEAD；如果为 False，比较工作区与暂存区
            
        Returns:
            格式化的 changes 列表
        """
        args = ['diff', '--no-color']
        if cached:
            args.append('--cached')
        else:
            args.append('--no-ext-diff')
        
        # 添加 --no-renames 避免重命名文件导致的复杂处理
        args.extend(['--no-renames', '--'])
        
        output, returncode = self._run_git_command(args)
        
        if returncode != 0 and returncode != 1:  # 0=有差异, 1=无差异，其他=错误
            raise RuntimeError(f"git diff 命令执行失败，返回码: {returncode}")
        
        if not output.strip():
            return []
        
        return self._parse_git_diff_output(output)
    
    def get_diff_commits(self, base: str, head: str = 'HEAD') -> List[Dict[str, Any]]:
        """
        获取两个提交之间的差异
        
        Args:
            base: 基础提交（如 'HEAD~1', 'main', 'commit_hash'）
            head: 目标提交（默认为 'HEAD'）
            
        Returns:
            格式化的 changes 列表
        """
        args = ['diff', '--no-color', '--no-renames', base, head, '--']
        output, returncode = self._run_git_command(args)
        
        if returncode != 0 and returncode != 1:
            raise RuntimeError(f"git diff 命令执行失败，返回码: {returncode}")
        
        if not output.strip():
            return []
        
        return self._parse_git_diff_output(output)
    
    def get_diff_branches(self, base_branch: str, target_branch: str) -> List[Dict[str, Any]]:
        """
        获取两个分支之间的差异
        
        Args:
            base_branch: 基础分支名
            target_branch: 目标分支名
            
        Returns:
            格式化的 changes 列表
        """
        return self.get_diff_commits(base_branch, target_branch)
    
    def get_diff_staged(self) -> List[Dict[str, Any]]:
        """
        获取暂存区与 HEAD 的差异（已 git add 但未 commit 的改动）
        
        Returns:
            格式化的 changes 列表
        """
        return self.get_diff_working_tree(cached=True)
    
    def get_diff_unstaged(self) -> List[Dict[str, Any]]:
        """
        获取工作区与暂存区的差异（未 git add 的改动）
        
        Returns:
            格式化的 changes 列表
        """
        return self.get_diff_working_tree(cached=False)
    
    def _parse_git_diff_output(self, diff_output: str) -> List[Dict[str, Any]]:
        """
        解析 Git diff 输出，转换为统一的 changes 格式
        
        Git diff 格式示例：
        diff --git a/file1.py b/file1.py
        index 1234567..abcdefg 100644
        --- a/file1.py
        +++ b/file1.py
        @@ -10,6 +10,7 @@ def hello():
             print("Hello")
        +    print("World")
             return True
        
        Returns:
            格式化的 changes 列表，格式与 webhook_handler 返回的一致
        """
        changes = []
        current_change = None
        current_diff_lines = []
        new_path = None
        old_path = None
        
        lines = diff_output.split('\n')
        i = 0
        
        while i < len(lines):
            line = lines[i]
            
            # 检测新的文件 diff 开始
            if line.startswith('diff --git'):
                # 如果有之前未完成的 change，先保存
                if current_change is not None and new_path:
                    current_change['diff'] = '\n'.join(current_diff_lines)
                    changes.append(current_change)
                
                # 解析文件路径
                # 格式: diff --git a/path/to/file b/path/to/file
                match = re.match(r'diff --git a/(.+) b/(.+)', line)
                if match:
                    old_path = match.group(1)
                    new_path = match.group(2)
                
                # 初始化新的 change
                current_change = {
                    'old_path': old_path,
                    'new_path': new_path,
                    'diff': '',
                    'additions': 0,
                    'deletions': 0,
                    'deleted_file': False
                }
                current_diff_lines = [line]
                i += 1
                
                # 跳过 index 行和 mode 行（如果存在）
                while i < len(lines) and (
                    lines[i].startswith('index ') or
                    lines[i].startswith('new file mode') or
                    lines[i].startswith('deleted file mode') or
                    lines[i].startswith('old mode') or
                    lines[i].startswith('new mode') or
                    lines[i].startswith('similarity index')
                ):
                    current_diff_lines.append(lines[i])
                    # 检测删除的文件
                    if lines[i].startswith('deleted file mode'):
                        current_change['deleted_file'] = True
                    i += 1
                
                # 添加 --- 和 +++ 行
                if i < len(lines) and lines[i].startswith('---'):
                    current_diff_lines.append(lines[i])
                    i += 1
                if i < len(lines) and lines[i].startswith('+++'):
                    current_diff_lines.append(lines[i])
                    # 检查是否为删除文件（+++ /dev/null）
                    if '/dev/null' in lines[i]:
                        current_change['deleted_file'] = True
                    i += 1
                
                continue
            
            # 收集 diff 内容
            if current_change is not None:
                current_diff_lines.append(line)
                
                # 统计新增和删除的行数
                if line.startswith('+') and not line.startswith('+++'):
                    current_change['additions'] += 1
                elif line.startswith('-') and not line.startswith('---'):
                    current_change['deletions'] += 1
            
            i += 1
        
        # 保存最后一个 change
        if current_change is not None and new_path:
            current_change['diff'] = '\n'.join(current_diff_lines)
            changes.append(current_change)
        
        return changes
    
    def get_commit_messages(self, base: str = None, head: str = 'HEAD') -> List[Dict[str, str]]:
        """
        获取提交信息列表
        
        Args:
            base: 起始提交，如果为 None 则只返回 HEAD 的提交信息
            head: 结束提交（默认为 'HEAD'）
            
        Returns:
            提交信息列表，格式: [{'id': '...', 'title': '...', 'message': '...'}]
        """
        if base:
            # 获取 base..head 之间的所有提交
            args = ['log', '--pretty=format:%H|%s|%b', f'{base}..{head}']
        else:
            # 只获取 HEAD 的提交信息
            args = ['log', '-1', '--pretty=format:%H|%s|%b']
        
        output, returncode = self._run_git_command(args)
        
        if returncode != 0:
            return []
        
        if not output.strip():
            return []
        
        commits = []
        for line in output.strip().split('\n'):
            parts = line.split('|', 2)
            if len(parts) >= 2:
                commits.append({
                    'id': parts[0],
                    'title': parts[1],
                    'message': parts[2] if len(parts) > 2 else parts[1]
                })
        
        return commits


def filter_changes(changes: list, supported_extensions: List[str] = None) -> list:
    """
    过滤 changes，只保留支持的文件类型以及必要的字段信息
    这个函数与 webhook_handler 中的 filter_changes 功能相同
    
    Args:
        changes: 原始 changes 列表
        supported_extensions: 支持的文件扩展名列表，如果为 None 则从环境变量读取
        
    Returns:
        过滤后的 changes 列表
    """
    if supported_extensions is None:
        extensions_str = os.getenv('SUPPORTED_EXTENSIONS', '.java,.py,.php,.yml,.vue,.go,.c,.cpp,.h,.js,.css,.md,.sql')
        supported_extensions = [ext.strip() for ext in extensions_str.split(',') if ext.strip()]
    
    # 过滤已删除的文件
    filter_deleted_files_changes = [change for change in changes if not change.get("deleted_file")]
    
    # 过滤文件扩展名，仅保留 diff 和 new_path 字段
    filtered_changes = [
        {
            'diff': item.get('diff', ''),
            'new_path': item.get('new_path', item.get('old_path', '')),
            'additions': item.get('additions', 0),
            'deletions': item.get('deletions', 0)
        }
        for item in filter_deleted_files_changes
        if any((item.get('new_path', item.get('old_path', '')) or '').endswith(ext) 
               for ext in supported_extensions)
    ]
    
    return filtered_changes

