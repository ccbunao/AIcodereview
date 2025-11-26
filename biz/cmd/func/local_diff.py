"""
本地代码 Diff 审查功能
支持对本地 Git 仓库的代码差异进行审查
"""
import os
from typing import List, Dict, Any

from biz.cmd.func.base import LLMReviewFunc
from biz.utils.code_reviewer import CodeReviewer
from biz.utils.git_diff import GitDiffGetter, filter_changes


class LocalDiffReviewFunc(LLMReviewFunc):
    """
    对本地 Git 仓库的代码差异进行审查
    """
    
    SYSTEM_PROMPT = """
        你是一位资深的代码审查专家，请对以下代码变更进行详细的审查。
        
        请关注以下方面：
        1. 代码质量和规范性
        2. 潜在 bug 和安全隐患
        3. 性能优化建议
        4. 代码可维护性
        5. 最佳实践
        
        请给出详细的审查意见和具体的改进建议。
        """

    def __init__(self):
        super().__init__()
        self.repo_path = None
        self.diff_type = None  # 'staged', 'unstaged', 'commits', 'branches'
        self.git_diff_getter = None

    def parse_arguments(self):
        """解析用户输入的参数"""
        # 获取仓库路径
        default_path = os.getcwd()
        self.repo_path = input(
            f"请输入 Git 仓库路径 (默认: {default_path}): "
        ).strip() or default_path
        
        # 验证路径
        if not os.path.isdir(self.repo_path):
            raise ValueError(f"路径不存在: {self.repo_path}")
        
        # 初始化 Git Diff Getter
        try:
            self.git_diff_getter = GitDiffGetter(self.repo_path)
        except Exception as e:
            raise ValueError(f"初始化 Git 仓库失败: {e}")
        
        # 选择 diff 类型
        print("\n请选择要审查的代码差异类型:")
        print("1. 暂存区的改动 (已 git add，未 commit)")
        print("2. 工作区的改动 (未 git add)")
        print("3. 两个提交之间的差异")
        print("4. 两个分支之间的差异")
        
        while True:
            choice = input("请输入数字 (1-4): ").strip()
            if choice == '1':
                self.diff_type = 'staged'
                break
            elif choice == '2':
                self.diff_type = 'unstaged'
                break
            elif choice == '3':
                self.diff_type = 'commits'
                break
            elif choice == '4':
                self.diff_type = 'branches'
                break
            else:
                print("❌ 无效的选择，请输入 1-4")
    
    def get_commits_text(self, base: str = None, head: str = 'HEAD') -> str:
        """获取提交信息文本"""
        commits = self.git_diff_getter.get_commit_messages(base, head)
        if not commits:
            return ""
        return ';'.join(commit.get('title', '') for commit in commits)
    
    def get_changes_and_commits(self) -> tuple[List[Dict], str]:
        """
        根据选择的 diff 类型获取代码变更和提交信息
        
        Returns:
            (过滤后的 changes 列表, 提交信息文本)
        """
        changes = []
        commits_text = ""
        
        if self.diff_type == 'staged':
            print("获取暂存区的改动...")
            changes = self.git_diff_getter.get_diff_staged()
            # 暂存区通常只取 HEAD 的提交信息作为参考
            commits = self.git_diff_getter.get_commit_messages(None, 'HEAD')
            commits_text = commits[0].get('title', '') if commits else ""
            
        elif self.diff_type == 'unstaged':
            print("获取工作区的改动...")
            changes = self.git_diff_getter.get_diff_unstaged()
            # 工作区改动通常取 HEAD 的提交信息
            commits = self.git_diff_getter.get_commit_messages(None, 'HEAD')
            commits_text = commits[0].get('title', '') if commits else ""
            
        elif self.diff_type == 'commits':
            base = input("请输入起始提交 (如 HEAD~1, main, 或 commit hash): ").strip()
            head = input("请输入结束提交 (默认: HEAD): ").strip() or 'HEAD'
            print(f"获取提交 {base}..{head} 之间的差异...")
            changes = self.git_diff_getter.get_diff_commits(base, head)
            commits_text = self.get_commits_text(base, head)
            
        elif self.diff_type == 'branches':
            base_branch = input("请输入基础分支名 (如 main, master): ").strip()
            target_branch = input("请输入目标分支名 (默认: HEAD): ").strip() or 'HEAD'
            print(f"获取分支 {base_branch}..{target_branch} 之间的差异...")
            changes = self.git_diff_getter.get_diff_branches(base_branch, target_branch)
            commits_text = self.get_commits_text(base_branch, target_branch)
        
        # 过滤文件类型
        filtered_changes = filter_changes(changes)
        
        return filtered_changes, commits_text
    
    def get_prompts(self, text: str) -> List[Dict[str, Any]]:
        """
        注意：这个方法实际上不会被直接调用
        实际的 prompts 在 CodeReviewer 中处理
        这里只是实现接口要求
        """
        return [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": f"请审查以下代码变更:\n\n{text}"},
        ]
    
    def process(self):
        """执行审查流程"""
        try:
            self.parse_arguments()
            
            # 获取代码变更
            changes, commits_text = self.get_changes_and_commits()
            
            if not changes:
                print("❌ 未找到符合条件的代码变更，可能原因:")
                print("   1. 没有代码改动")
                print("   2. 改动文件不在支持的文件类型列表中")
                print("   3. 选择的提交/分支之间没有差异")
                return
            
            # 显示变更摘要
            print(f"\n📊 变更摘要:")
            print(f"   文件数量: {len(changes)}")
            total_additions = sum(c.get('additions', 0) for c in changes)
            total_deletions = sum(c.get('deletions', 0) for c in changes)
            print(f"   新增行数: +{total_additions}")
            print(f"   删除行数: -{total_deletions}")
            print(f"   变更文件:")
            for change in changes:
                path = change.get('new_path', '')
                adds = change.get('additions', 0)
                dels = change.get('deletions', 0)
                print(f"     - {path} (+{adds}/-{dels})")
            
            # 确认是否继续
            if not self.confirm_action("\n是否确认发送 Review 请求？(y/n): "):
                print("用户取消操作，退出程序。")
                return
            
            # 执行代码审查（复用现有的 CodeReviewer）
            print("\n🔄 正在执行代码审查...")
            code_reviewer = CodeReviewer()
            
            # 将 changes 列表转换为字符串格式（与 webhook 处理方式一致）
            changes_text = str(changes)
            
            # 调用审查方法
            review_result = code_reviewer.review_and_strip_code(changes_text, commits_text)
            
            # 显示结果
            print("\n" + "="*60)
            print("📝 代码审查结果:")
            print("="*60)
            print(review_result)
            print("="*60)
            
            # 可选：保存结果到文件
            if self.confirm_action("\n是否保存审查结果到文件？(y/n): "):
                output_file = input("请输入文件名 (默认: review_result.md): ").strip() or "review_result.md"
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(f"# 代码审查结果\n\n")
                    f.write(f"**审查类型**: {self.diff_type}\n")
                    f.write(f"**仓库路径**: {self.repo_path}\n")
                    f.write(f"**变更文件数**: {len(changes)}\n\n")
                    f.write(review_result)
                print(f"✅ 结果已保存到: {output_file}")
                
        except Exception as e:
            print(f"❌ 执行失败: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv("conf/.env")
    func = LocalDiffReviewFunc()
    func.process()

