"""
记账小助手 v3.6.1 - 完整修复版
功能：收入/支出/存款账户管理 + 支持元角分单位 + 存款分类 + 预算管理 + 全面优化
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from tkinter import *
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# 配置日志
logging.basicConfig(
    filename='../finance_app.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# =====================
# 数据模型层
# =====================
class Transaction:
    """交易记录基类"""
    def __init__(self, amount: float, category: str, date: str = None,
                 note: str = "", unit: str = "元"):
        self.amount = abs(amount)
        self.category = category
        self.date = date or datetime.now().strftime("%Y-%m-%d %H:%M")
        self.note = note
        self.unit = unit  # 金额单位：元、角、分

    def to_dict(self) -> dict:
        return {
            'amount': self.amount,
            'category': self.category,
            'date': self.date,
            'note': self.note,
            'unit': self.unit
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            amount=data['amount'],
            category=data['category'],
            date=data['date'],
            note=data['note'],
            unit=data.get('unit', "元")
        )

    def get_amount_in_yuan(self) -> float:
        """将金额转换为元"""
        if self.unit == "元":
            return self.amount
        elif self.unit == "角":
            return self.amount / 10
        elif self.unit == "分":
            return self.amount / 100
        return self.amount

class Income(Transaction):
    """收入记录"""
    def __init__(self, amount: float, category: str, date: str = None,
                 note: str = "", unit: str = "元"):
        super().__init__(amount, category, date, note, unit)
        self.trans_type = "收入"

class Expense(Transaction):
    """支出记录"""
    def __init__(self, amount: float, category: str, date: str = None,
                 note: str = "", unit: str = "元"):
        super().__init__(amount, category, date, note, unit)
        self.trans_type = "支出"

class Saving:
    """存款记录"""
    def __init__(self, amount: float, purpose: str = "一般存款", date: str = None,
                 note: str = "", is_withdrawal: bool = False, unit: str = "元"):
        self.amount = abs(amount)
        self.purpose = purpose  # 存款目的/分类
        self.date = date or datetime.now().strftime("%Y-%m-%d %H:%M")
        self.note = note
        self.trans_type = "存款取出" if is_withdrawal else "存款存入"
        self.is_withdrawal = is_withdrawal  # 是否是取款操作
        self.unit = unit  # 金额单位：元、角、分

    def to_dict(self) -> dict:
        return {
            'amount': self.amount,
            'purpose': self.purpose,
            'date': self.date,
            'note': self.note,
            'is_withdrawal': self.is_withdrawal,
            'unit': self.unit
        }

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            amount=data['amount'],
            purpose=data.get('purpose', "一般存款"),
            date=data['date'],
            note=data['note'],
            is_withdrawal=data.get('is_withdrawal', False),
            unit=data.get('unit', "元")
        )

    def get_amount_in_yuan(self) -> float:
        """将金额转换为元"""
        if self.unit == "元":
            return self.amount
        elif self.unit == "角":
            return self.amount / 10
        elif self.unit == "分":
            return self.amount / 100
        return self.amount

class FinanceData:
    """财务数据管理"""
    DATA_FILE = "../finance_data_v3.json"
    BACKUP_FILE = "../finance_data_backup.json"

    def __init__(self):
        self.incomes: List[Income] = []
        self.expenses: List[Expense] = []
        self.savings: List[Saving] = []

        # 默认分类设置
        self.categories = {
            '收入': ['工资', '奖金', '投资', '其他收入'],
            '支出': ['餐饮', '购物', '住房', '交通', '娱乐', '医疗', '教育'],
            '存款': ['一般存款', '紧急备用金', '教育基金', '旅游基金', '购房首付']
        }

        # 支持的单位
        self.units = ['元', '角', '分']

        self.budgets: Dict[str, float] = {}
        self.saving_goals: Dict[str, float] = {}
        self.load_data()

    def _categorize(self, transactions: List[Transaction]) -> Dict[str, float]:
        """分类统计交易记录"""
        categorized = {}
        for t in transactions:
            categorized.setdefault(t.category, 0)
            categorized[t.category] += t.get_amount_in_yuan()
        return categorized

    def clear_all_data(self):
        """清除所有财务数据"""
        self.incomes = []
        self.expenses = []
        self.savings = []
        self.budgets = {}
        self.saving_goals = {}
        self.save_data()
        logging.info("所有财务数据已清除")

    def add_income(self, income: Income):
        """添加收入记录"""
        self.incomes.append(income)
        self.save_data()

    def add_expense(self, expense: Expense):
        """添加支出记录"""
        # 检查是否有足够的余额
        if self.get_balance() < expense.get_amount_in_yuan():
            raise ValueError("可用余额不足，无法进行支出")
        self.expenses.append(expense)
        self.save_data()

    def add_saving(self, saving: Saving):
        """添加存款记录"""
        # 如果是存款操作，检查余额是否足够
        if not saving.is_withdrawal and self.get_balance() < saving.get_amount_in_yuan():
            raise ValueError("可用余额不足，无法进行存款")
        # 如果是取款操作，检查存款总额是否足够
        if saving.is_withdrawal and self.get_total_savings() < saving.get_amount_in_yuan():
            raise ValueError("存款总额不足，无法进行取款")

        self.savings.append(saving)
        self.save_data()

    def get_total_savings(self) -> float:
        """获取存款总额（存入-取出），统一转换为元"""
        total = 0.0
        for s in self.savings:
            amount = s.get_amount_in_yuan()
            if s.is_withdrawal:
                total -= amount
            else:
                total += amount
        return total

    def get_saving_progress(self, year_month: str) -> Tuple[float, float]:
        """获取存款进度"""
        target = self.saving_goals.get(year_month, 0)
        if target <= 0:
            return 0, 0

        saved = 0
        withdrawn = 0

        for s in self.savings:
            if s.date.startswith(year_month):
                amount = s.get_amount_in_yuan()
                if s.is_withdrawal:
                    withdrawn += amount
                else:
                    saved += amount

        return saved - withdrawn, target

    def get_savings_by_purpose(self) -> Dict[str, float]:
        """按目的分类统计存款（存入-取出），统一转换为元"""
        deposit = {}
        withdrawal = {}

        for s in self.savings:
            amount = s.get_amount_in_yuan()
            if not s.is_withdrawal:
                deposit.setdefault(s.purpose, 0)
                deposit[s.purpose] += amount
            else:
                withdrawal.setdefault(s.purpose, 0)
                withdrawal[s.purpose] += amount

        # 计算净存款
        categorized = {}
        for purpose in set(deposit.keys()).union(set(withdrawal.keys())):
            categorized[purpose] = deposit.get(purpose, 0) - withdrawal.get(purpose, 0)

        return categorized

    def get_balance(self) -> float:
        """计算可用余额（收入-支出）"""
        total_income = sum(i.get_amount_in_yuan() for i in self.incomes)
        total_expense = sum(e.get_amount_in_yuan() for e in self.expenses)
        return total_income - total_expense

    def get_budget_status(self) -> dict:
        """获取预算执行情况"""
        analysis = self.analyze_finance('本月')
        status = {}

        for category, budget in self.budgets.items():
            spent = analysis['分类支出'].get(category, 0)
            status[category] = {
                '预算': budget,
                '已支出': spent,
                '剩余': max(0, budget - spent),
                '超支': max(0, spent - budget)
            }
        return status

    def add_category(self, trans_type: str, category: str) -> bool:
        """添加新分类"""
        if trans_type in self.categories and category not in self.categories[trans_type]:
            self.categories[trans_type].append(category)
            self.save_data()
            return True
        return False

    def remove_category(self, trans_type: str, category: str) -> bool:
        """删除分类"""
        if trans_type in self.categories and category in self.categories[trans_type]:
            self.categories[trans_type].remove(category)
            self.save_data()
            return True
        return False

    def set_budget(self, category: str, amount: float):
        """设置分类预算"""
        self.budgets[category] = amount
        self.save_data()

    def set_saving_goal(self, year_month: str, amount: float):
        """设置月度存款目标"""
        self.saving_goals[year_month] = amount
        self.save_data()

    def analyze_finance(self, period: str = '本月') -> dict:
        """财务分析"""
        now = datetime.now()

        def filter_by_date(transactions, period):
            filtered = []
            for t in transactions:
                trans_date = datetime.strptime(t.date, "%Y-%m-%d %H:%M")
                if period == '本月' and trans_date.month == now.month and trans_date.year == now.year:
                    filtered.append(t)
                elif period == '本年' and trans_date.year == now.year:
                    filtered.append(t)
                elif period == '全部':
                    filtered.append(t)
            return filtered

        return {
            '总收入': sum(i.get_amount_in_yuan() for i in filter_by_date(self.incomes, period)),
            '总支出': sum(e.get_amount_in_yuan() for e in filter_by_date(self.expenses, period)),
            '总存款': sum(s.get_amount_in_yuan()
                          for s in filter_by_date(self.savings, period) if not s.is_withdrawal),
            '总取款': sum(s.get_amount_in_yuan()
                          for s in filter_by_date(self.savings, period) if s.is_withdrawal),
            '分类收入': self._categorize(filter_by_date(self.incomes, period)),
            '分类支出': self._categorize(filter_by_date(self.expenses, period)),
            '存款分类': self.get_savings_by_purpose()
        }

    def save_data(self):
        """保存数据到文件"""
        data = {
            'incomes': [i.to_dict() for i in self.incomes],
            'expenses': [e.to_dict() for e in self.expenses],
            'savings': [s.to_dict() for s in self.savings],
            'categories': self.categories,
            'budgets': self.budgets,
            'saving_goals': self.saving_goals
        }

        try:
            # 先备份旧数据
            if os.path.exists(self.DATA_FILE):
                os.replace(self.DATA_FILE, self.BACKUP_FILE)

            with open(self.DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

        except Exception as e:
            logging.error(f"保存数据失败: {str(e)}")
            # 尝试恢复备份
            if os.path.exists(self.BACKUP_FILE):
                os.replace(self.BACKUP_FILE, self.DATA_FILE)
            raise

    def load_data(self):
        """从文件加载数据"""
        # 定义默认分类
        default_categories = {
            '收入': ['工资', '奖金', '投资', '其他收入'],
            '支出': ['餐饮', '购物', '住房', '交通', '娱乐', '医疗', '教育'],
            '存款': ['一般存款', '紧急备用金', '教育基金', '旅游基金', '购房首付']
        }

        try:
            if os.path.exists(self.DATA_FILE):
                with open(self.DATA_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                    # 加载交易记录
                    self.incomes = [Income.from_dict(t) for t in data.get('incomes', [])]
                    self.expenses = [Expense.from_dict(t) for t in data.get('expenses', [])]
                    self.savings = [Saving.from_dict(s) for s in data.get('savings', [])]

                    # 处理分类数据
                    saved_categories = data.get('categories', {})
                    self.categories = {}

                    # 确保所有交易类型都有分类
                    for trans_type, default_list in default_categories.items():
                        if trans_type in saved_categories:
                            # 合并保存的分类和默认分类，去重
                            merged = list(set(saved_categories[trans_type] + default_list))
                            self.categories[trans_type] = merged
                        else:
                            self.categories[trans_type] = default_list.copy()

                    self.budgets = data.get('budgets', {})
                    self.saving_goals = data.get('saving_goals', {})

            else:
                # 如果文件不存在，使用默认分类
                self.categories = {k: v.copy() for k, v in default_categories.items()}

        except json.JSONDecodeError:
            logging.error("数据文件格式错误，将使用默认分类")
            self.categories = {k: v.copy() for k, v in default_categories.items()}
        except Exception as e:
            logging.error(f"加载数据失败: {str(e)}")
            if os.path.exists(self.BACKUP_FILE):
                try:
                    os.replace(self.BACKUP_FILE, self.DATA_FILE)
                    self.load_data()
                except Exception as e:
                    logging.error(f"恢复备份失败: {str(e)}")
                    self.categories = {k: v.copy() for k, v in default_categories.items()}
            else:
                self.categories = {k: v.copy() for k, v in default_categories.items()}
                raise

# =====================
# GUI界面层
# =====================
class FinanceApp:
    def __init__(self, root):
        self.root = root
        try:
            self.data = FinanceData()
            self.setup_ui()
            self.show_home_page()
        except Exception as e:
            error_msg = f"程序初始化失败:\n{str(e)}\n\n建议:\n1. 检查数据文件是否损坏\n2. 确保有文件写入权限"
            logging.critical(f"初始化失败: {str(e)}", exc_info=True)
            messagebox.showerror("初始化错误", error_msg)
            try:
                self.data = FinanceData()
                self.data.clear_all_data()
                messagebox.showinfo("恢复", "已尝试清除数据并重新初始化")
                self.setup_ui()
                self.show_home_page()
            except:
                self.root.destroy()

    def setup_ui(self):
        """初始化用户界面"""
        self.root.title("记账小助手 v3.6.1")
        self.root.geometry("1000x750")
        self.root.minsize(800, 600)

        # 配置样式
        self.root.style = ttk.Style()
        self.root.style.configure('Accent.TButton',
                                  foreground='white',
                                  background='#0078d7',
                                  font=('Arial', 10, 'bold'),
                                  padding=5)
        self.root.style.configure('Green.Horizontal.TProgressbar',
                                  background='green')
        self.root.style.configure('Red.Horizontal.TProgressbar',
                                  background='red')
        self.root.style.configure('Orange.TButton',
                                  foreground='white',
                                  background='#ff8c00',
                                  font=('Arial', 10, 'bold'),
                                  padding=5)

        # 主框架
        self.main_frame = ttk.Frame(self.root, padding="10")
        self.main_frame.pack(fill=BOTH, expand=True)

        # 状态栏
        self.setup_status_bar()

        # 主菜单
        self.setup_main_menu()

    def setup_status_bar(self):
        """设置状态栏"""
        status_frame = ttk.Frame(self.main_frame)
        status_frame.pack(fill=X, pady=5)

        # 可用余额
        self.balance_var = StringVar()
        ttk.Label(status_frame, text="可用余额:", font=('Arial', 12)).pack(side=LEFT)
        ttk.Label(status_frame, textvariable=self.balance_var,
                  font=('Arial', 12, 'bold')).pack(side=LEFT, padx=10)

        # 存款总额
        self.saving_var = StringVar()
        ttk.Label(status_frame, text="存款总额:", font=('Arial', 12)).pack(side=LEFT, padx=20)
        ttk.Label(status_frame, textvariable=self.saving_var,
                  font=('Arial', 12, 'bold'), foreground='blue').pack(side=LEFT)

        # 当前年月
        self.current_ym = datetime.now().strftime("%Y-%m")
        ttk.Label(status_frame, text=f"当前月份: {self.current_ym}",
                  font=('Arial', 10)).pack(side=RIGHT)

        self.update_balance()
        self.update_saving()

    def setup_main_menu(self):
        """设置主菜单"""
        menu_frame = ttk.Frame(self.main_frame)
        menu_frame.pack(fill=X, pady=10)

        buttons = [
            ("首页", self.show_home_page),
            ("收入", lambda: self.show_add_transaction("收入")),
            ("支出", lambda: self.show_add_transaction("支出")),
            ("存款", self.show_add_saving),
            ("取款", self.show_withdraw_saving),
            ("记录", self.show_transactions),
            ("分类", self.show_category_management),
            ("目标", self.show_saving_goals),
            ("报表", self.show_reports),
            ("预算", self.show_budget),
            ("清除数据", self.confirm_clear_data),
            ("退出", self.confirm_exit)
        ]

        for text, command in buttons:
            btn = ttk.Button(menu_frame, text=text, command=command)
            btn.pack(side=LEFT, padx=2)
            btn.config(width=8)

    def confirm_clear_data(self):
        """确认清除所有数据"""
        if messagebox.askyesno(
                "清除数据",
                "⚠️ 警告: 这将永久删除所有财务数据!\n包括收入、支出、存款记录以及预算和目标设置。\n\n确定要继续吗?",
                icon='warning'
        ):
            if messagebox.askyesno(
                    "再次确认",
                    "您真的要删除所有数据吗? 此操作不可撤销!",
                    icon='warning'
            ):
                try:
                    self.data.clear_all_data()
                    messagebox.showinfo("成功", "所有财务数据已清除")
                    self.update_balance()
                    self.update_saving()
                    self.show_home_page()
                except Exception as e:
                    messagebox.showerror("错误", f"清除数据失败: {str(e)}")
                    logging.error(f"清除数据失败: {str(e)}")

    def confirm_exit(self):
        """确认退出"""
        if messagebox.askyesno("退出", "确定要退出记账小助手吗？"):
            self.root.quit()

    def clear_content(self):
        """清除内容区域"""
        for widget in self.main_frame.winfo_children():
            if widget not in [self.main_frame.winfo_children()[0], self.main_frame.winfo_children()[1]]:
                widget.destroy()

    def show_home_page(self):
        """显示首页"""
        self.clear_content()

        notebook = ttk.Notebook(self.main_frame)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 财务概览
        overview_frame = ttk.Frame(notebook)
        notebook.add(overview_frame, text="财务概览")
        self.create_finance_overview(overview_frame)

        # 存款目标
        saving_frame = ttk.Frame(notebook)
        notebook.add(saving_frame, text="存款目标")
        self.create_saving_overview(saving_frame)

        # 预算状态
        budget_frame = ttk.Frame(notebook)
        notebook.add(budget_frame, text="预算状态")
        self.create_budget_overview(budget_frame)

    def create_finance_overview(self, parent):
        """创建财务概览"""
        analysis = self.data.analyze_finance('本月')
        savings_by_purpose = self.data.get_savings_by_purpose()

        # 财务汇总
        summary_frame = ttk.LabelFrame(parent, text="本月汇总", padding=10)
        summary_frame.pack(fill=X, padx=20, pady=10)

        ttk.Label(summary_frame, text=f"总收入: {analysis['总收入']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame, text=f"总支出: {analysis['总支出']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame,
                  text=f"净余额: {analysis['总收入'] - analysis['总支出']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame, text=f"本月存款: {analysis['总存款']:.2f} 元",
                  foreground='blue').pack(anchor=W)
        ttk.Label(summary_frame, text=f"本月取款: {analysis['总取款']:.2f} 元",
                  foreground='orange').pack(anchor=W)

        # 收支分类
        cols_frame = ttk.Frame(parent)
        cols_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 收入分类
        if analysis['分类收入']:
            income_frame = ttk.LabelFrame(cols_frame, text="收入分类", padding=10)
            income_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=5)

            for cat, amount in analysis['分类收入'].items():
                ttk.Label(income_frame, text=f"{cat}: {amount:.2f} 元").pack(anchor=W)

        # 支出分类
        if analysis['分类支出']:
            expense_frame = ttk.LabelFrame(cols_frame, text="支出分类", padding=10)
            expense_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=5)

            for cat, amount in analysis['分类支出'].items():
                ttk.Label(expense_frame, text=f"{cat}: {amount:.2f} 元").pack(anchor=W)

        # 存款分类
        if savings_by_purpose:
            saving_frame = ttk.LabelFrame(cols_frame, text="存款分类", padding=10)
            saving_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=5)

            for cat, amount in savings_by_purpose.items():
                color = 'blue' if amount >= 0 else 'orange'
                ttk.Label(saving_frame, text=f"{cat}: {amount:.2f} 元", foreground=color).pack(anchor=W)

    def create_saving_overview(self, parent):
        """创建存款目标概览"""
        savings_by_purpose = self.data.get_savings_by_purpose()

        # 主框架
        main_frame = ttk.Frame(parent)
        main_frame.pack(fill=BOTH, expand=True)

        # 左侧 - 存款目标进度
        left_frame = ttk.Frame(main_frame)
        left_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=5)

        # 右侧 - 按目的分类统计
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=LEFT, fill=BOTH, expand=True, padx=5)

        # 存款目标进度
        goal_frame = ttk.LabelFrame(left_frame, text="存款目标进度", padding=10)
        goal_frame.pack(fill=X, pady=5)

        saved, target = self.data.get_saving_progress(self.current_ym)

        if target > 0:
            progress = min(100, (saved / target) * 100)
            ttk.Label(goal_frame, text=f"目标: {target:.2f} 元").pack(anchor=W)
            ttk.Label(goal_frame, text=f"已存: {saved:.2f} 元").pack(anchor=W)

            # 进度条
            progress_bar = ttk.Progressbar(
                goal_frame,
                orient=HORIZONTAL,
                length=300,
                mode='determinate',
                value=progress,
                style="Green.Horizontal.TProgressbar" if progress >= 100 else "Red.Horizontal.TProgressbar"
            )
            progress_bar.pack(fill=X, pady=5)

            ttk.Label(goal_frame, text=f"进度: {progress:.1f}%").pack(anchor=W)

            if saved >= target:
                ttk.Label(goal_frame, text="🎉 已完成目标!", foreground='green').pack(anchor=W)
            else:
                remaining = target - saved
                ttk.Label(goal_frame, text=f"还需存款: {remaining:.2f} 元", foreground='red').pack(anchor=W)
        else:
            ttk.Label(goal_frame, text="未设置本月存款目标").pack(anchor=W)
            ttk.Button(goal_frame, text="设置目标", command=self.show_saving_goals).pack(pady=5)

        # 按目的分类统计
        if savings_by_purpose:
            purpose_frame = ttk.LabelFrame(right_frame, text="按目的分类统计", padding=10)
            purpose_frame.pack(fill=BOTH, expand=True, pady=5)

            for purpose, amount in savings_by_purpose.items():
                frame = ttk.Frame(purpose_frame)
                frame.pack(fill=X, pady=2)

                ttk.Label(frame, text=purpose, width=15).pack(side=LEFT)
                color = 'blue' if amount >= 0 else 'orange'
                ttk.Label(frame, text=f"{amount:.2f} 元", foreground=color).pack(side=LEFT)

                # 小进度条显示占比
                total_savings = self.data.get_total_savings()
                if total_savings > 0:
                    percent = (abs(amount) / total_savings) * 100
                    progress = ttk.Progressbar(
                        frame,
                        orient=HORIZONTAL,
                        length=150,
                        mode='determinate',
                        value=percent
                    )
                    progress.pack(side=LEFT, padx=5)
                    ttk.Label(frame, text=f"{percent:.1f}%").pack(side=LEFT)
        else:
            ttk.Label(right_frame, text="暂无存款记录").pack(pady=20)

    def create_budget_overview(self, parent):
        """创建预算概览"""
        budget_status = self.data.get_budget_status()

        if not budget_status:
            ttk.Label(parent, text="暂无预算设置").pack(pady=20)
            return

        for cat, status in budget_status.items():
            frame = ttk.LabelFrame(parent, text=cat, padding=10)
            frame.pack(fill=X, padx=20, pady=5)

            ttk.Label(frame, text=f"预算: {status['预算']:.2f} 元").pack(anchor=W)
            ttk.Label(frame, text=f"已支出: {status['已支出']:.2f} 元").pack(anchor=W)

            progress = ttk.Progressbar(frame, length=300,
                                       maximum=status['预算'],
                                       value=min(status['已支出'], status['预算']))
            progress.pack(fill=X, pady=5)

            if status['超支'] > 0:
                ttk.Label(frame, text=f"超支: {status['超支']:.2f} 元",
                          foreground='red').pack(anchor=W)
            else:
                ttk.Label(frame, text=f"剩余: {status['剩余']:.2f} 元",
                          foreground='green').pack(anchor=W)

    def show_add_saving(self):
        """添加存款记录"""
        self.clear_content()

        form_frame = ttk.Frame(self.main_frame, padding=20)
        form_frame.pack(fill=BOTH, expand=True)

        ttk.Label(form_frame, text="添加存款记录", font=('Arial', 14)).pack(pady=10)

        # 金额
        ttk.Label(form_frame, text="存款金额:").pack(anchor=W)
        self.saving_amount = DoubleVar()
        amount_entry = ttk.Entry(form_frame, textvariable=self.saving_amount)
        amount_entry.pack(fill=X, pady=5)
        amount_entry.focus_set()

        # 金额单位
        ttk.Label(form_frame, text="金额单位:").pack(anchor=W)
        self.saving_unit = StringVar(value=self.data.units[0])
        unit_frame = ttk.Frame(form_frame)
        unit_frame.pack(fill=X, pady=5)

        for unit in self.data.units:
            ttk.Radiobutton(
                unit_frame,
                text=unit,
                variable=self.saving_unit,
                value=unit
            ).pack(side=LEFT, padx=5)

        # 存款目的
        ttk.Label(form_frame, text="存款目的:").pack(anchor=W)
        self.saving_purpose = StringVar()

        if '存款' not in self.data.categories or not self.data.categories['存款']:
            self.data.categories['存款'] = ['一般存款', '紧急备用金', '教育基金', '旅游基金', '购房首付']

        purpose_combo = ttk.Combobox(
            form_frame,
            textvariable=self.saving_purpose,
            values=self.data.categories['存款'],
            state='readonly'
        )
        purpose_combo.pack(fill=X, pady=5)
        purpose_combo.current(0)

        # 可用余额提示
        balance = self.data.get_balance()
        balance_label = ttk.Label(
            form_frame,
            text=f"当前可用余额: {balance:.2f} 元",
            foreground='green' if balance > 0 else 'red'
        )
        balance_label.pack(anchor=W)

        # 备注
        ttk.Label(form_frame, text="备注:").pack(anchor=W)
        self.saving_note = StringVar()
        ttk.Entry(form_frame, textvariable=self.saving_note).pack(fill=X, pady=5)

        # 按钮
        button_frame = ttk.Frame(form_frame)
        button_frame.pack(pady=20)

        ttk.Button(
            button_frame,
            text="保存",
            command=self.save_saving,
            style='Accent.TButton'
        ).pack(side=LEFT, padx=10)

        ttk.Button(
            button_frame,
            text="取消",
            command=self.show_home_page
        ).pack(side=LEFT)

    def show_withdraw_saving(self):
        """添加取款记录"""
        self.clear_content()

        form_frame = ttk.Frame(self.main_frame, padding=20)
        form_frame.pack(fill=BOTH, expand=True)

        ttk.Label(form_frame, text="从存款取款", font=('Arial', 14)).pack(pady=10)

        # 金额
        ttk.Label(form_frame, text="取款金额:").pack(anchor=W)
        self.withdraw_amount = DoubleVar()
        amount_entry = ttk.Entry(form_frame, textvariable=self.withdraw_amount)
        amount_entry.pack(fill=X, pady=5)
        amount_entry.focus_set()

        # 金额单位
        ttk.Label(form_frame, text="金额单位:").pack(anchor=W)
        self.withdraw_unit = StringVar(value=self.data.units[0])
        unit_frame = ttk.Frame(form_frame)
        unit_frame.pack(fill=X, pady=5)

        for unit in self.data.units:
            ttk.Radiobutton(
                unit_frame,
                text=unit,
                variable=self.withdraw_unit,
                value=unit
            ).pack(side=LEFT, padx=5)

        # 存款目的
        ttk.Label(form_frame, text="从哪个存款目的取款:").pack(anchor=W)
        self.withdraw_purpose = StringVar()

        if '存款' not in self.data.categories or not self.data.categories['存款']:
            self.data.categories['存款'] = ['一般存款', '紧急备用金', '教育基金', '旅游基金', '购房首付']

        purpose_combo = ttk.Combobox(
            form_frame,
            textvariable=self.withdraw_purpose,
            values=self.data.categories['存款'],
            state='readonly'
        )
        purpose_combo.pack(fill=X, pady=5)
        purpose_combo.current(0)

        # 存款总额提示
        total_savings = self.data.get_total_savings()
        saving_label = ttk.Label(
            form_frame,
            text=f"当前存款总额: {total_savings:.2f} 元",
            foreground='blue' if total_savings > 0 else 'red'
        )
        saving_label.pack(anchor=W)

        # 备注
        ttk.Label(form_frame, text="备注:").pack(anchor=W)
        self.withdraw_note = StringVar()
        ttk.Entry(form_frame, textvariable=self.withdraw_note).pack(fill=X, pady=5)

        # 按钮
        button_frame = ttk.Frame(form_frame)
        button_frame.pack(pady=20)

        ttk.Button(
            button_frame,
            text="取款",
            command=self.save_withdraw,
            style='Orange.TButton'
        ).pack(side=LEFT, padx=10)

        ttk.Button(
            button_frame,
            text="取消",
            command=self.show_home_page
        ).pack(side=LEFT)

    def save_saving(self):
        """保存存款记录"""
        try:
            amount = self.saving_amount.get()
            purpose = self.saving_purpose.get()
            unit = self.saving_unit.get()

            if amount <= 0:
                messagebox.showerror("错误", "请输入有效的存款金额（必须大于0）")
                return

            if not purpose or purpose not in self.data.categories['存款']:
                messagebox.showerror("错误", "请选择有效的存款目的")
                return

            # 检查可用余额
            balance = self.data.get_balance()
            if amount > balance:
                if not messagebox.askyesno(
                        "确认",
                        f"存款金额 {amount:.2f} {unit} 超过当前可用余额 {balance:.2f} 元，确定要继续吗？"
                ):
                    return

            saving = Saving(
                amount=amount,
                purpose=purpose,
                note=self.saving_note.get(),
                unit=unit
            )

            self.data.add_saving(saving)
            self.update_balance()
            self.update_saving()
            messagebox.showinfo("成功", "存款记录已添加")
            self.show_home_page()

        except ValueError as e:
            messagebox.showerror("错误", str(e))
        except Exception as e:
            logging.error(f"保存存款记录失败: {str(e)}", exc_info=True)
            messagebox.showerror("错误", f"保存失败: {str(e)}")

    def save_withdraw(self):
        """保存取款记录"""
        try:
            amount = self.withdraw_amount.get()
            purpose = self.withdraw_purpose.get()
            unit = self.withdraw_unit.get()

            if amount <= 0:
                messagebox.showerror("错误", "请输入有效的取款金额（必须大于0）")
                return

            if not purpose or purpose not in self.data.categories['存款']:
                messagebox.showerror("错误", "请选择有效的存款目的")
                return

            # 检查存款总额
            total_savings = self.data.get_total_savings()
            if amount > total_savings:
                if not messagebox.askyesno(
                        "确认",
                        f"取款金额 {amount:.2f} {unit} 超过当前存款总额 {total_savings:.2f} 元，确定要继续吗？"
                ):
                    return

            saving = Saving(
                amount=amount,
                purpose=purpose,
                note=self.withdraw_note.get(),
                is_withdrawal=True,
                unit=unit
            )

            self.data.add_saving(saving)
            self.update_balance()
            self.update_saving()
            messagebox.showinfo("成功", "取款记录已添加")
            self.show_home_page()

        except ValueError as e:
            messagebox.showerror("错误", str(e))
        except Exception as e:
            logging.error(f"保存取款记录失败: {str(e)}", exc_info=True)
            messagebox.showerror("错误", f"保存失败: {str(e)}")

    def show_add_transaction(self, trans_type: str):
        """添加收入/支出记录"""
        self.clear_content()

        form_frame = ttk.Frame(self.main_frame, padding=20)
        form_frame.pack(fill=BOTH, expand=True)

        ttk.Label(form_frame, text=f"添加{trans_type}记录", font=('Arial', 14)).grid(
            row=0, column=0, columnspan=2, pady=10)

        # 分类
        ttk.Label(form_frame, text="分类:").grid(row=1, column=0, sticky=W, pady=5)
        self.trans_category = StringVar()
        category_combo = ttk.Combobox(
            form_frame,
            textvariable=self.trans_category,
            values=self.data.categories[trans_type],
            state='readonly'
        )
        category_combo.grid(row=1, column=1, sticky=EW, pady=5)

        # 金额
        ttk.Label(form_frame, text="金额:").grid(row=2, column=0, sticky=W, pady=5)
        self.trans_amount = DoubleVar()
        ttk.Entry(form_frame, textvariable=self.trans_amount).grid(row=2, column=1, sticky=EW, pady=5)

        # 金额单位
        ttk.Label(form_frame, text="金额单位:").grid(row=3, column=0, sticky=W, pady=5)
        self.trans_unit = StringVar(value=self.data.units[0])
        unit_frame = ttk.Frame(form_frame)
        unit_frame.grid(row=3, column=1, sticky=EW, pady=5)

        for unit in self.data.units:
            ttk.Radiobutton(
                unit_frame,
                text=unit,
                variable=self.trans_unit,
                value=unit
            ).pack(side=LEFT, padx=5)

        # 备注
        ttk.Label(form_frame, text="备注:").grid(row=4, column=0, sticky=W, pady=5)
        self.trans_note = StringVar()
        ttk.Entry(form_frame, textvariable=self.trans_note).grid(row=4, column=1, sticky=EW, pady=5)

        # 余额提示
        if trans_type == "支出":
            balance = self.data.get_balance()
            balance_label = ttk.Label(
                form_frame,
                text=f"当前可用余额: {balance:.2f} 元",
                foreground='green' if balance > 0 else 'red'
            )
            balance_label.grid(row=5, column=0, columnspan=2, sticky=W)

        # 按钮
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=6, column=0, columnspan=2, pady=20)

        ttk.Button(button_frame, text="保存",
                   command=lambda: self.save_transaction(trans_type)).pack(side=LEFT, padx=10)
        ttk.Button(button_frame, text="取消", command=self.show_home_page).pack(side=LEFT)

        form_frame.columnconfigure(1, weight=1)

    def save_transaction(self, trans_type: str):
        """保存收入/支出记录"""
        try:
            amount = self.trans_amount.get()
            if amount <= 0:
                messagebox.showerror("错误", "金额必须大于0")
                return

            category = self.trans_category.get()
            if not category:
                messagebox.showerror("错误", "请选择分类")
                return

            unit = self.trans_unit.get()

            if trans_type == "收入":
                transaction = Income(
                    amount=amount,
                    category=category,
                    note=self.trans_note.get(),
                    unit=unit
                )
                self.data.add_income(transaction)
            else:
                # 检查余额是否足够
                balance = self.data.get_balance()
                if amount > balance:
                    if not messagebox.askyesno(
                            "确认",
                            f"支出金额 {amount:.2f} {unit} 超过当前可用余额 {balance:.2f} 元，确定要继续吗？"
                    ):
                        return

                transaction = Expense(
                    amount=amount,
                    category=category,
                    note=self.trans_note.get(),
                    unit=unit
                )
                self.data.add_expense(transaction)

            self.update_balance()
            messagebox.showinfo("成功", f"{trans_type}记录已添加")
            self.show_home_page()

        except ValueError as e:
            messagebox.showerror("错误", str(e))
        except Exception as e:
            messagebox.showerror("错误", f"保存失败: {str(e)}")
            logging.error(f"保存{trans_type}记录失败: {str(e)}")

    def show_transactions(self):
        """显示所有交易记录"""
        self.clear_content()

        notebook = ttk.Notebook(self.main_frame)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 收入记录
        income_frame = ttk.Frame(notebook)
        notebook.add(income_frame, text="收入记录")
        self.create_transaction_table(
            income_frame,
            self.data.incomes,
            ["日期", "分类", "金额", "单位", "备注"]
        )

        # 支出记录
        expense_frame = ttk.Frame(notebook)
        notebook.add(expense_frame, text="支出记录")
        self.create_transaction_table(
            expense_frame,
            self.data.expenses,
            ["日期", "分类", "金额", "单位", "备注"]
        )

        # 存款记录
        saving_frame = ttk.Frame(notebook)
        notebook.add(saving_frame, text="存款记录")
        self.create_saving_table(
            saving_frame,
            self.data.savings,
            ["日期", "类型", "目的", "金额", "单位", "备注"]
        )

    def create_transaction_table(self, parent, transactions, columns):
        """创建交易记录表格"""
        if not transactions:
            ttk.Label(parent, text="暂无记录").pack(pady=20)
            return

        # 创建Treeview
        tree = ttk.Treeview(parent, columns=tuple(range(len(columns))), show="headings")

        # 设置列标题
        for i, col in enumerate(columns):
            tree.heading(i, text=col)
            tree.column(i, width=120, anchor='center')

        # 添加数据
        for t in transactions:
            tree.insert("", END, values=(
                t.date,
                t.category,
                f"{t.amount:.2f}",
                t.unit,
                t.note
            ))

        # 添加滚动条
        scrollbar = ttk.Scrollbar(parent, orient=VERTICAL, command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        tree.pack(fill=BOTH, expand=True)

    def create_saving_table(self, parent, savings, columns):
        """创建存款记录表格"""
        if not savings:
            ttk.Label(parent, text="暂无记录").pack(pady=20)
            return

        # 创建Treeview
        tree = ttk.Treeview(parent, columns=tuple(range(len(columns))), show="headings")

        # 设置列标题
        for i, col in enumerate(columns):
            tree.heading(i, text=col)
            tree.column(i, width=120, anchor='center')

        # 添加数据
        for s in savings:
            color = 'orange' if s.is_withdrawal else 'blue'
            tree.insert("", END,
                        values=(
                            s.date,
                            s.trans_type,
                            s.purpose,
                            f"{s.amount:.2f}",
                            s.unit,
                            s.note
                        ),
                        tags=(color,))
            tree.tag_configure(color, foreground=color)

        # 添加滚动条
        scrollbar = ttk.Scrollbar(parent, orient=VERTICAL, command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        tree.pack(fill=BOTH, expand=True)

    def show_category_management(self):
        """分类管理界面"""
        self.clear_content()

        notebook = ttk.Notebook(self.main_frame)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 收入分类管理
        income_frame = ttk.Frame(notebook)
        notebook.add(income_frame, text="收入分类")
        self.create_category_management(income_frame, '收入')

        # 支出分类管理
        expense_frame = ttk.Frame(notebook)
        notebook.add(expense_frame, text="支出分类")
        self.create_category_management(expense_frame, '支出')

        # 存款分类管理
        saving_frame = ttk.Frame(notebook)
        notebook.add(saving_frame, text="存款分类")
        self.create_category_management(saving_frame, '存款')

    def create_category_management(self, parent, trans_type):
        """创建分类管理界面"""
        # 确保分类字典中存在当前类型
        if trans_type not in self.data.categories:
            self.data.categories[trans_type] = []

        # 现有分类列表
        list_frame = ttk.LabelFrame(parent, text=f"现有{trans_type}分类", padding=10)
        list_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 使用Treeview显示分类
        tree = ttk.Treeview(list_frame, columns=("category",), show="headings")
        tree.heading("category", text="分类名称")
        tree.column("category", width=200, anchor='w')

        # 填充分类数据
        for category in self.data.categories.get(trans_type, []):
            tree.insert("", END, values=(category,))

        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=VERTICAL, command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        tree.pack(fill=BOTH, expand=True, pady=5)

        # 添加新分类表单
        form_frame = ttk.Frame(parent)
        form_frame.pack(fill=X, padx=10, pady=(0, 10))

        ttk.Label(form_frame, text="新分类名称:").pack(side=LEFT, padx=(0, 5))

        new_category_var = StringVar()
        entry = ttk.Entry(form_frame, textvariable=new_category_var)
        entry.pack(side=LEFT, expand=True, fill=X, padx=5)
        entry.bind("<Return>", lambda e: self._add_category(tree, trans_type, new_category_var))

        # 使用更明显的按钮样式
        btn_style = 'Accent.TButton' if trans_type == '存款' else None

        # 重置按钮
        ttk.Button(
            form_frame,
            text="重置默认",
            command=self.reset_categories,
            style=btn_style
        ).pack(side=LEFT, padx=5)

        # 添加按钮
        ttk.Button(
            form_frame,
            text="添加分类",
            command=lambda: self._add_category(tree, trans_type, new_category_var),
            style=btn_style
        ).pack(side=LEFT, padx=5)

        # 删除按钮
        ttk.Button(
            form_frame,
            text="删除选中",
            command=lambda: self._remove_category(tree, trans_type),
            style=btn_style
        ).pack(side=LEFT, padx=5)

        # 存款分类特殊说明
        if trans_type == '存款':
            ttk.Label(
                parent,
                text="提示: 存款分类用于区分不同类型的存款目的",
                foreground='gray'
            ).pack(anchor=W, padx=10, pady=(0, 5))

    def _add_category(self, tree, trans_type, new_category_var):
        """添加分类的内部方法"""
        category = new_category_var.get().strip()
        if category:
            if self.data.add_category(trans_type, category):
                tree.insert("", END, values=(category,))
                new_category_var.set("")
                messagebox.showinfo("成功", f"已添加分类: {category}")
            else:
                messagebox.showerror("错误", "分类已存在或无效")

    def _remove_category(self, tree, trans_type):
        """删除分类的内部方法"""
        selected = tree.selection()
        if selected:
            category = tree.item(selected[0])['values'][0]
            if self.data.remove_category(trans_type, category):
                tree.delete(selected[0])
                messagebox.showinfo("成功", f"已删除分类: {category}")
            else:
                messagebox.showerror("错误", "删除分类失败")

    def reset_categories(self):
        """重置分类为默认值"""
        if messagebox.askyesno("重置分类", "确定要重置所有分类为默认值吗？"):
            self.data.categories = {
                '收入': ['工资', '奖金', '投资', '其他收入'],
                '支出': ['餐饮', '购物', '住房', '交通', '娱乐', '医疗', '教育'],
                '存款': ['一般存款', '紧急备用金', '教育基金', '旅游基金', '购房首付']
            }
            self.data.save_data()
            messagebox.showinfo("成功", "分类已重置为默认值")
            self.show_category_management()

    def show_saving_goals(self):
        """存款目标管理界面"""
        self.clear_content()

        goal_frame = ttk.Frame(self.main_frame, padding=20)
        goal_frame.pack(fill=BOTH, expand=True)

        ttk.Label(goal_frame, text="月度存款目标", font=('Arial', 14)).pack(pady=10)

        # 当前月份
        current_goal = self.data.saving_goals.get(self.current_ym, 0)

        # 设置目标表单
        form_frame = ttk.LabelFrame(goal_frame, text="设置本月目标", padding=10)
        form_frame.pack(fill=X, pady=10)

        ttk.Label(form_frame, text=f"目标月份: {self.current_ym}").pack(anchor=W)

        ttk.Label(form_frame, text="目标金额:").pack(anchor=W)
        goal_amount = DoubleVar(value=current_goal)
        ttk.Entry(form_frame, textvariable=goal_amount).pack(fill=X, pady=5)

        def save_goal():
            amount = goal_amount.get()
            if amount > 0:
                self.data.set_saving_goal(self.current_ym, amount)
                messagebox.showinfo("成功", f"已设置{self.current_ym}存款目标: {amount:.2f}元")
                self.show_home_page()
            else:
                messagebox.showerror("错误", "目标金额必须大于0")

        ttk.Button(form_frame, text="保存目标", command=save_goal).pack(pady=10)

        # 历史目标
        if len(self.data.saving_goals) > 1:
            history_frame = ttk.LabelFrame(goal_frame, text="历史目标", padding=10)
            history_frame.pack(fill=BOTH, expand=True, pady=10)

            tree = ttk.Treeview(history_frame, columns=("month", "goal"), show="headings")
            tree.heading("month", text="月份")
            tree.heading("goal", text="目标金额")
            tree.column("month", width=150)
            tree.column("goal", width=150)

            for month, goal in sorted(self.data.saving_goals.items(), reverse=True):
                if month != self.current_ym:
                    tree.insert("", END, values=(month, f"{goal:.2f}"))

            scrollbar = ttk.Scrollbar(history_frame, orient=VERTICAL, command=tree.yview)
            tree.configure(yscroll=scrollbar.set)
            scrollbar.pack(side=RIGHT, fill=Y)
            tree.pack(fill=BOTH, expand=True)

    def show_reports(self):
        """显示报表"""
        self.clear_content()

        notebook = ttk.Notebook(self.main_frame)
        notebook.pack(fill=BOTH, expand=True, padx=10, pady=10)

        # 月度报表
        monthly_frame = ttk.Frame(notebook)
        notebook.add(monthly_frame, text="月度报表")
        self.create_monthly_report(monthly_frame)

        # 分类报表
        category_frame = ttk.Frame(notebook)
        notebook.add(category_frame, text="分类报表")
        self.create_category_report(category_frame)

        # 图表报表
        chart_frame = ttk.Frame(notebook)
        notebook.add(chart_frame, text="图表分析")
        self.create_chart_report(chart_frame)

    def create_monthly_report(self, parent):
        """创建月度报表"""
        analysis = self.data.analyze_finance('本月')

        ttk.Label(parent, text="本月收支报表", font=('Arial', 14)).pack(pady=10)

        # 汇总信息
        summary_frame = ttk.LabelFrame(parent, text="汇总", padding=10)
        summary_frame.pack(fill=X, padx=20, pady=10)

        ttk.Label(summary_frame, text=f"总收入: {analysis['总收入']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame, text=f"总支出: {analysis['总支出']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame, text=f"净余额: {analysis['总收入'] - analysis['总支出']:.2f} 元").pack(anchor=W)
        ttk.Label(summary_frame, text=f"本月存款: {analysis['总存款']:.2f} 元",
                  foreground='blue').pack(anchor=W)
        ttk.Label(summary_frame, text=f"本月取款: {analysis['总取款']:.2f} 元",
                  foreground='orange').pack(anchor=W)

        # 支出分类
        if analysis['分类支出']:
            expense_frame = ttk.LabelFrame(parent, text="支出分类", padding=10)
            expense_frame.pack(fill=X, padx=20, pady=10)

            for cat, amount in analysis['分类支出'].items():
                frame = ttk.Frame(expense_frame)
                frame.pack(fill=X, pady=2)

                ttk.Label(frame, text=cat, width=15).pack(side=LEFT)
                ttk.Label(frame, text=f"{amount:.2f} 元").pack(side=LEFT)

    def create_category_report(self, parent):
        """创建分类报表"""
        notebook = ttk.Notebook(parent)
        notebook.pack(fill=BOTH, expand=True)

        # 收入分类
        income_frame = ttk.Frame(notebook)
        notebook.add(income_frame, text="收入分类")
        self.create_income_report(income_frame)

        # 支出分类
        expense_frame = ttk.Frame(notebook)
        notebook.add(expense_frame, text="支出分类")
        self.create_expense_report(expense_frame)

        # 存款分类
        saving_frame = ttk.Frame(notebook)
        notebook.add(saving_frame, text="存款分类")
        self.create_saving_report(saving_frame)

    def create_income_report(self, parent):
        """创建收入分类报表"""
        analysis = self.data.analyze_finance('全部')

        if not analysis['分类收入']:
            ttk.Label(parent, text="暂无收入记录").pack(pady=20)
            return

        tree = ttk.Treeview(parent, columns=("category", "amount"), show="headings")
        tree.heading("category", text="分类")
        tree.heading("amount", text="金额")
        tree.column("category", width=150)
        tree.column("amount", width=150)

        for cat, amount in analysis['分类收入'].items():
            tree.insert("", END, values=(cat, f"{amount:.2f} 元"))

        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)

    def create_expense_report(self, parent):
        """创建支出分类报表"""
        analysis = self.data.analyze_finance('全部')

        if not analysis['分类支出']:
            ttk.Label(parent, text="暂无支出记录").pack(pady=20)
            return

        tree = ttk.Treeview(parent, columns=("category", "amount"), show="headings")
        tree.heading("category", text="分类")
        tree.heading("amount", text="金额")
        tree.column("category", width=150)
        tree.column("amount", width=150)

        for cat, amount in analysis['分类支出'].items():
            tree.insert("", END, values=(cat, f"{amount:.2f} 元"))

        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)

    def create_saving_report(self, parent):
        """创建存款分类报表"""
        savings_by_purpose = self.data.get_savings_by_purpose()

        if not savings_by_purpose:
            ttk.Label(parent, text="暂无存款记录").pack(pady=20)
            return

        tree = ttk.Treeview(parent, columns=("purpose", "amount"), show="headings")
        tree.heading("purpose", text="存款目的")
        tree.heading("amount", text="金额")
        tree.column("purpose", width=150)
        tree.column("amount", width=150)

        for purpose, amount in savings_by_purpose.items():
            color = 'orange' if amount < 0 else 'blue'
            tree.insert("", END, values=(purpose, f"{amount:.2f} 元"), tags=(color,))
            tree.tag_configure(color, foreground=color)

        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)

    def create_chart_report(self, parent):
        """创建图表报表"""
        analysis = self.data.analyze_finance('本月')

        if not analysis['分类支出']:
            ttk.Label(parent, text="暂无支出数据可展示").pack(pady=20)
            return

        # 创建支出饼图
        fig, ax = plt.subplots(figsize=(6, 4), dpi=100)
        ax.pie(
            analysis['分类支出'].values(),
            labels=analysis['分类支出'].keys(),
            autopct='%1.1f%%',
            startangle=90
        )
        ax.set_title('本月支出分类占比')

        # 将图表嵌入到Tkinter窗口
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=BOTH, expand=True)

    def show_budget(self):
        """显示预算管理"""
        self.clear_content()

        budget_frame = ttk.Frame(self.main_frame, padding=20)
        budget_frame.pack(fill=BOTH, expand=True)

        ttk.Label(budget_frame, text="预算管理", font=('Arial', 14)).pack(pady=10)

        # 预算设置表单
        form_frame = ttk.LabelFrame(budget_frame, text="设置预算", padding=10)
        form_frame.pack(fill=X, pady=10)

        ttk.Label(form_frame, text="支出分类:").grid(row=0, column=0, sticky=W, pady=5)
        self.budget_category = StringVar()
        category_combo = ttk.Combobox(form_frame, textvariable=self.budget_category,
                                      values=self.data.categories['支出'], state='readonly')
        category_combo.grid(row=0, column=1, sticky=EW, pady=5)

        ttk.Label(form_frame, text="预算金额:").grid(row=1, column=0, sticky=W, pady=5)
        self.budget_amount = DoubleVar()
        ttk.Entry(form_frame, textvariable=self.budget_amount).grid(row=1, column=1, sticky=EW, pady=5)

        ttk.Button(form_frame, text="设置预算", command=self.set_budget).grid(row=2, column=0, columnspan=2, pady=10)

        # 预算状态
        status_frame = ttk.LabelFrame(budget_frame, text="预算状态", padding=10)
        status_frame.pack(fill=BOTH, expand=True, pady=10)

        self.budget_tree = ttk.Treeview(
            status_frame,
            columns=("category", "budget", "spent", "remaining", "over"),
            show="headings"
        )

        # 设置列
        self.budget_tree.heading("category", text="分类")
        self.budget_tree.heading("budget", text="预算")
        self.budget_tree.heading("spent", text="已支出")
        self.budget_tree.heading("remaining", text="剩余")
        self.budget_tree.heading("over", text="超支")

        self.budget_tree.column("category", width=120)
        self.budget_tree.column("budget", width=100)
        self.budget_tree.column("spent", width=100)
        self.budget_tree.column("remaining", width=100)
        self.budget_tree.column("over", width=100)

        # 添加滚动条
        scrollbar = ttk.Scrollbar(status_frame, orient=VERTICAL, command=self.budget_tree.yview)
        self.budget_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=RIGHT, fill=Y)
        self.budget_tree.pack(fill=BOTH, expand=True)

        # 填充预算数据
        self.update_budget_list()

    def set_budget(self):
        """设置预算"""
        try:
            category = self.budget_category.get()
            amount = self.budget_amount.get()

            if not category:
                messagebox.showerror("错误", "请选择分类")
                return

            if amount <= 0:
                messagebox.showerror("错误", "预算金额必须大于0")
                return

            self.data.set_budget(category, amount)
            messagebox.showinfo("成功", f"{category}预算已设置为{amount:.2f}元")
            self.update_budget_list()

        except ValueError:
            messagebox.showerror("错误", "请输入有效的金额")
        except Exception as e:
            messagebox.showerror("错误", f"设置预算失败: {str(e)}")
            logging.error(f"设置预算失败: {str(e)}")

    def update_budget_list(self):
        """更新预算列表"""
        for item in self.budget_tree.get_children():
            self.budget_tree.delete(item)

        budget_status = self.data.get_budget_status()
        for cat, status in budget_status.items():
            self.budget_tree.insert("", END, values=(
                cat,
                f"{status['预算']:.2f}",
                f"{status['已支出']:.2f}",
                f"{status['剩余']:.2f}",
                f"{status['超支']:.2f}" if status['超支'] > 0 else ""
            ))

    def update_balance(self):
        """更新可用余额显示"""
        self.balance_var.set(f"{self.data.get_balance():.2f} 元")

    def update_saving(self):
        """更新存款总额显示"""
        self.saving_var.set(f"{self.data.get_total_savings():.2f} 元")

    def validate_number_input(self, input_str: str) -> bool:
        """验证数字输入是否合法"""
        try:
            float(input_str)
            return True
        except ValueError:
            return False

if __name__ == "__main__":
    try:
        root = Tk()
        app = FinanceApp(root)
        root.mainloop()
    except Exception as e:
        logging.critical(f"应用程序崩溃: {str(e)}")
        messagebox.showerror("致命错误", f"应用程序遇到致命错误:\n{str(e)}\n请检查日志文件获取更多信息。")
