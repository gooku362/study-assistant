from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import webbrowser
import json
from datetime import date, datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

from .ai_client import AITutor
from .config import AppConfig, AIEngineConfig
from .database import StudyDatabase
from .documents import DocumentService, safe_name
from .html_cards import write_question_card_html
from .p2p import P2PService
from .paths import data_dir, notes_dir, resource_path
from .prompts import AIPrompts
from .scheduler import ReviewSettings
from .tasks import BackgroundRunner


PUBLIC_UI_TEXT = {
    "\u8003\u7814\u5927\u8111\u4e2d\u63a7\u53f0": "StudyAssistant",
    "\u8003\u7814\u5927\u8111\u4e2d\u63a7\u53f0 - \u4fdd\u7559\u529f\u80fd\u4f18\u5316\u7248": "StudyAssistant - Public Review Build",
    "\u667a\u80fd\u6392\u73ed \u00b7 \u540e\u53f0AI \u00b7 \u6587\u6863\u7f13\u5b58 \u00b7 \u53ef\u6253\u5305": "Adaptive Scheduling · AI Tools · Document Cache · Packaged App",
    "AI \u8bbe\u7f6e": "AI Settings",
    "\u6253\u5f00\u6570\u636e\u76ee\u5f55": "Open Data Folder",
    "\u5c31\u7eea": "Ready",
    "\u672a\u8bbe\u7f6e\u8003\u8bd5\u65e5\u671f": "Exam Date Not Set",
    "\u4eca\u5929\u8003\u8bd5": "Exam Today",
    "\u8003\u8bd5\u5df2\u8fc7": "Exam Date Passed",
    "\u5f55\u5165": "Input",
    "\u270d\ufe0f \u5f55\u5165": "Input",
    "\u590d\u4e60": "Review",
    "\U0001f9e0 \u590d\u4e60": "Review",
    "\u5e93\u7ba1\u7406": "Library",
    "\U0001f4da \u5e93\u7ba1\u7406": "Library",
    "\u9898\u5e93": "Question Bank",
    "\U0001f9e9 \u9898\u5e93": "Question Bank",
    "\u8ba1\u5212": "Plan",
    "\U0001f4c5 \u8ba1\u5212": "Plan",
    "\u7814\u53cb\u4e92\u8054": "Peer Network",
    "\U0001f310 \u7814\u53cb\u4e92\u8054": "Peer Network",
    "\u5f55\u5165\u89c4\u5219\uff1a[\u77e5\u8bc6\u70b9\u540d\u79f0] [\u7a7a\u683c] [\u5fc3\u5f97\u4f53\u4f1a] [\u7a7a\u683c] [\u719f\u7ec3\u5ea61-6]\u3002\u6bcf\u884c\u4e00\u6761\uff0c\u4fdd\u5b58\u540e\u81ea\u52a8\u521b\u5efa Word \u7b14\u8bb0\u3002": "Input format: [Knowledge Point] [space] [Reflection] [space] [Mastery 1-6]. One item per line. Word notes are created automatically.",
    "\u672c\u6279\u6b21\u5206\u7c7b": "Batch Category",
    "\u5b58\u5165\u8bb0\u5fc6\u5e93\u5e76\u5efa\u7acb Word \u7b14\u8bb0": "Save Knowledge Points and Create Word Notes",
    "\u6b63\u5728\u52a0\u8f7d\u4eca\u65e5\u590d\u4e60\u961f\u5217...": "Loading today's review queue...",
    "\u6253\u5f00 Word \u7b14\u8bb0": "Open Word Note",
    "AI \u6839\u636e\u7b14\u8bb0\u51fa\u9898": "Generate Question from Note",
    "\u4eca\u65e5\u590d\u4e60\u961f\u5217\uff08\u53ef\u624b\u52a8\u9009\u62e9\uff09": "Today's Review Queue (Selectable)",
    "\u77e5\u8bc6\u70b9": "Knowledge Point",
    "\u5206": "Score",
    "\u5b89\u6392\u539f\u56e0": "Scheduling Reason",
    "\u5206\u949f": "Min",
    "\u5f00\u59cb/\u91cd\u8f7d\u4eca\u65e5\u590d\u4e60": "Start / Reload Today's Review",
    "\u5237\u65b0": "Refresh",
    "\u62c6\u5206": "Split",
    "\u5408\u5e76": "Merge",
    "\u6253\u5f00\u539f\u7b14\u8bb0": "Open Note",
    "\u7f16\u8f91": "Edit",
    "\u5220\u9664": "Delete",
    "\u6d4f\u89c8\u6240\u6709\u7b14\u8bb0\u6587\u4ef6\u5939": "Open Notes Folder",
    "\u7b5b\u9009": "Filter",
    "\u6279\u91cf\u5f52\u7c7b": "Batch Tag",
    "\u641c\u7d22": "Search",
    "AI \u8d4b\u80fd\u77e9\u9635": "AI Suite",
    "\u5f15\u64ce": "Engine",
    "AI\u8f85\u5bfc": "AI Tutor",
    "\u591a\u77e5\u8bc6\u70b9\u67e5\u6f0f": "Gap Analysis",
    "\u5bfc\u5165\u9898\u76ee(Word)": "Import Problems (Word)",
    "\u589e\u91cf\u89e3\u9898": "Incremental Solver",
    "\u5206\u7c7b": "Category",
    "\u5fc3\u5f97": "Reflection",
    "\u5b66\u4e60\u65e5\u671f": "Learned Date",
    "\u4e0b\u6b21\u590d\u4e60": "Next Review",
    "\u719f\u7ec3\u5ea6": "Mastery",
    "\u91cd\u8981\u5ea6": "Importance",
    "\u5bfc\u5165 JSON": "Import JSON",
    "\u67e5\u770b\u539f\u9898": "View Source",
    "\u751f\u6210\u6539\u7f16\u9898": "Generate Variant",
    "\u9898\u76ee\u753b\u50cf": "Question Profile",
    "\u505a\u5bf9": "Correct",
    "\u505a\u9519": "Wrong",
    "\u505a\u4e0d\u51fa": "Stuck",
    "\u597d\u9898": "Good Question",
    "\u5e9f\u9898/\u592a\u504f": "Bad / Too Obscure",
    "\u5b66\u79d1": "Subject",
    "\u5b66\u6821": "School",
    "\u6982\u5ff5": "Concept",
    "\u6765\u6e90": "Source",
    "\u771f\u9898\u4fdd\u62a4": "Protect Real Exams",
    "\u51fa\u9898\u5f15\u64ce": "Generation Engine",
    "\u51fa\u9898\u98ce\u683c": "Question Style",
    "\u56fa\u5b9a\u5b66\u6821\u98ce\u683c\u65f6\uff0c\u53ea\u8bfb\u53d6\u8be5\u5b66\u6821\u9898\u5e93\u91cc\u7684 style_features\uff0c\u4e0d\u628a\u5b66\u6821\u540d\u53d1\u7ed9 AI\u3002": "When a school style is fixed, only style_features from that source are used; the school name is not sent to AI.",
    "AI \u5173\u7cfb\u56fe\u4e0e\u4e00\u952e\u8bad\u7ec3": "AI Relation Graph and Training",
    "\u4e3a\u5f53\u524d\u8003\u70b9\u5efa\u7acb/\u5237\u65b0\u5173\u7cfb\u56fe": "Build / Refresh Relation Graph",
    "\u67e5\u770b\u5173\u7cfb/\u6807\u7b7e\u5e93": "View Relations / Tags",
    "\u521d\u59cb\u5316\u5408\u6cd5\u6807\u7b7e\u6c60": "Initialize Legal Tag Pool",
    "\u624b\u52a8\u7ec4\u5408\u51fa\u9898": "Manual Combination",
    "\u63d2\u5165\u65b0\u8003\u70b9\u5230\u5173\u7cfb\u56fe": "Insert New Concept",
    "\u540c\u6b65\u65b0\u8003\u70b9\u5230\u672c\u5b66\u79d1": "Sync New Concept to Subject",
    "\u540c\u6b65\u672c\u5b66\u79d1\u7f3a\u53e3": "Sync Subject Gaps",
    "\u5f3a\u76f8\u5173\u51fa\u9898 2 \u9053": "Strong Pair: 2 Questions",
    "\u5f31\u76f8\u5173\u51fa\u9898 2 \u9053": "Weak Pair: 2 Questions",
    "\u667a\u80fd\u6df7\u5408 4 \u9053": "Smart Mix: 4 Questions",
    "\u51fa\u9898\u524d\u4f1a\u4f18\u5148\u4f7f\u7528\u672c\u5730\u5173\u7cfb\u5e93\uff0c\u5fc5\u8981\u65f6\u518d\u8c03\u7528 Planner\u3002": "Generation first uses the local relation graph; the AI Planner is called only when needed.",
    "\u9898\u578b": "Type",
    "\u96be\u5ea6": "Difficulty",
    "\u4ef7\u503c": "Value",
    "\u9898\u5e72\u9884\u89c8": "Preview",
    "\u590d\u4e60\u65e5\u5386": "Review Calendar",
    "\u65e5\u671f": "Date",
    "\u4efb\u52a1\u6570": "Tasks",
    "\u9009\u62e9\u65e5\u671f": "Select a Date",
    "\u667a\u80fd\u590d\u4e60\u8bbe\u7f6e": "Smart Review Settings",
    "\u79d1\u76ee\u6743\u91cd": "Subject Weights",
    "\u4eca\u65e5\u667a\u80fd\u6e05\u5355": "Today's Smart List",
    "\u590d\u4e60\u8db3\u8ff9": "Review History",
    "4\u5929\u62a5\u544a": "4-Day Report",
    "\u8bf7\u5047/\u4f11\u606f": "Leave / Rest",
    "\u5bfc\u5165\u77e5\u8bc6\u70b9": "Import Knowledge Points",
    "\u590d\u4e60\u5217\u8868": "Review List",
    "\u5df2\u590d\u4e60": "Reviewed",
    "\u4f7f\u7528\u6d41\u7a0b\uff1a\u53cc\u65b9\u5f00\u542f Tailscale\uff0c\u4ea4\u6362 100.x.x.x \u5730\u5740\uff0c\u7136\u540e\u5f00\u542f\u5171\u4eab\u5e76\u8fde\u63a5\u3002": "Workflow: both users enable Tailscale, exchange Tailscale addresses, start sharing, and connect.",
    "\u4e0b\u8f7d Tailscale": "Download Tailscale",
    "\u901a\u8baf\u5f55": "Contacts",
    "+ \u597d\u53cb": "+ Peer",
    "- \u5220\u9664": "- Delete",
    "\u5907\u6ce8": "Note",
    "\u6697\u53f7(IP)": "Tailscale Address",
    "\u6211\u7684\u5171\u4eab": "My Sharing",
    "\u25cf \u672a\u5171\u4eab": "● Not Sharing",
    "\u5f00\u542f\u5171\u4eab": "Start Sharing",
    "\u6211\u7684\u6697\u53f7": "My Address",
    "\u6f5c\u5165\u597d\u53cb\u5e93": "Connect to Peer",
    "\u8fde\u63a5": "Connect",
    "\u540c\u6b65\u9009\u4e2d\u7b14\u8bb0": "Sync Selected Notes",
    "\u6a21\u578b\u5217\u8868": "Model List",
    "\u65b0\u589e": "Add",
    "\u5f15\u64ce\u914d\u7f6e": "Engine Configuration",
    "\u663e\u793a\u540d\u79f0": "Display Name",
    "\u6a21\u578b\u540d": "Model Name",
    "API Key\uff08\u4fdd\u5b58\u5728\u672c\u673a config.json\uff1b\u4e5f\u53ef\u7528\u73af\u5883\u53d8\u91cf\u8986\u76d6\uff09": "API Key (stored locally in config.json; environment variables can override it)",
    "\u8fd9\u4e2a\u6a21\u578b\u652f\u6301\u56fe\u7247/\u89c6\u89c9\u89e3\u6790": "This model supports image / vision input",
    "\u8bbe\u4e3a\u5f53\u524d\u9ed8\u8ba4\u6587\u672c\u6a21\u578b": "Set as default text model",
    "\u8bbe\u4e3a Word \u56fe\u7247\u89e3\u6790\u6a21\u578b": "Set as Word image parser",
    "\u4fdd\u5b58": "Save",
    "\u5173\u95ed": "Close",
    "\u8003\u8bd5\u5012\u8ba1\u65f6\u4e0e\u6bcf\u65e5\u9884\u7b97": "Exam Countdown and Daily Budget",
    "\u8003\u8bd5\u65e5\u671f\uff08YYYY-MM-DD\uff0c\u7559\u7a7a\u5219\u4e0d\u542f\u7528\u5012\u8ba1\u65f6\uff09": "Exam Date (YYYY-MM-DD; leave empty to disable countdown)",
    "\u6bcf\u65e5\u590d\u4e60\u65f6\u95f4\u4e0a\u9650\uff08\u5206\u949f\uff09": "Daily Review Time Limit (minutes)",
    "\u6bcf\u65e5\u6700\u591a\u77e5\u8bc6\u70b9\u6761\u6570": "Daily Knowledge Point Limit",
    "\u5141\u8bb8\u63d0\u524d\u590d\u4e60\u672a\u6765\u51e0\u5929": "Preview Future Due Items (days)",
    "\u8fc7\u8f7d\u4fdd\u62a4\u6bd4\u4f8b%": "Overload Protection Ratio (%)",
    "\u79ef\u538b\u6062\u590d\u6bd4\u4f8b%": "Backlog Recovery Ratio (%)",
    "\u540c\u79d1\u76ee\u4e0a\u9650\u6bd4\u4f8b%": "Same-Subject Cap Ratio (%)",
    "\u9ed8\u8ba4\u91cd\u8981\u5ea61-5": "Default Importance (1-5)",
    "\u79d1\u76ee/\u5206\u7c7b\u6743\u91cd": "Subject / Category Weights",
}


def public_ui_text(value: str) -> str:
    if not isinstance(value, str):
        return value
    stripped_for_score = value.strip()
    if len(stripped_for_score) >= 2 and stripped_for_score.endswith("\u5206") and stripped_for_score[:-1].isdigit():
        return stripped_for_score[:-1]
    direct = PUBLIC_UI_TEXT.get(value)
    if direct is not None:
        return direct
    stripped = value.strip()
    translated = PUBLIC_UI_TEXT.get(stripped)
    if translated is None:
        return value
    prefix = value[: len(value) - len(value.lstrip())]
    suffix = value[len(value.rstrip()) :]
    return f"{prefix}{translated}{suffix}"


def apply_public_english_ui(root: tk.Misc) -> None:
    def walk(widget: tk.Misc) -> None:
        try:
            current = widget.cget("text")
            translated = public_ui_text(current)
            if translated != current:
                widget.configure(text=translated)
        except tk.TclError:
            pass
        if isinstance(widget, ttk.Notebook):
            for i in range(widget.index("end")):
                current = widget.tab(i, "text")
                translated = public_ui_text(current)
                if translated != current:
                    widget.tab(i, text=translated)
        if isinstance(widget, ttk.Treeview):
            for col in widget["columns"]:
                current = widget.heading(col, "text")
                translated = public_ui_text(current)
                if translated != current:
                    widget.heading(col, text=translated)
        for child in widget.winfo_children():
            walk(child)

    walk(root)


def open_file(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class StudyApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("考研大脑中控台 - 保留功能优化版")
        self.geometry("1320x860")
        self.minsize(1180, 760)
        self._set_app_icon()

        self.config_store = AppConfig()
        self.db = StudyDatabase()
        self.ai_tutor = AITutor(self.config_store)
        self.notes_root = notes_dir()
        self.docs = DocumentService(self.db, self.ai_tutor, self.notes_root)
        self.p2p = P2PService(self.db, self.notes_root, self.config_store.p2p_port)
        self.runner = BackgroundRunner(self)
        self.tasks = []
        self.idx = -1
        self.remote_records = []
        self.review_plan_meta = {}

        self._setup_style()
        self._build_shell()
        self.create_input_tab()
        self.create_review_tab()
        self.create_manager_tab()
        self.create_question_bank_tab()
        self.create_schedule_tab()
        self.create_network_tab()
        self.title("StudyAssistant - Public Review Build")
        apply_public_english_ui(self)
        self.set_status("Ready. Data directory: " + str(data_dir()))
        self.after(250, self.load_review_queue)

    def _set_app_icon(self) -> None:
        icon_path = resource_path("assets/app.ico")
        if icon_path.exists():
            try:
                self.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

    def _setup_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self.configure(bg="#f5f5f7")
        style.configure("TNotebook", background="#f5f5f7", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 10), font=("Microsoft YaHei UI", 10), background="#f2f2f7", borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", "#ffffff")], foreground=[("selected", "#111827")])
        style.configure("TFrame", background="#f5f5f7")
        style.configure("Chrome.TFrame", background="#ffffff")
        style.configure("Panel.TFrame", background="#ffffff", relief="flat")
        style.configure("TLabel", background="#f5f5f7", font=("Microsoft YaHei UI", 10), foreground="#1d1d1f")
        style.configure("Chrome.TLabel", background="#ffffff", font=("Microsoft YaHei UI", 10), foreground="#1d1d1f")
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 18, "bold"), foreground="#1d1d1f", background="#f5f5f7")
        style.configure("HeaderTitle.TLabel", font=("Microsoft YaHei UI", 18, "bold"), foreground="#1d1d1f", background="#ffffff")
        style.configure("Subtle.TLabel", foreground="#6e6e73", background="#f5f5f7")
        style.configure("ChromeSubtle.TLabel", foreground="#6e6e73", background="#ffffff")
        style.configure("Countdown.TLabel", font=("Microsoft YaHei UI", 12, "bold"), foreground="#ffffff", background="#ff3b30", padding=(14, 7))
        style.configure("TButton", padding=(12, 7), font=("Microsoft YaHei UI", 10), background="#f5f5f7", borderwidth=0)
        style.map("TButton", background=[("active", "#e8e8ed")])
        style.configure("Accent.TButton", padding=(14, 8), font=("Microsoft YaHei UI", 10, "bold"), foreground="#ffffff", background="#007aff", borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#0a84ff")])
        style.configure("Treeview", rowheight=32, font=("Microsoft YaHei UI", 10), background="#ffffff", fieldbackground="#ffffff", foreground="#1d1d1f", borderwidth=0)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"), background="#f2f2f7", foreground="#1d1d1f", borderwidth=0)
        style.map("Treeview", background=[("selected", "#007aff")], foreground=[("selected", "#ffffff")])
        style.configure("TLabelframe", background="#f5f5f7", borderwidth=1, relief="solid")
        style.configure("TLabelframe.Label", font=("Microsoft YaHei UI", 10, "bold"), background="#f5f5f7", foreground="#1d1d1f")

    def _build_shell(self) -> None:
        top = ttk.Frame(self, padding=(18, 12), style="Chrome.TFrame")
        top.pack(fill="x")
        ttk.Label(top, text="考研大脑中控台", style="HeaderTitle.TLabel").pack(side="left")
        ttk.Label(top, text="智能排班 · 后台AI · 文档缓存 · 可打包", style="ChromeSubtle.TLabel").pack(side="left", padx=14)
        ttk.Button(top, text="AI 设置", command=self.open_ai_settings).pack(side="right")
        ttk.Button(top, text="打开数据目录", command=lambda: open_file(data_dir())).pack(side="right", padx=8)
        self.lbl_countdown = ttk.Label(top, text="", style="Countdown.TLabel")
        self.lbl_countdown.pack(side="right", padx=(0, 14))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(expand=True, fill="both", padx=14, pady=(12, 8))

        bottom = ttk.Frame(self, padding=(16, 8))
        bottom.pack(fill="x")
        self.progress = ttk.Progressbar(bottom, mode="indeterminate", length=150)
        self.lbl_status = ttk.Label(bottom, text="就绪", style="Subtle.TLabel")
        self.lbl_status.pack(side="left")
        self.refresh_countdown()

    def refresh_countdown(self) -> None:
        settings = self.db.get_review_settings()
        if not settings.exam_date:
            self.lbl_countdown.config(text="未设置考试日期")
            return
        try:
            exam_day = date.fromisoformat(settings.exam_date)
        except ValueError:
            self.lbl_countdown.config(text="考试日期格式错误")
            return
        days_left = (exam_day - date.today()).days
        if days_left > 0:
            text = f"{days_left} days to exam"
        elif days_left == 0:
            text = "今天考试"
        else:
            text = f"已超期 {-days_left} 天"
        self.lbl_countdown.config(text=text)

    def set_status(self, text: str, busy: bool = False) -> None:
        self.lbl_status.config(text=text)
        if busy:
            if not self.progress.winfo_ismapped():
                self.progress.pack(side="right", padx=8)
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    def run_bg(self, title, func, on_success=None, on_error=None, on_finally=None):
        self.set_status(title, busy=True)

        def err(exc: Exception) -> None:
            messagebox.showerror("Error", str(exc))
            if on_error:
                on_error(exc)

        def fin() -> None:
            self.set_status("Ready", busy=False)
            if on_finally:
                on_finally()

        return self.runner.submit(title, func, on_success=on_success, on_error=err, on_finally=fin)

    def selected_lib_items(self):
        return [self.lib_tree.item(s)["values"] for s in self.lib_tree.selection()]

    def get_note_path(self, k_id: int, content: str) -> Path:
        return self.docs.note_path(int(k_id), str(content))

    def open_specific_doc(self, k_id, content, doc_prefix) -> None:
        folder = self.get_note_path(k_id, content)
        doc_path = self.docs.init_empty_doc(folder, f"{doc_prefix}_{content}", f"{doc_prefix}：{content}")
        open_file(doc_path)

    def open_specific_from_lib(self, prefix: str) -> None:
        items = self.selected_lib_items()
        if not items:
            messagebox.showinfo("提示", "设置已保存")
            return
        self.open_specific_doc(items[0][0], items[0][1], prefix)

    def open_ai_settings(self) -> None:
        AISettingsDialog(self, self.config_store, self.ai_tutor, on_saved=self.refresh_ai_controls)

    def refresh_ai_controls(self) -> None:
        names = self.config_store.engine_names()
        if hasattr(self, "combo_ai"):
            self.combo_ai["values"] = names
            self.combo_ai.set(self.config_store.current_engine_name)

    # --- 标签页一：录入 ---
    def create_input_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text=" ✍️ 录入 ")

        tip = tk.Frame(tab, bg="#fff8dc", padx=12, pady=10)
        tip.pack(fill="x", pady=(0, 10))
        tk.Label(
            tip,
            text="录入规则：[知识点名称] [空格] [心得体会] [空格] [熟练度1-6]。每行一条，保存后自动创建 Word 笔记。",
            bg="#fff8dc",
            fg="#5d4037",
            anchor="w",
        ).pack(fill="x")

        row = ttk.Frame(tab)
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="本批次分类").pack(side="left")
        self.ent_tag_in = ttk.Entry(row, width=22)
        self.ent_tag_in.pack(side="left", padx=8)
        self.ent_tag_in.insert(0, "未分类")
        ttk.Button(row, text="存入记忆库并建立 Word 笔记", style="Accent.TButton", command=self.save_all).pack(side="right")

        self.txt_in = tk.Text(tab, height=25, font=("Microsoft YaHei UI", 11), wrap="word", undo=True)
        self.txt_in.pack(fill="both", expand=True, pady=(8, 0))

    def save_all(self) -> None:
        lines = self.txt_in.get("1.0", tk.END).strip().split("\n")
        tag = self.ent_tag_in.get().strip() or "未分类"
        created = 0
        for line in lines:
            parts = line.strip().split()
            if not parts:
                continue
            content = parts[0]
            mastery = int(parts[-1]) if parts[-1].isdigit() and 1 <= int(parts[-1]) <= 6 else 2
            reflection = " ".join(parts[1:-1]) if parts[-1].isdigit() else " ".join(parts[1:])
            new_id = self.db.add_knowledge(content, reflection, mastery, tag)
            self.docs.init_empty_doc(self.get_note_path(new_id, content), f"笔记_{content}", f"知识点：{content}")
            created += 1
        self.txt_in.delete("1.0", tk.END)
        self.refresh_lib()
        self.refresh_sch()
        messagebox.showinfo("完成", f"录入成功，共创建 {created} 条知识点。")

    # --- 标签页二：复习 ---
    def create_review_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=18)
        self.notebook.add(tab, text=" 🧠 复习 ")

        top_bar = ttk.Frame(tab)
        top_bar.pack(fill="x", pady=(0, 8))
        self.lbl_mastery = ttk.Label(top_bar, text="", font=("Microsoft YaHei UI", 12, "bold"), foreground="#d97706")
        self.lbl_mastery.pack(side="left")

        self.card = tk.Label(
            tab,
            text="正在加载今日复习队列...",
            font=("Microsoft YaHei UI", 24, "bold"),
            bg="white",
            fg="#111827",
            height=4,
            width=48,
            relief="groove",
            wraplength=850,
        )
        self.card.pack(pady=12)
        self.lbl_past = ttk.Label(tab, text="", font=("Microsoft YaHei UI", 12), foreground="#2563eb", wraplength=850)
        self.lbl_past.pack(pady=12)

        btn_f = ttk.Frame(tab)
        btn_f.pack(pady=(0, 8))
        ttk.Button(btn_f, text="打开 Word 笔记", command=self.open_current_review_note).pack(side="left", padx=5)
        ttk.Button(btn_f, text="AI 根据笔记出题", command=self.trigger_daily_challenge).pack(side="left", padx=5)

        self.btn_box = ttk.Frame(tab)
        for i in range(1, 7):
            ttk.Button(self.btn_box, text=f"{i}分", command=lambda s=i: self.score(s), width=7).pack(side="left", padx=5)
        self.btn_box.pack(pady=(0, 12))

        queue_box = ttk.LabelFrame(tab, text=" 今日复习队列（可手动选择）", padding=8)
        queue_box.pack(fill="both", expand=True, padx=40, pady=(0, 10))
        queue_cols = ("no", "content", "mastery", "reason", "minutes")
        self.review_tree = ttk.Treeview(queue_box, columns=queue_cols, show="headings", height=9, selectmode="browse")
        for col, title, width, anchor in [
            ("no", "#", 42, "center"),
            ("content", "知识点", 360, "w"),
            ("mastery", "分", 54, "center"),
            ("reason", "安排原因", 300, "w"),
            ("minutes", "分钟", 60, "center"),
        ]:
            self.review_tree.heading(col, text=title)
            self.review_tree.column(col, width=width, anchor=anchor, stretch=(col in {"content", "reason"}))
        self.review_tree.pack(fill="both", expand=True)
        self.review_tree.bind("<<TreeviewSelect>>", self.select_review_task)
        self.review_tree.bind("<Double-1>", self.select_review_task)

        self.btn_start = ttk.Button(top_bar, text="开始/重载今日复习", style="Accent.TButton", command=self.load_review_queue)
        self.btn_start.pack(side="right", padx=(0, 8))

    def start_review(self) -> None:
        self.load_review_queue(show_empty_message=True)

    def load_review_queue(self, show_empty_message: bool = False) -> None:
        self.tasks = self.db.get_todays_tasks()
        _plan, self.review_plan_meta = self.db.get_smart_review_plan()
        self.idx = 0
        if not self.tasks:
            self.refresh_review_queue()
            self.card.config(text="All reviews completed for today")
            self.lbl_mastery.config(text="No reviews scheduled for today")
            self.lbl_past.config(text="")
            if show_empty_message:
                messagebox.showinfo("完成", "今日任务已全部清空。")
            return
        self.refresh_review_queue()
        self.next_card()

    def refresh_review_queue(self) -> None:
        if not hasattr(self, "review_tree"):
            return
        for child in self.review_tree.get_children():
            self.review_tree.delete(child)
        for pos, item in enumerate(getattr(self, "tasks", []) or []):
            reason = item[7] if len(item) > 7 else "今日到期"
            minutes = item[8] if len(item) > 8 else ""
            self.review_tree.insert(
                "",
                "end",
                iid=str(pos),
                values=(pos + 1, item[1], item[5], reason, minutes),
            )
        if self.tasks and 0 <= self.idx < len(self.tasks):
            iid = str(self.idx)
            self.review_tree.selection_set(iid)
            self.review_tree.focus(iid)
            self.review_tree.see(iid)

    def select_review_task(self, _event=None) -> None:
        if not getattr(self, "tasks", None):
            return
        sel = self.review_tree.selection()
        if not sel:
            return
        try:
            chosen_idx = int(sel[0])
        except (TypeError, ValueError):
            return
        if 0 <= chosen_idx < len(self.tasks):
            self.idx = chosen_idx
            self.next_card(sync_tree=False)

    def next_card(self, sync_tree: bool = True) -> None:
        if self.idx < len(self.tasks):
            item = self.tasks[self.idx]
            self.card.config(text=item[1])
            reason = item[7] if len(item) > 7 else "今日到期"
            minutes = item[8] if len(item) > 8 else "未知"
            score = item[9] if len(item) > 9 else "未知"
            review_count = item[10] if len(item) > 10 else 0
            last_score = item[11] if len(item) > 11 and item[11] is not None else "暂无"
            last_review = item[12] if len(item) > 12 and item[12] else "未复习过"
            half_life = float(item[13] or 0) if len(item) > 13 else 0
            self.lbl_mastery.config(
                text=f"当前熟练度 {item[5]}/6    当前选择: {self.idx + 1}/{len(self.tasks)}    剩余: {len(self.tasks)}项   预计: {minutes}分钟    优先级 {score}"
            )
            history_text = f"已复习 {review_count} 轮｜上次：{last_review}｜上次得分：{last_score}｜记忆半衰期：{half_life:.1f} 天"
            self.lbl_past.config(text=f"安排原因：{reason}\n{history_text}\n过去的你说：{item[6] or '暂无心得'}")
            if sync_tree and hasattr(self, "review_tree"):
                iid = str(self.idx)
                if self.review_tree.exists(iid):
                    self.review_tree.selection_set(iid)
                    self.review_tree.focus(iid)
                    self.review_tree.see(iid)
        else:
            self.card.config(text="All reviews completed for today")
            self.lbl_mastery.config(text="")
            self.lbl_past.config(text="")
            if hasattr(self, "review_tree"):
                for child in self.review_tree.get_children():
                    self.review_tree.delete(child)
            self.btn_box.pack_forget()
            self.btn_start.pack(pady=20)
            self.refresh_lib()
            self.refresh_sch()

    def score(self, score: int) -> None:
        if not self.tasks or self.idx >= len(self.tasks):
            return
        item = self.tasks[self.idx]
        self.db.update_review(item[0], score, item[2], item[3], item[4])
        self.db.mark_plan_done(item[0])
        self.tasks.pop(self.idx)
        if self.idx >= len(self.tasks):
            self.idx = max(0, len(self.tasks) - 1)
        self.refresh_review_queue()
        self.next_card()

    def open_current_review_note(self) -> None:
        if not self.tasks or self.idx < 0 or self.idx >= len(self.tasks):
            messagebox.showinfo("提示", "请先开始复习并停留在一个知识点。")
            return
        self.open_specific_doc(self.tasks[self.idx][0], self.tasks[self.idx][1], "笔记")

    def trigger_daily_challenge(self) -> None:
        if not self.tasks or self.idx < 0 or self.idx >= len(self.tasks):
            messagebox.showinfo("提示", "请先开始复习。")
            return
        k_id, content = self.tasks[self.idx][0], self.tasks[self.idx][1]
        doc_path = self.get_note_path(k_id, content) / f"{safe_name('笔记_' + content)}.docx"

        def job():
            note_text = self.docs.read_docx(doc_path, context_mode="summary")
            return self.ai_tutor.chat(AIPrompts.challenge(content, note_text))

        def got_question(question: str) -> None:
            answer = simpledialog.askstring("AI挑战", f"{question}\n\n你的解答：", parent=self)
            if not answer:
                return
            self.grade_daily_answer(k_id, content, question, answer)

        self.run_bg(f"正在读取笔记并生成【{content}】的挑战...", job, on_success=got_question)

    def grade_daily_answer(self, k_id, content, question, answer) -> None:
        def job():
            feedback = self.ai_tutor.chat(AIPrompts.grade(question, answer))
            path = self.docs.append_ai_document(
                self.get_note_path(k_id, content),
                f"AI题库_{content}",
                datetime.now().strftime("%m-%d 测验"),
                f"【问】{question}\n【答】{answer}\n【批改】{feedback}",
            )
            return feedback, path

        def done(result):
            feedback, path = result
            messagebox.showinfo("结果", f"{feedback}\n\n已记录至：{path.name}")

        self.run_bg("正在批改你的解答...", job, on_success=done)

    # --- 标签页三：库管理 ---
    def create_manager_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text=" 📚 库管理 ")

        toolbar = ttk.Frame(tab)
        toolbar.pack(fill="x", pady=(0, 6))
        for text, cmd in [
            ("刷新", self.refresh_lib),
            ("拆分", self.split_from_lib),
            ("合并", self.merge_from_lib),
            ("打开原笔记", lambda: self.open_specific_from_lib("笔记")),
            ("编辑", self.edit_from_lib),
            ("删除", self.delete_from_lib),
        ]:
            ttk.Button(toolbar, text=text, command=cmd).pack(side="left", padx=3)
        ttk.Button(toolbar, text="浏览所有笔记文件夹", command=lambda: open_file(self.notes_root)).pack(side="right")

        filters = ttk.Frame(tab)
        filters.pack(fill="x", pady=5)
        ttk.Label(filters, text="筛选").pack(side="left")
        self.cb_tag = ttk.Combobox(filters, state="readonly", width=16)
        self.cb_tag.pack(side="left", padx=6)
        self.cb_tag.bind("<<ComboboxSelected>>", lambda _e: self.refresh_lib())
        ttk.Button(filters, text="批量归类", command=self.batch_tag).pack(side="left", padx=4)
        self.ent_search = ttk.Entry(filters, width=24)
        self.ent_search.pack(side="left", padx=(16, 4))
        self.ent_search.bind("<Return>", lambda _e: self.search_lib())
        ttk.Button(filters, text="搜索", command=self.search_lib).pack(side="left")

        ai_bar = ttk.LabelFrame(tab, text=" AI 赋能矩阵 ", padding=8)
        ai_bar.pack(fill="x", pady=6)
        ttk.Label(ai_bar, text="引擎").pack(side="left")
        self.combo_ai = ttk.Combobox(ai_bar, values=self.config_store.engine_names(), state="readonly", width=28)
        self.combo_ai.pack(side="left", padx=6)
        self.combo_ai.set(self.config_store.current_engine_name)
        self.combo_ai.bind("<<ComboboxSelected>>", lambda _e: self.ai_tutor.set_engine(self.combo_ai.get()))
        ttk.Button(ai_bar, text="AI辅导", command=self.do_ai_tutor).pack(side="left", padx=4)
        ttk.Button(ai_bar, text="多知识点查漏", command=self.do_gap_check).pack(side="left", padx=4)
        ttk.Separator(ai_bar, orient=tk.VERTICAL).pack(side="left", fill="y", padx=10)
        ttk.Button(ai_bar, text="导入题目(Word)", command=lambda: self.open_specific_from_lib("题目")).pack(side="left", padx=4)
        ttk.Button(ai_bar, text="增量解题", command=self.do_ai_solve).pack(side="left", padx=4)

        cols = ("id", "content", "tag", "reflection", "start", "next", "mastery", "importance", "minutes")
        self.lib_tree = ttk.Treeview(tab, columns=cols, show="headings", selectmode="extended")
        heads = {
            "id": "ID",
            "content": "知识点",
            "tag": "分类",
            "reflection": "心得",
            "start": "学习日期",
            "next": "下次复习",
            "mastery": "熟练度",
            "importance": "重要度",
            "minutes": "分钟",
        }
        widths = {"id": 55, "content": 210, "tag": 110, "reflection": 310, "start": 105, "next": 105, "mastery": 70, "importance": 70, "minutes": 60}
        for col in cols:
            self.lib_tree.heading(col, text=heads[col], command=lambda c=col: self.sort_treeview(c, False))
            self.lib_tree.column(col, width=widths[col], anchor="w")
        self.lib_tree.pack(expand=True, fill="both", pady=5)
        self.refresh_lib()

    def do_ai_tutor(self) -> None:
        items = self.selected_lib_items()
        if not items:
            messagebox.showinfo("提示", "请先选择知识点。")
            return
        k_id, content = items[0][0], items[0][1]
        doc_path = self.get_note_path(k_id, content) / f"{safe_name('笔记_' + content)}.docx"

        def job():
            note_text = self.docs.read_docx(doc_path, context_mode="summary")
            result = self.ai_tutor.chat(AIPrompts.deep_tutor(content, note_text))
            return self.docs.append_ai_document(
                self.get_note_path(k_id, content),
                f"AI辅助_{content}",
                f"深度辅导 ({datetime.now().strftime('%Y-%m-%d')})",
                result,
            )

        self.run_bg(f"正在深度分析【{content}】的笔记...", job, on_success=lambda p: messagebox.showinfo("成功", f"辅助理解内容已生成：{p.name}"))

    def do_gap_check(self) -> None:
        items = self.selected_lib_items()
        if len(items) < 2:
            messagebox.showwarning("提示", "请按住 Ctrl 选中至少 2 个知识点进行组合查漏。")
            return
        names = [str(i[1]) for i in items]

        def job():
            notes_dict = {}
            folders = []
            for it in items:
                k_id, content = it[0], it[1]
                folders.append(self.get_note_path(k_id, content))
                doc_path = self.get_note_path(k_id, content) / f"{safe_name('笔记_' + content)}.docx"
                notes_dict[str(content)] = self.docs.read_docx(doc_path, context_mode="summary")
            result = self.ai_tutor.chat(AIPrompts.gap_check(notes_dict))
            combo_name = "_".join(names)[:30]
            doc_name = f"AI查漏_{combo_name}_{datetime.now().strftime('%H%M%S')}"
            paths = []
            for folder in folders:
                paths.append(self.docs.append_ai_document(folder, doc_name, "综合查漏报告", result))
            return paths

        self.run_bg("正在跨知识点分析...", job, on_success=lambda p: messagebox.showinfo("完成", f"已在 {len(p)} 个目录生成报告。"))

    def do_ai_solve(self) -> None:
        items = self.selected_lib_items()
        if not items:
            messagebox.showinfo("提示", "请先选择知识点。")
            return
        k_id, content = items[0][0], items[0][1]
        folder = self.get_note_path(k_id, content)
        prob_doc = folder / f"{safe_name('题目_' + content)}.docx"
        sol_doc = folder / f"{safe_name('AI解题_' + content)}.docx"
        if not prob_doc.exists():
            messagebox.showwarning("提示", "未找到题目 Word，请先点击【导入题目(Word)】创建并填写题目。")
            return

        def job():
            prob_text = self.docs.read_docx(prob_doc, context_mode="full")
            sol_text = self.docs.read_docx(sol_doc, context_mode="summary") if sol_doc.exists() else "暂无题解。"
            new_solutions = self.ai_tutor.chat(AIPrompts.solve_problems(prob_text, sol_text))
            if "均已解答" in new_solutions or "无需更新" in new_solutions:
                return None
            return self.docs.append_ai_document(
                folder,
                f"AI解题_{content}",
                f"增量题解 ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
                new_solutions,
            )

        def done(path):
            if path is None:
                messagebox.showinfo("报告", "AI 检查完毕：所有题目均已拥有解答。")
            else:
                messagebox.showinfo("成功", f"新题解已追加到：{path.name}")

        self.run_bg("正在对比已有解答并推导新题...", job, on_success=done)

    def batch_tag(self) -> None:
        items = self.selected_lib_items()
        if not items:
            return
        new_tag = simpledialog.askstring("归类", "输入分类名：", parent=self)
        if new_tag:
            self.db.batch_tag([int(i[0]) for i in items], new_tag.strip())
            self.refresh_lib()

    def refresh_lib(self) -> None:
        if not hasattr(self, "lib_tree"):
            return
        tags = ["全部分类"] + self.db.get_all_tags()
        self.cb_tag["values"] = tags
        if self.cb_tag.get() not in tags:
            self.cb_tag.set("全部分类")
        for item in self.lib_tree.get_children():
            self.lib_tree.delete(item)
        for row in self.db.get_all_knowledge(self.cb_tag.get()):
            self.lib_tree.insert("", "end", values=row)

    def split_from_lib(self) -> None:
        items = self.selected_lib_items()
        if not items:
            return
        item = items[0]
        num = simpledialog.askinteger("拆分", "拆成几份？", minvalue=2, parent=self)
        if not num:
            return
        top = tk.Toplevel(self)
        top.title("新知识点名称")
        top.geometry("420x320")
        top.transient(self)
        entries = []
        for i in range(num):
            ttk.Label(top, text=f"第 {i + 1} 份").pack(anchor="w", padx=16, pady=(8, 0))
            ent = ttk.Entry(top)
            ent.pack(fill="x", padx=16)
            entries.append(ent)

        def confirm():
            names = [e.get().strip() for e in entries]
            if any(not n for n in names):
                messagebox.showwarning("提示", "请把每一份名称都填完整。", parent=top)
                return
            new_ids = self.db.split_logic(int(item[0]), names)
            old_path = self.get_note_path(item[0], item[1])
            if old_path.exists():
                for new_id, name in zip(new_ids, names):
                    new_path = self.get_note_path(new_id, name)
                    new_path.mkdir(parents=True, exist_ok=True)
                    for file_path in old_path.iterdir():
                        if file_path.is_file():
                            shutil.copy2(file_path, new_path / file_path.name)
                shutil.rmtree(old_path)
            top.destroy()
            self.refresh_lib()
            self.refresh_sch()

        ttk.Button(top, text="确认拆分并同步 Word", command=confirm).pack(pady=14)

    def merge_from_lib(self) -> None:
        items = self.selected_lib_items()
        if len(items) < 2:
            return
        new_name = simpledialog.askstring("合并", "新知识点名称？", parent=self)
        if not new_name:
            return
        ids = [int(i[0]) for i in items]
        new_id, old_items = self.db.merge_logic(ids, new_name, 2, "合并而成", "未分类")
        new_path = self.get_note_path(new_id, new_name)
        new_path.mkdir(parents=True, exist_ok=True)
        for old_id, old_name in old_items:
            old_path = self.get_note_path(old_id, old_name)
            if old_path.exists():
                for file_path in old_path.iterdir():
                    if file_path.is_file():
                        shutil.move(str(file_path), str(new_path / f"原{old_id}_{file_path.name}"))
                shutil.rmtree(old_path)
        self.refresh_lib()
        self.refresh_sch()

    def edit_from_lib(self) -> None:
        items = self.selected_lib_items()
        if not items:
            return
        item = items[0]
        top = tk.Toplevel(self)
        top.title("编辑知识点")
        top.geometry("460x420")
        top.transient(self)
        ttk.Label(top, text="分类").pack(anchor="w", padx=16, pady=(12, 0))
        e_tag = ttk.Entry(top)
        e_tag.pack(fill="x", padx=16)
        e_tag.insert(0, item[2])
        ttk.Label(top, text="心得").pack(anchor="w", padx=16, pady=(10, 0))
        t_ref = tk.Text(top, height=7, wrap="word")
        t_ref.pack(fill="both", expand=True, padx=16)
        t_ref.insert("1.0", item[3])
        row = ttk.Frame(top)
        row.pack(fill="x", padx=16, pady=10)
        ttk.Label(row, text="分类").pack(side="left")
        e_mastery = ttk.Entry(row, width=8)
        e_mastery.pack(side="left", padx=8)
        e_mastery.insert(0, str(item[6]))
        ttk.Label(row, text="日期(YYYY-MM-DD)").pack(side="left", padx=(16, 0))
        e_date = ttk.Entry(row, width=14)
        e_date.pack(side="left", padx=8)
        e_date.insert(0, item[5])
        row2 = ttk.Frame(top)
        row2.pack(fill="x", padx=16, pady=(0, 10))
        ttk.Label(row2, text="重要度(1-5)").pack(side="left")
        e_importance = ttk.Entry(row2, width=8)
        e_importance.pack(side="left", padx=8)
        e_importance.insert(0, str(item[7] if len(item) > 7 else 3))
        ttk.Label(row2, text="预计分钟(0=自动)").pack(side="left", padx=(16, 0))
        e_minutes = ttk.Entry(row2, width=10)
        e_minutes.pack(side="left", padx=8)
        e_minutes.insert(0, str(item[8] if len(item) > 8 else 0))

        def save():
            try:
                mastery = max(1, min(6, int(e_mastery.get())))
                importance = max(1, min(5, int(e_importance.get() or 3)))
                minutes = max(0, int(e_minutes.get() or 0))
                self.db.edit_knowledge(
                    int(item[0]),
                    t_ref.get("1.0", tk.END).strip(),
                    mastery,
                    e_date.get().strip(),
                    e_tag.get().strip() or "未分类",
                    importance=importance,
                    estimated_minutes=minutes,
                )
            except ValueError:
                messagebox.showwarning("提示", "请检查输入内容是否完整。", parent=top)
                return
            top.destroy()
            self.refresh_lib()
            self.refresh_sch()

        ttk.Button(top, text="保存修改", command=save).pack(pady=10)

    def delete_from_lib(self) -> None:
        items = self.selected_lib_items()
        if not items:
            return
        if not messagebox.askyesno("确认", "连带笔记 Word 和截图一起彻底删吗？"):
            return
        for item in items:
            self.db.delete_knowledge([int(item[0])])
            path = self.get_note_path(item[0], item[1])
            if path.exists():
                shutil.rmtree(path)
        self.refresh_lib()
        self.refresh_sch()

    def search_lib(self) -> None:
        keyword = self.ent_search.get().strip()
        rows = self.db.search_knowledge(keyword) if keyword else self.db.get_all_knowledge(self.cb_tag.get())
        for item in self.lib_tree.get_children():
            self.lib_tree.delete(item)
        for row in rows:
            self.lib_tree.insert("", "end", values=row)

    def sort_treeview(self, col: str, reverse: bool) -> None:
        values = [(self.lib_tree.set(k, col), k) for k in self.lib_tree.get_children("")]
        if col in {"id", "mastery", "importance", "minutes"}:
            values.sort(key=lambda x: int(x[0] or 0), reverse=reverse)
        else:
            values.sort(key=lambda x: str(x[0]), reverse=reverse)
        for i, (_value, key) in enumerate(values):
            self.lib_tree.move(key, "", i)
        self.lib_tree.heading(col, command=lambda: self.sort_treeview(col, not reverse))

    # --- 题库 ---
    def create_question_bank_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text=" 🧩 题库 ")

        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="导入 JSON", command=self.import_question_json_gui).pack(side="left", padx=3)
        ttk.Button(top, text="刷新", command=self.refresh_question_bank).pack(side="left", padx=3)
        ttk.Button(top, text="查看原题", command=self.show_selected_question).pack(side="left", padx=3)
        ttk.Button(top, text="生成改编题", command=self.generate_question_variant).pack(side="left", padx=3)
        ttk.Button(top, text="题目画像", command=self.show_question_profile).pack(side="left", padx=3)
        ttk.Separator(top, orient=tk.VERTICAL).pack(side="left", fill="y", padx=10)
        ttk.Button(top, text="做对", command=lambda: self.feedback_question("correct")).pack(side="left", padx=3)
        ttk.Button(top, text="做错", command=lambda: self.feedback_question("wrong")).pack(side="left", padx=3)
        ttk.Button(top, text="做不出", command=lambda: self.feedback_question("stuck")).pack(side="left", padx=3)
        ttk.Button(top, text="好题", command=lambda: self.feedback_question("good")).pack(side="left", padx=3)
        ttk.Button(top, text="废题/太偏", command=lambda: self.feedback_question("bad_or_obscure")).pack(side="left", padx=3)

        filters = ttk.LabelFrame(tab, text=" 筛选 ", padding=8)
        filters.pack(fill="x", pady=(0, 8))
        ttk.Label(filters, text="学科").pack(side="left")
        self.cb_q_subject = ttk.Combobox(filters, state="readonly", width=16)
        self.cb_q_subject.pack(side="left", padx=5)
        self.cb_q_subject.bind("<<ComboboxSelected>>", lambda _e: self.refresh_question_bank_filters())
        ttk.Label(filters, text="学校").pack(side="left", padx=(10, 0))
        self.cb_q_university = ttk.Combobox(filters, state="readonly", width=18)
        self.cb_q_university.pack(side="left", padx=5)
        ttk.Label(filters, text="概念").pack(side="left", padx=(10, 0))
        self.cb_q_concept = ttk.Combobox(filters, state="readonly", width=24)
        self.cb_q_concept.pack(side="left", padx=5)
        ttk.Label(filters, text="来源").pack(side="left", padx=(10, 0))
        self.cb_q_source = ttk.Combobox(filters, state="readonly", width=12, values=["全部来源", "manual", "real_exam", "ai_generated", "ai_variant", "web_collected"])
        self.cb_q_source.pack(side="left", padx=5)
        self.cb_q_source.set("全部来源")
        self.var_protect_real = tk.BooleanVar(value=True)
        ttk.Checkbutton(filters, text="真题保护", variable=self.var_protect_real).pack(side="left", padx=10)
        self.ent_q_search = ttk.Entry(filters, width=22)
        self.ent_q_search.pack(side="left", padx=(8, 4))
        self.ent_q_search.bind("<Return>", lambda _e: self.refresh_question_bank())
        ttk.Button(filters, text="搜索", command=self.refresh_question_bank).pack(side="left")

        engine_row = ttk.Frame(tab)
        engine_row.pack(fill="x", pady=(0, 8))
        ttk.Label(engine_row, text="出题引擎").pack(side="left")
        self.cb_q_engine = ttk.Combobox(engine_row, values=["跟随当前默认"] + self.config_store.engine_names(), state="readonly", width=28)
        self.cb_q_engine.pack(side="left", padx=6)
        self.cb_q_engine.set("跟随当前默认")
        ttk.Label(engine_row, text="Tip: use a low-cost model for routine generation and a stronger model for hard problems.", style="Subtle.TLabel").pack(side="left", padx=8)

        style_row = ttk.Frame(tab)
        style_row.pack(fill="x", pady=(0, 8))
        ttk.Label(style_row, text="出题风格").pack(side="left")
        self.cb_q_style = ttk.Combobox(style_row, state="readonly", width=28)
        self.cb_q_style.pack(side="left", padx=6)
        self.cb_q_style.set("自动风格")
        ttk.Label(style_row, text="固定学校风格时，只读取该学校题库里的 style_features，不把学校名发给 AI。", style="Subtle.TLabel").pack(side="left", padx=8)

        smart_row = ttk.LabelFrame(tab, text=" AI 关系图与一键训练 ", padding=8)
        smart_row.pack(fill="x", pady=(0, 8))
        ttk.Button(smart_row, text="为当前考点建立/刷新关系图", command=self.build_concept_relations_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="查看关系/标签库", command=self.show_relation_overview).pack(side="left", padx=3)
        ttk.Button(smart_row, text="初始化合法标签池", command=self.init_legal_tags_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="手动组合出题", command=self.manual_relation_training_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="插入新考点到关系图", command=self.insert_concept_relation_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="同步新考点到本学科", command=self.sync_new_concept_relations_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="同步本学科缺口", command=self.sync_subject_relation_gaps_gui).pack(side="left", padx=3)
        ttk.Button(smart_row, text="强相关出题 2 道", command=lambda: self.generate_relation_training("strong", 2)).pack(side="left", padx=3)
        ttk.Button(smart_row, text="弱相关出题 2 道", command=lambda: self.generate_relation_training("weak", 2)).pack(side="left", padx=3)
        ttk.Button(smart_row, text="智能混合 4 道", command=self.generate_mixed_relation_training).pack(side="left", padx=3)
        ttk.Label(smart_row, text="出题前会优先使用本地关系库，必要时再调用 Planner。", style="Subtle.TLabel").pack(side="left", padx=12)

        cols = ("id", "subject", "university", "source", "type", "difficulty", "value", "concepts", "preview")
        self.q_tree = ttk.Treeview(tab, columns=cols, show="headings", selectmode="extended")
        heads = {
            "id": "ID",
            "subject": "学科",
            "university": "学校",
            "source": "来源",
            "type": "题型",
            "difficulty": "难度",
            "value": "价值",
            "concepts": "概念",
            "preview": "题干预览",
        }
        widths = {"id": 55, "subject": 100, "university": 140, "source": 90, "type": 100, "difficulty": 55, "value": 55, "concepts": 260, "preview": 420}
        for col in cols:
            self.q_tree.heading(col, text=heads[col])
            self.q_tree.column(col, width=widths[col], anchor="w")
        self.q_tree.pack(fill="both", expand=True)
        self.q_tree.bind("<Double-1>", lambda _e: self.show_selected_question())
        self.refresh_question_bank_filters()

    def refresh_question_bank_filters(self) -> None:
        if not hasattr(self, "cb_q_subject"):
            return
        current_subject = self.cb_q_subject.get()
        subjects = ["全部学科"] + self.db.question_subjects()
        self.cb_q_subject["values"] = subjects
        if current_subject in subjects:
            self.cb_q_subject.set(current_subject)
        elif not self.cb_q_subject.get():
            self.cb_q_subject.set("全部学科")
        subject = self.cb_q_subject.get()
        universities = ["全部学校"] + self.db.question_universities(subject)
        concepts = ["全部概念"] + self.db.question_concept_names(subject)
        self.cb_q_university["values"] = universities
        self.cb_q_concept["values"] = concepts
        if hasattr(self, "cb_q_style"):
            style_sources = ["不固定风格", "自动风格"] + self.db.question_style_sources(subject)
            current_style = self.cb_q_style.get()
            self.cb_q_style["values"] = style_sources
            self.cb_q_style.set(current_style if current_style in style_sources else "自动风格")
        if self.cb_q_university.get() not in universities:
            self.cb_q_university.set("全部学校")
        if self.cb_q_concept.get() not in concepts:
            self.cb_q_concept.set("全部概念")
        self.refresh_question_bank()

    def refresh_question_bank(self) -> None:
        if not hasattr(self, "q_tree"):
            return
        for item in self.q_tree.get_children():
            self.q_tree.delete(item)
        rows = self.db.search_questions(
            subject=self.cb_q_subject.get() or "全部学科",
            university=self.cb_q_university.get() or "全部学校",
            concept=self.cb_q_concept.get() or "全部概念",
            source_type=self.cb_q_source.get() or "全部来源",
            keyword=self.ent_q_search.get().strip(),
            protect_real=self.var_protect_real.get(),
        )
        for row in rows:
            preview = " ".join(str(row[7] or "").split())[:120]
            self.q_tree.insert("", "end", values=(row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[8], preview))

    def selected_question_ids(self) -> list[int]:
        if not hasattr(self, "q_tree"):
            return []
        ids = []
        for item in self.q_tree.selection():
            values = self.q_tree.item(item)["values"]
            if values:
                ids.append(int(values[0]))
        return ids

    def import_question_json_gui(self) -> None:
        path = filedialog.askopenfilename(
            title="选择题库 JSON",
            filetypes=[("JSON 文件", "*.json"), ("所有文件", "*.*")],
            parent=self,
        )
        if not path:
            return
        default_subject = self.cb_q_subject.get() if hasattr(self, "cb_q_subject") else ""
        if default_subject == "全部学科":
            default_subject = ""

        def job():
            return self.db.import_question_json(path, default_subject=default_subject)

        def done(report):
            self.refresh_question_bank_filters()
            details = "\n".join((report.messages or [])[:8])
            if len(report.messages or []) > 8:
                details += "\n..."
            messagebox.showinfo(
                "导入完成",
                f"导入：{report.imported} 条\n修复：{report.repaired} 条\n跳过：{report.skipped} 条"
                + (f"\n\n{details}" if details else ""),
            )

        self.run_bg("正在导入题库 JSON...", job, on_success=done)

    def show_selected_question(self) -> None:
        ids = self.selected_question_ids()
        if not ids:
            messagebox.showinfo("提示", "请先选择题目。")
            return
        data = self.db.get_question(ids[0])
        if not data:
            return
        row = data["row"]
        top = tk.Toplevel(self)
        top.title(f"题目 #{row[0]}")
        top.geometry("920x680")
        top.transient(self)
        meta = ttk.Frame(top, padding=12)
        meta.pack(fill="x")
        ttk.Label(
            meta,
            text=f"{row[11]}｜{row[2]}｜{row[1]}｜{row[12]}｜难度{row[13]}/5｜价值{row[14]}/5",
            style="Title.TLabel",
        ).pack(anchor="w")
        concepts = "、".join([f"{c[0]}({c[1]}, {c[2]})" for c in data["concepts"]])
        ttk.Label(meta, text=f"关联概念：{concepts or '暂无'}", wraplength=860).pack(anchor="w", pady=(6, 0))
        text = tk.Text(top, wrap="word", font=("Microsoft YaHei UI", 11), undo=False)
        text.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        body = f"题干\n{row[8]}\n\n答案/解析\n{row[9] or '暂无'}"
        text.insert("1.0", body)
        text.configure(state="disabled")

    def feedback_question(self, feedback_type: str) -> None:
        ids = self.selected_question_ids()
        if not ids:
            messagebox.showinfo("提示", "请先选择题目。")
            return
        comment = ""
        if feedback_type in {"wrong", "stuck", "bad_or_obscure"}:
            comment = simpledialog.askstring("反馈", "可选：写下原因，方便以后规避或加强。", parent=self) or ""
        for qid in ids:
            self.db.add_question_feedback(qid, feedback_type, comment)
        messagebox.showinfo("完成", f"已记录 {len(ids)} 道题反馈：{feedback_type}")

    def show_question_profile(self) -> None:
        summary = self.db.question_profile_summary(
            subject=self.cb_q_subject.get() or "全部学科",
            concept=self.cb_q_concept.get() or "全部概念",
            university=self.cb_q_university.get() or "全部学校",
        )
        types = "\n".join([f"- {name}: {count}" for name, count in summary["types"]]) or "暂无"
        tags = "\n".join([f"- {name}: {count}" for name, count in summary["tags"]]) or "暂无"
        concepts = "\n".join([f"- {name}: {count}" for name, count in summary["concepts"]]) or "暂无"
        messagebox.showinfo(
            "题目画像",
            f"题量：{summary['count']}\n平均难度：{summary['avg_difficulty']}\n平均考试价值：{summary['avg_value']}\n\n"
            f"题型分布：\n{types}\n\n高频命题标签：\n{tags}\n\n高频概念：\n{concepts}",
        )

    def current_question_subject_concept(self) -> tuple[str, str] | None:
        subject = self.cb_q_subject.get() if hasattr(self, "cb_q_subject") else ""
        concept = self.cb_q_concept.get() if hasattr(self, "cb_q_concept") else ""
        if subject in {"", "全部学科"} or concept in {"", "全部概念"}:
            ids = self.selected_question_ids()
            if ids:
                data = self.db.get_question(ids[0])
                if data:
                    if subject in {"", "全部学科"}:
                        subject = data["row"][11]
                    if concept in {"", "全部概念"} and data["concepts"]:
                        concept = data["concepts"][0][0]
        if subject in {"", "全部学科"} or concept in {"", "全部概念"}:
            messagebox.showinfo("提示", "请先选择一个具体学科和概念。")
            return None
        return subject, concept

    def selected_question_engine(self) -> str | None:
        engine_name = self.cb_q_engine.get() if hasattr(self, "cb_q_engine") else ""
        return None if not engine_name or engine_name in {"跟随当前默认"} else engine_name

    def relation_engine_name(self) -> str:
        return self.selected_question_engine() or "default"

    @staticmethod
    def parse_ai_json(text: str) -> dict[str, object]:
        raw = text.strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            raw = raw.replace("json\n", "", 1).replace("JSON\n", "", 1)
        start, end = raw.find("{"), raw.rfind("}")
        if start >= 0 and end > start:
            raw = raw[start : end + 1]
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("AI 返回的不是 JSON 对象")
        return data

    def selected_style_features(self, subject: str) -> str:
        choice = self.cb_q_style.get() if hasattr(self, "cb_q_style") else "自动风格"
        if choice == "不固定风格":
            return ""
        university = "" if choice == "自动风格" else choice
        pool = self.db.style_feature_pool(subject, university=university)
        if not pool and university:
            pool = self.db.style_feature_pool(subject, university="")
        tags = [name for name, _count in pool]
        return "、".join(tags)

    def style_feature_candidates(self, subject: str, style_source: str) -> list[dict[str, object]]:
        if style_source == "不固定风格":
            return []
        university = "" if style_source == "自动风格" else style_source
        pool = self.db.style_feature_pool(subject, university=university)
        if not pool and university:
            pool = self.db.style_feature_pool(subject, university="")
        return [{"name": name, "question_count": int(count or 0)} for name, count in pool if name]

    def show_relation_overview(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        engine_key = self.relation_engine_name()
        overview = self.db.relation_overview(subject, concept, engine_name=engine_key)
        top = tk.Toplevel(self)
        top.title(f"关系/标签库：{concept} - {engine_key}")
        top.geometry("980x680")
        top.transient(self)
        nb = ttk.Notebook(top)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        def make_tab(name: str, rows: list[dict[str, object]], columns: tuple[str, ...]):
            frame = ttk.Frame(nb, padding=8)
            nb.add(frame, text=name)
            tree = ttk.Treeview(frame, columns=columns, show="headings")
            headers = {"rank": "排名", "name": "名称", "score": "相关度", "usage": "已用次数", "reason": "理由"}
            widths = {"rank": 60, "name": 300, "score": 80, "usage": 90, "reason": 420}
            for col in columns:
                tree.heading(col, text=headers.get(col, col))
                tree.column(col, width=widths.get(col, 120), anchor="w")
            tree.pack(fill="both", expand=True)
            for row in rows:
                tree.insert("", "end", values=[row.get(col, "") for col in columns])

        for group in ("strong", "weak"):
            data = overview[group]
            make_tab(f"{group} 考点", data["concepts"], ("rank", "name", "score", "usage", "reason"))
            make_tab(f"{group} 考法", data["methods"], ("rank", "name", "score", "usage", "reason"))
        style_frame = ttk.Frame(nb, padding=8)
        nb.add(style_frame, text="风格")
        style_tree = ttk.Treeview(style_frame, columns=("name", "usage"), show="headings")
        style_tree.heading("name", text="风格标签")
        style_tree.heading("usage", text="题库出现次数")
        style_tree.column("name", width=420)
        style_tree.column("usage", width=120)
        style_tree.pack(fill="both", expand=True)
        styles = overview["styles"] or [("暂无", 0)]
        for name, count in styles:
            style_tree.insert("", "end", values=(name, count))
        legal_frame = ttk.Frame(nb, padding=8)
        nb.add(legal_frame, text="合法标签")
        legal_tree = ttk.Treeview(legal_frame, columns=("group", "tag", "confidence", "source", "reason"), show="headings")
        legal_headers = {"group": "分组", "tag": "标签", "confidence": "置信度", "source": "来源", "reason": "理由"}
        legal_widths = {"group": 150, "tag": 260, "confidence": 80, "source": 90, "reason": 420}
        for col in ("group", "tag", "confidence", "source", "reason"):
            legal_tree.heading(col, text=legal_headers[col])
            legal_tree.column(col, width=legal_widths[col], anchor="w")
        legal_tree.pack(fill="both", expand=True)
        legal_rows, legal_engine = self.db.concept_legal_tag_rows(subject, concept, engine_name=engine_key)
        for group, tag, confidence, reason, source in legal_rows:
            legal_tree.insert("", "end", values=(group, tag, f"{confidence:.2f}", source, reason))
        if not legal_rows:
            legal_tree.insert("", "end", values=("提示", "尚未初始化合法标签池", "", engine_key, ""))

    def global_tag_candidates_for_planner(self, subject: str) -> dict[str, list[dict[str, object]]]:
        groups = ["tricks", "reasoning_patterns", "difficulty_drivers", "variation_axes", "style_features"]
        result: dict[str, list[dict[str, object]]] = {group: [] for group in groups}
        for group, tag, count in self.db.profile_tag_pool(subject, concept="", tag_groups=groups, limit=None):
            result.setdefault(group, []).append({"tag": tag, "question_count": count})
        return result

    def initialize_concept_legal_tags(
        self,
        subject: str,
        concept: str,
        engine_key: str,
        ai_engine: str | None,
        force: bool = False,
    ) -> dict[str, object]:
        existing, used_engine = self.db.concept_legal_tag_rows(subject, concept, engine_name=engine_key)
        if existing and not force:
            return {"saved": len(existing), "errors": [], "skipped": True, "engine": used_engine}
        candidates = self.global_tag_candidates_for_planner(subject)
        if not any(candidates.values()):
            raise ValueError("当前学科还没有 profile_tags 标签池，请先导入题库 JSON。")
        examples = self.db.concept_source_examples(subject, concept, limit=3)
        retry_error = ""
        last_report: dict[str, object] = {"saved": 0, "errors": []}
        for _attempt in range(3):
            prompt = AIPrompts.concept_legal_tag_initializer(subject, concept, candidates, examples, retry_error=retry_error)
            data = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
            report = self.db.save_concept_legal_tags(subject, concept, data, engine_name=engine_key)
            last_report = report
            if int(report.get("saved", 0) or 0) > 0:
                report["skipped"] = False
                report["engine"] = engine_key
                return report
            retry_error = "；".join(report.get("errors", [])[:8]) or "没有保存任何合法标签"
        return {**last_report, "skipped": False, "engine": engine_key}

    def init_legal_tags_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        engine_key = self.relation_engine_name()
        ai_engine = self.selected_question_engine()
        if not messagebox.askyesno(
            "初始化合法标签池",
            f"为【{concept}】初始化 tricks / reasoning / variation / style 合法标签池\n\n"
            f"标签池引擎：{engine_key}\nAI 会被限制在当前学科已有标签字典内选择。\n\n继续吗？",
            parent=self,
        ):
            return

        def job():
            return self.initialize_concept_legal_tags(subject, concept, engine_key, ai_engine, force=True)

        def done(report):
            msg = f"已初始化合法标签 {report.get('saved', 0)} 条"
            if report.get("errors"):
                msg += "\n\n被拦截项目：\n" + "\n".join(report["errors"][:8])
            messagebox.showinfo("初始化完成", msg)

        self.run_bg(f"正在初始化【{concept}】合法标签池...", job, on_success=done)

    def manual_relation_training_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        top = tk.Toplevel(self)
        top.title(f"手动组合出题：{concept}")
        top.geometry("680x440")
        top.transient(self)
        body = ttk.Frame(top, padding=16)
        body.pack(fill="both", expand=True)

        group_var = tk.StringVar(value="strong")
        concept_var = tk.StringVar(value="算法自由选择")
        method_var = tk.StringVar(value="算法自由选择")
        style_var = tk.StringVar(value=self.cb_q_style.get() if hasattr(self, "cb_q_style") else "自动风格")
        style_tag_var = tk.StringVar(value="Planner自由选择")

        ttk.Label(body, text="关系组").grid(row=0, column=0, sticky="w", pady=6)
        cb_group = ttk.Combobox(body, textvariable=group_var, values=["strong", "weak"], state="readonly", width=18)
        cb_group.grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="副考点").grid(row=1, column=0, sticky="w", pady=6)
        cb_concept = ttk.Combobox(body, textvariable=concept_var, state="readonly", width=48)
        cb_concept.grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="考法").grid(row=2, column=0, sticky="w", pady=6)
        cb_method = ttk.Combobox(body, textvariable=method_var, state="readonly", width=48)
        cb_method.grid(row=2, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="风格来源").grid(row=3, column=0, sticky="w", pady=6)
        cb_style = ttk.Combobox(body, textvariable=style_var, state="readonly", width=48)
        cb_style.grid(row=3, column=1, sticky="ew", pady=6)
        ttk.Label(body, text="具体风格标签").grid(row=4, column=0, sticky="w", pady=6)
        cb_style_tag = ttk.Combobox(body, textvariable=style_tag_var, state="readonly", width=48)
        cb_style_tag.grid(row=4, column=1, sticky="ew", pady=6)
        info = ttk.Label(body, text="", style="Subtle.TLabel", wraplength=560)
        info.grid(row=5, column=0, columnspan=2, sticky="ew", pady=8)
        body.columnconfigure(1, weight=1)

        def refresh_options(*_args):
            group = group_var.get()
            engine_key = self.relation_engine_name()
            concepts, methods = self.db.get_relation_rows(subject, concept, group, engine_name=engine_key)
            concept_values = ["算法自由选择"] + [f"{r[0]}    已出题 {self.db.generation_count(subject, concept, related_concept=r[0], relation_group=group, engine_name=engine_key)} 次" for r in concepts]
            method_values = ["算法自由选择"] + [f"{r[0]}    已出题 {self.db.generation_count(subject, concept, method_tag=r[0], relation_group=group, engine_name=engine_key)} 次" for r in methods]
            cb_concept["values"] = concept_values
            cb_method["values"] = method_values
            if concept_var.get() not in concept_values:
                concept_var.set("算法自由选择")
            if method_var.get() not in method_values:
                method_var.set("算法自由选择")
            style_values = ["不固定风格", "自动风格"] + self.db.question_style_sources(subject)
            cb_style["values"] = style_values
            if style_var.get() not in style_values:
                style_var.set("自动风格")
            tag_rows = self.style_feature_candidates(subject, style_var.get())
            tag_values = ["Planner自由选择"] + [f"{row['name']}    题库出现 {row['question_count']} 次" for row in tag_rows]
            cb_style_tag["values"] = tag_values
            if style_tag_var.get() not in tag_values:
                style_tag_var.set("Planner自由选择")
            info.config(text=f"当前 {group}：{len(concepts)} 个副考点，{len(methods)} 个考法，{len(tag_rows)} 个风格标签。未手动选择的项目会交给 Planner 软决策。")

        def clean_choice(value: str) -> str:
            return "" if value == "算法自由选择" else value.split("    已出题 ")[0]

        def clean_style_choice(value: str) -> str:
            return "" if value == "Planner自由选择" else value.split("    题库出现 ")[0]

        def do_generate():
            if hasattr(self, "cb_q_style"):
                self.cb_q_style.set(style_var.get())
            group = group_var.get()
            bp = {
                "subject": subject,
                "base_concept": concept,
                "relation_group": group,
                "related_concept": clean_choice(concept_var.get()),
                "method_tag": clean_choice(method_var.get()),
            }
            bp["style_source"] = style_var.get()
            fixed_style = clean_style_choice(style_tag_var.get())
            if fixed_style:
                bp["fixed_style_features"] = [fixed_style]
            top.destroy()
            self.generate_relation_training_batch([(group, 1)], manual_blueprints=[bp])

        cb_group.bind("<<ComboboxSelected>>", refresh_options)
        cb_style.bind("<<ComboboxSelected>>", refresh_options)
        refresh_options()
        ttk.Button(body, text="生成训练题", style="Accent.TButton", command=do_generate).grid(row=6, column=1, sticky="e", pady=14)

    def build_concept_relations_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        ai_engine = self.selected_question_engine()
        relation_engine = self.relation_engine_name()

        def job():
            seed = self.db.relation_seed_profile(subject, concept)
            if not seed["candidate_concepts"]:
                raise ValueError("当前考点没有可用于建立关系图的候选数据。")
            prompt = AIPrompts.concept_relation_ranker(
                subject=subject,
                base_concept=concept,
                candidate_concepts=seed["candidate_concepts"],
                candidate_methods=seed["candidate_methods"],
                profile=seed["local_profile"],
            )
            text = self.ai_tutor.chat(prompt, engine_name=ai_engine)
            data = self.parse_ai_json(text)
            report = self.db.save_concept_relation_ai_result(subject, concept, data, engine_name=relation_engine)
            try:
                self.initialize_concept_legal_tags(subject, concept, relation_engine, ai_engine, force=False)
            except Exception:
                pass
            return report

        def done(report):
            msg = f"已保存关系 {report['saved']} 条"
            if report["errors"]:
                msg += "\n\nAI 返回中有不合规项目，已自动拦截：\n" + "\n".join(report["errors"][:8])
            messagebox.showinfo("关系图完成", msg)

        self.run_bg(f"正在为【{concept}】建立强/弱相关关系图...", job, on_success=done)

    def insert_concept_relation_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, base_concept = target
        candidates = [c for c in self.db.question_concept_names(subject) if c != base_concept]
        if not candidates:
            messagebox.showinfo("提示", "请先选择一个具体学科和概念。")
            return
        new_concept = simpledialog.askstring("插入新考点", "输入要插入当前关系图的考点名（必须已存在于题库）：", parent=self)
        if not new_concept:
            return
        new_concept = new_concept.strip()
        if new_concept not in candidates:
            messagebox.showwarning("提示", "新考点必须已存在于题库 JSON。")
            return
        group = simpledialog.askstring("关系组", "输入 strong 或 weak", initialvalue="strong", parent=self) or "strong"
        group = group.strip().lower()
        if group not in {"strong", "weak"}:
            messagebox.showwarning("提示", "关系组只能是 strong 或 weak。")
            return
        engine_key = self.relation_engine_name()
        ordered = [r[0] for r in self.db.get_relation_rows(subject, base_concept, group, engine_name=engine_key)[0]]
        if not ordered:
            messagebox.showinfo("提示", "当前考点不存在关系库，请先建立关系图。")
            return
        ai_engine = self.selected_question_engine()

        def job():
            prompt = AIPrompts.concept_relation_inserter(subject, base_concept, new_concept, group, ordered)
            text = self.ai_tutor.chat(prompt, engine_name=ai_engine)
            data = self.parse_ai_json(text)
            report = self.db.insert_related_concept_after(
                subject=subject,
                base_concept=base_concept,
                new_concept=new_concept,
                relation_group=group,
                after_concept=str(data.get("after_concept", "")).strip(),
                before_concept=str(data.get("before_concept", "")).strip(),
                score=float(data.get("score", 0.5) or 0.5),
                reason=str(data.get("reason", "")),
                engine_name=engine_key,
            )
            return report

        def done(report):
            if report.get("ok"):
                messagebox.showinfo("完成", f"已将【{new_concept}】插入 {group} 关系图第 {report['rank']} 位")
            else:
                messagebox.showwarning("失败", report.get("error", "AI 没有返回可用结果。"))

        self.run_bg(f"正在判断【{new_concept}】在【{base_concept}】关系图中的位置...", job, on_success=done)

    def sync_new_concept_relations_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, new_concept = target
        engine_key = self.relation_engine_name()
        ai_engine = self.selected_question_engine()
        known_concepts = self.db.question_concept_names(subject)
        if new_concept not in known_concepts:
            messagebox.showwarning("提示", "请先在当前学科导入题库 JSON。")
            return
        base_concepts = [c for c in self.db.relation_base_concepts(subject, engine_name=engine_key) if c != new_concept]
        call_hint = max(1, len(base_concepts) * 2 + 1)
        if not messagebox.askyesno(
            "同步新考点",
            f"【{subject}】下已有关系库。\n\n将为缺失项执行同步。\n"
            f"关系库引擎：{engine_key}\n预计最多调用 AI {call_hint} 次。\n\n"
            "继续同步缺失的 strong/weak 关系吗？",
            parent=self,
        ):
            return

        def build_own_graph() -> dict[str, object] | None:
            existing_strong = self.db.get_relation_rows(subject, new_concept, "strong", engine_name=engine_key)[0]
            existing_weak = self.db.get_relation_rows(subject, new_concept, "weak", engine_name=engine_key)[0]
            if existing_strong or existing_weak:
                return None
            seed = self.db.relation_seed_profile(subject, new_concept)
            if not seed["candidate_concepts"]:
                raise ValueError("当前学科下候选考点不足，至少需要导入多个考点。")
            prompt = AIPrompts.concept_relation_ranker(
                subject=subject,
                base_concept=new_concept,
                candidate_concepts=seed["candidate_concepts"],
                candidate_methods=seed["candidate_methods"],
                profile=seed["local_profile"],
            )
            data = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
            report = self.db.save_concept_relation_ai_result(subject, new_concept, data, engine_name=engine_key)
            try:
                self.initialize_concept_legal_tags(subject, new_concept, engine_key, ai_engine, force=False)
            except Exception:
                pass
            return report

        def job():
            own_report = build_own_graph()
            refreshed_bases = [c for c in self.db.relation_base_concepts(subject, engine_name=engine_key) if c != new_concept]
            synced: list[str] = []
            skipped: list[str] = []
            errors: list[str] = []
            for base_concept in refreshed_bases:
                for group in ("strong", "weak"):
                    ordered = [r[0] for r in self.db.get_relation_rows(subject, base_concept, group, engine_name=engine_key)[0]]
                    if not ordered:
                        skipped.append(f"{base_concept}/{group}: 空关系图")
                        continue
                    if new_concept in ordered:
                        skipped.append(f"{base_concept}/{group}: 已存在")
                        continue
                    try:
                        prompt = AIPrompts.concept_relation_inserter(subject, base_concept, new_concept, group, ordered)
                        data = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
                        report = self.db.insert_related_concept_after(
                            subject=subject,
                            base_concept=base_concept,
                            new_concept=new_concept,
                            relation_group=group,
                            after_concept=str(data.get("after_concept", "")).strip(),
                            before_concept=str(data.get("before_concept", "")).strip(),
                            score=float(data.get("score", 0.5) or 0.5),
                            reason=str(data.get("reason", "")),
                            engine_name=engine_key,
                        )
                        if report.get("ok"):
                            synced.append(f"{base_concept}/{group}: 插入第 {report['rank']} 位")
                        else:
                            errors.append(f"{base_concept}/{group}: {report.get('error', '插入失败')}")
                    except Exception as exc:
                        errors.append(f"{base_concept}/{group}: {exc}")
            return own_report, synced, skipped, errors

        def done(result):
            own_report, synced, skipped, errors = result
            lines = [
                f"关系库引擎：{engine_key}",
                f"自建关系：{'强/弱 ' + str(own_report.get('saved', 0)) + ' 条' if own_report else '无需自建'}",
                f"成功插入：{len(synced)} 条",
                f"跳过：{len(skipped)} 条",
                f"失败：{len(errors)} 条",
            ]
            if synced:
                lines.append("\n成功示例：\n" + "\n".join(synced[:8]))
            if errors:
                lines.append("\n失败示例：\n" + "\n".join(errors[:8]))
            messagebox.showinfo("同步完成", "\n".join(lines))

        self.run_bg(f"正在把【{new_concept}】同步到【{subject}】关系库...", job, on_success=done)

    def sync_subject_relation_gaps_gui(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, _concept = target
        engine_key = self.relation_engine_name()
        ai_engine = self.selected_question_engine()
        all_concepts = self.db.question_concept_names(subject)
        existing_bases = set(self.db.relation_base_concepts(subject, engine_name=engine_key))
        missing = [c for c in all_concepts if c not in existing_bases]
        if not missing:
            messagebox.showinfo("提示", f"【{subject}】当前没有检测到缺失关系库的新考点。")
            return
        call_hint = len(missing) + max(0, len(existing_bases)) * 2 * len(missing)
        if not messagebox.askyesno(
            "同步本学科缺口",
            f"检测到 {len(missing)} 个还没有关系库的考点。\n\n"
            f"关系库引擎：{engine_key}\n预计最多调用 AI {call_hint} 次，数量多时会比较慢。\n\n"
            "继续一键初始化并插入全学科已有关系表吗？",
            parent=self,
        ):
            return

        def build_graph(concept: str) -> dict[str, object]:
            seed = self.db.relation_seed_profile(subject, concept)
            if not seed["candidate_concepts"]:
                raise ValueError("当前学科下候选考点不足，至少需要导入多个考点。")
            prompt = AIPrompts.concept_relation_ranker(
                subject=subject,
                base_concept=concept,
                candidate_concepts=seed["candidate_concepts"],
                candidate_methods=seed["candidate_methods"],
                profile=seed["local_profile"],
            )
            data = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
            report = self.db.save_concept_relation_ai_result(subject, concept, data, engine_name=engine_key)
            try:
                self.initialize_concept_legal_tags(subject, concept, engine_key, ai_engine, force=False)
            except Exception:
                pass
            return report

        def insert_into_existing(new_concept: str) -> tuple[list[str], list[str], list[str]]:
            synced: list[str] = []
            skipped: list[str] = []
            errors: list[str] = []
            base_concepts = [c for c in self.db.relation_base_concepts(subject, engine_name=engine_key) if c != new_concept]
            for base_concept in base_concepts:
                for group in ("strong", "weak"):
                    ordered = [r[0] for r in self.db.get_relation_rows(subject, base_concept, group, engine_name=engine_key)[0]]
                    if not ordered or new_concept in ordered:
                        skipped.append(f"{new_concept} -> {base_concept}/{group}")
                        continue
                    try:
                        prompt = AIPrompts.concept_relation_inserter(subject, base_concept, new_concept, group, ordered)
                        data = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
                        report = self.db.insert_related_concept_after(
                            subject=subject,
                            base_concept=base_concept,
                            new_concept=new_concept,
                            relation_group=group,
                            after_concept=str(data.get("after_concept", "")).strip(),
                            before_concept=str(data.get("before_concept", "")).strip(),
                            score=float(data.get("score", 0.5) or 0.5),
                            reason=str(data.get("reason", "")),
                            engine_name=engine_key,
                        )
                        if report.get("ok"):
                            synced.append(f"{new_concept} -> {base_concept}/{group}: 插入第 {report['rank']} 位")
                        else:
                            errors.append(f"{new_concept} -> {base_concept}/{group}: {report.get('error', '插入失败')}")
                    except Exception as exc:
                        errors.append(f"{new_concept} -> {base_concept}/{group}: {exc}")
            return synced, skipped, errors

        def job():
            built: list[str] = []
            synced_all: list[str] = []
            skipped_all: list[str] = []
            errors_all: list[str] = []
            for concept in missing:
                try:
                    report = build_graph(concept)
                    built.append(f"{concept}: {report.get('saved', 0)} 条")
                except Exception as exc:
                    errors_all.append(f"{concept}: 建图失败：{exc}")
                    continue
                synced, skipped, errors = insert_into_existing(concept)
                synced_all.extend(synced)
                skipped_all.extend(skipped)
                errors_all.extend(errors)
            return built, synced_all, skipped_all, errors_all

        def done(result):
            built, synced, skipped, errors = result
            lines = [
                f"关系库引擎：{engine_key}",
                f"新建关系库：{len(built)} 条",
                f"成功插入：{len(synced)} 条",
                f"跳过：{len(skipped)} 条",
                f"失败：{len(errors)} 条",
            ]
            if built:
                lines.append("\n新建示例：\n" + "\n".join(built[:8]))
            if errors:
                lines.append("\n失败示例：\n" + "\n".join(errors[:8]))
            messagebox.showinfo("同步完成", "\n".join(lines))

        self.run_bg(f"正在同步【{subject}】缺失关系库...", job, on_success=done)

    def planner_candidate_pool(
        self,
        subject: str,
        concept: str,
        group: str,
        relation_engine: str,
        style_source: str,
    ) -> tuple[dict[str, object], str]:
        concepts, methods, used_engine = self.db.get_relation_rows_with_fallback(subject, concept, group, engine_name=relation_engine)
        related = [
            {
                "name": row[0],
                "relation_score": float(row[3] or 0),
                "rank": int(row[2] or 0),
                "usage_count": self.db.generation_count(subject, concept, related_concept=row[0], relation_group=group, engine_name=used_engine),
                "reason": row[4] or "",
            }
            for row in concepts[:12]
        ]
        method_names: dict[str, dict[str, object]] = {}
        for row in methods[:14]:
            method_names[row[0]] = {
                "name": row[0],
                "relation_score": float(row[3] or 0),
                "rank": int(row[2] or 0),
                "usage_count": self.db.generation_count(subject, concept, method_tag=row[0], relation_group=group, engine_name=used_engine),
                "reason": row[4] or "",
            }
        for tag_group, tag, count in self.db.profile_tag_pool(subject, concept=concept, tag_groups=["tricks"], limit=12):
            method_names.setdefault(
                tag,
                {"name": tag, "relation_score": 0.55, "rank": 99, "usage_count": self.db.generation_count(subject, concept, method_tag=tag, relation_group=group, engine_name=used_engine), "reason": f"{tag_group} 本地题库出现 {count} 次"},
            )
        legal_rows, legal_engine = self.db.concept_legal_tag_rows(subject, concept, engine_name=relation_engine)
        for tag_group, tag, confidence, reason, _source in legal_rows:
            if tag_group == "tricks":
                method_names.setdefault(
                    tag,
                    {
                        "name": tag,
                        "relation_score": confidence,
                        "rank": 60,
                        "usage_count": self.db.generation_count(subject, concept, method_tag=tag, relation_group=group, engine_name=legal_engine),
                        "reason": reason or "合法标签",
                    },
                )
        reasoning = [
            {"name": tag, "question_count": count}
            for _grp, tag, count in self.db.profile_tag_pool(subject, concept=concept, tag_groups=["reasoning_patterns"], limit=16)
        ]
        variations = [
            {"name": tag, "question_count": count}
            for _grp, tag, count in self.db.profile_tag_pool(subject, concept=concept, tag_groups=["variation_axes", "difficulty_drivers"], limit=20)
        ]
        if legal_rows:
            legal_reasoning = [
                {"name": tag, "question_count": max(1, round(confidence * 10)), "reason": reason}
                for tag_group, tag, confidence, reason, _source in legal_rows
                if tag_group == "reasoning_patterns"
            ]
            legal_variations = [
                {"name": tag, "question_count": max(1, round(confidence * 10)), "reason": reason}
                for tag_group, tag, confidence, reason, _source in legal_rows
                if tag_group in {"variation_axes", "difficulty_drivers"}
            ]
            reasoning = legal_reasoning or reasoning
            variations = legal_variations or variations
        styles = self.style_feature_candidates(subject, style_source)
        legal_styles = [
            {"name": tag, "question_count": max(1, round(confidence * 10)), "reason": reason}
            for tag_group, tag, confidence, reason, _source in legal_rows
            if tag_group == "style_features"
        ]
        if style_source == "自动风格" and legal_styles:
            styles = legal_styles
        return {
            "related_concepts": related,
            "method_tags": list(method_names.values())[:18],
            "reasoning_patterns": reasoning,
            "variation_axes": variations,
            "style_features": styles,
        }, used_engine

    def validate_planner_choice(self, choice: dict[str, object], candidates: dict[str, object], fixed: dict[str, str]) -> dict[str, object]:
        def names(key: str) -> set[str]:
            return {str(item.get("name", "")) for item in candidates.get(key, []) if isinstance(item, dict)}

        related_allowed = names("related_concepts")
        method_allowed = names("method_tags")
        reasoning_allowed = names("reasoning_patterns")
        variation_allowed = names("variation_axes")
        style_allowed = names("style_features")

        related = str(choice.get("related_concept") or fixed.get("related_concept") or "").strip()
        method = str(choice.get("method_tag") or fixed.get("method_tag") or "").strip()
        if fixed.get("related_concept"):
            related = fixed["related_concept"]
        if fixed.get("method_tag"):
            method = fixed["method_tag"]
        if not related or related not in related_allowed:
            raise ValueError(f"related_concept 非法或为空：{related}")
        if method and method not in method_allowed:
            raise ValueError(f"method_tag 不在候选池：{method}")

        def clean_array(key: str, allowed: set[str]) -> list[str]:
            raw = choice.get(key, [])
            if isinstance(raw, str):
                raw = [raw]
            if not isinstance(raw, list):
                raise ValueError(f"{key} 必须是数组")
            cleaned = []
            for item in raw:
                name = str(item).strip()
                if not name:
                    continue
                if name not in allowed:
                    raise ValueError(f"{key} 出现非法标签：{name}")
                if name not in cleaned:
                    cleaned.append(name)
            return cleaned

        fixed_styles = [s for s in str(fixed.get("style_features", "")).split("、") if s]
        styles = fixed_styles or clean_array("style_features", style_allowed)
        for style in styles:
            if style_allowed and style not in style_allowed:
                raise ValueError(f"style_features 出现非法标签：{style}")
        return {
            "related_concept": related,
            "method_tag": method,
            "reasoning_patterns": clean_array("reasoning_patterns", reasoning_allowed),
            "variation_axes": clean_array("variation_axes", variation_allowed),
            "style_features": styles,
            "planner_reason": str(choice.get("planner_reason", ""))[:300],
        }

    def local_planner_fallback(self, candidates: dict[str, object], fixed: dict[str, str]) -> dict[str, object]:
        def best(items: list[dict[str, object]]) -> str:
            if not items:
                return ""
            ranked = sorted(
                items,
                key=lambda item: (float(item.get("usage_count", 0) or 0), -float(item.get("relation_score", item.get("question_count", 0)) or 0), int(item.get("rank", 99) or 99)),
            )
            return str(ranked[0].get("name", ""))

        related = fixed.get("related_concept") or best(candidates.get("related_concepts", []))
        method = fixed.get("method_tag") or best(candidates.get("method_tags", []))
        styles = [s for s in str(fixed.get("style_features", "")).split("、") if s]
        if not styles:
            styles = [str(item.get("name", "")) for item in candidates.get("style_features", [])[:6] if item.get("name")]
        return {
            "related_concept": related,
            "method_tag": method,
            "reasoning_patterns": [str(item.get("name", "")) for item in candidates.get("reasoning_patterns", [])[:3] if item.get("name")],
            "variation_axes": [str(item.get("name", "")) for item in candidates.get("variation_axes", [])[:3] if item.get("name")],
            "style_features": styles,
            "planner_reason": "本地回退：按低使用次数和高相关度选择候选标签。",
        }

    def plan_training_blueprint(
        self,
        subject: str,
        concept: str,
        group: str,
        relation_engine: str,
        style_source: str,
        ai_engine: str | None,
        fixed_related: str = "",
        fixed_method: str = "",
        fixed_styles: list[str] | None = None,
    ) -> dict[str, object] | None:
        try:
            self.initialize_concept_legal_tags(subject, concept, relation_engine, ai_engine, force=False)
        except Exception:
            pass
        candidates, used_relation_engine = self.planner_candidate_pool(subject, concept, group, relation_engine, style_source)
        if not candidates["related_concepts"]:
            return None
        fixed = {
            "related_concept": fixed_related,
            "method_tag": fixed_method,
            "style_features": "、".join(fixed_styles or []),
        }
        retry_error = ""
        for _attempt in range(3):
            try:
                prompt = AIPrompts.relation_planner(subject, concept, group, candidates, fixed, retry_error=retry_error)
                choice = self.parse_ai_json(self.ai_tutor.chat(prompt, engine_name=ai_engine))
                selected = self.validate_planner_choice(choice, candidates, fixed)
                break
            except Exception as exc:
                retry_error = str(exc)
        else:
            selected = self.local_planner_fallback(candidates, fixed)
            selected = self.validate_planner_choice(selected, candidates, fixed)

        relation_score = next((float(item.get("relation_score", 0.5) or 0.5) for item in candidates["related_concepts"] if item.get("name") == selected["related_concept"]), 0.5)
        return {
            "subject": subject,
            "base_concept": concept,
            "related_concept": selected["related_concept"],
            "method_tag": selected["method_tag"],
            "relation_group": group,
            "relation_score": relation_score,
            "selection_score": relation_score,
            "reason": selected["planner_reason"],
            "reasoning_patterns": selected["reasoning_patterns"],
            "variation_axes": selected["variation_axes"],
            "style_features": selected["style_features"],
            "relation_engine_used": used_relation_engine,
        }

    def ensure_relation_ready(self, subject: str, concept: str, group: str) -> bool:
        concepts, _methods, used_engine = self.db.get_relation_rows_with_fallback(subject, concept, group, engine_name=self.relation_engine_name())
        if concepts:
            return True
        messagebox.showinfo("提示", f"【{concept}】还没有 {group} 关系图，请先点击“为当前考点建立/刷新关系图”。当前查询引擎：{used_engine}")
        return False

    def generate_mixed_relation_training(self) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        if not self.ensure_relation_ready(subject, concept, "strong") or not self.ensure_relation_ready(subject, concept, "weak"):
            return
        self.generate_relation_training_batch([("strong", 2), ("weak", 2)])

    def generate_relation_training(self, group: str, count: int = 2) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        if not self.ensure_relation_ready(subject, concept, group):
            return
        self.generate_relation_training_batch([(group, count)])

    def generate_relation_training_batch(self, plan: list[tuple[str, int]], manual_blueprints: list[dict[str, object]] | None = None) -> None:
        target = self.current_question_subject_concept()
        if not target:
            return
        subject, concept = target
        ai_engine = self.selected_question_engine()
        relation_engine = self.relation_engine_name()
        style_source = self.cb_q_style.get() if hasattr(self, "cb_q_style") else "自动风格"
        protect_real = self.var_protect_real.get() if hasattr(self, "var_protect_real") else True

        def job():
            engine_name = ai_engine
            engine_label = engine_name or self.config_store.current_engine_name
            made: list[Path] = []
            errors: list[str] = []
            folder = data_dir() / "QuestionBank_Generated" / safe_name(subject)
            batches: list[tuple[list[dict[str, object]], str]] = []
            if manual_blueprints:
                batches = [(manual_blueprints, "manual")]
            else:
                for group, count in plan:
                    planned = []
                    for _ in range(count):
                        bp = self.plan_training_blueprint(subject, concept, group, relation_engine, style_source, ai_engine)
                        if bp:
                            planned.append(bp)
                    batches.append((planned, group))
            for blueprints, group in batches:
                for bp in blueprints:
                    try:
                        real_group = str(bp.get("relation_group") or group)
                        if "style_features" not in bp or "reasoning_patterns" not in bp or "variation_axes" not in bp:
                            bp = self.plan_training_blueprint(
                                subject,
                                concept,
                                real_group,
                                relation_engine,
                                str(bp.get("style_source") or style_source),
                                ai_engine,
                                fixed_related=str(bp.get("related_concept", "")),
                                fixed_method=str(bp.get("method_tag", "")),
                                fixed_styles=list(bp.get("fixed_style_features", []) or []),
                            ) or bp
                        source = self.db.source_question_for_blueprint(
                            subject,
                            concept,
                            str(bp.get("related_concept", "")),
                            protect_real=protect_real,
                        )
                        if not source:
                            errors.append(f"{bp.get('related_concept', '')}: 找不到可用参考题")
                            continue
                        row = source["row"]
                        profile_tags = "、".join([f"{g}:{t}" for g, t in source["tags"]]) or "暂无"
                        planner_tags = []
                        if bp.get("reasoning_patterns"):
                            planner_tags.append("reasoning_patterns:" + "、".join(bp.get("reasoning_patterns", [])))
                        if bp.get("variation_axes"):
                            planner_tags.append("variation_axes:" + "、".join(bp.get("variation_axes", [])))
                        if planner_tags:
                            profile_tags = profile_tags + "、" + "、".join(planner_tags)
                        style_features = "、".join(bp.get("style_features", []) or [])
                        result = self.ai_tutor.chat(
                            AIPrompts.relation_blueprint_question(
                                source_content=row[8],
                                subject=subject,
                                base_concept=concept,
                                related_concept=str(bp.get("related_concept", "")),
                                method_tag=str(bp.get("method_tag", "")),
                                relation_group=real_group,
                                question_type=row[12],
                                difficulty=int(row[13] or 3),
                                exam_value=int(row[14] or 3),
                                profile_tags=profile_tags,
                                style_features=style_features,
                                planner_reason=str(bp.get("reason", "")),
                            ),
                            engine_name=engine_name,
                        )
                        path = write_question_card_html(
                            folder,
                            f"AI关系训练_{safe_name(concept)}_{real_group}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
                            f"{concept} · {bp.get('related_concept', '')} · {real_group}",
                            result,
                            metadata={
                                "学科": subject,
                                "主考点": concept,
                                "副考点": str(bp.get("related_concept", "")),
                                "考法": str(bp.get("method_tag", "")),
                                "关系": real_group,
                                "风格标签": style_features or "无",
                                "Planner": str(bp.get("reason", "")),
                                "出题引擎": engine_label,
                                "参考题": f"#{row[0]}",
                            },
                        )
                        self.db.record_generation_usage(bp, int(row[0]), str(path), row[12], int(row[13] or 3), engine_name=relation_engine)
                        made.append(path)
                    except Exception as exc:
                        errors.append(f"{bp.get('related_concept', '')}/{bp.get('method_tag', '')}: {exc}")
            return made, errors

        def done(paths):
            paths, errors = paths
            if not paths:
                detail = "\n".join(errors[:5])
                messagebox.showwarning("失败", "生成失败：" + (f"\n\n{detail}" if detail else ""))
                return
            tail = ""
            if errors:
                tail = "\n\n部分失败，已跳过：\n" + "\n".join(errors[:4])
            messagebox.showinfo("完成", f"已生成 {len(paths)} 个 HTML 题卡\n\n{paths[0]}{tail}")
            open_file(paths[0])

        self.run_bg(f"正在为【{concept}】生成关系训练题...", job, on_success=done)

    def generate_question_variant(self) -> None:
        ids = self.selected_question_ids()
        if not ids:
            messagebox.showinfo("提示", "请先选择一个考点。")
            return
        data = self.db.get_question(ids[0])
        if not data:
            return
        row = data["row"]
        concepts = "、".join([c[0] for c in data["concepts"]])
        profile_tags = "、".join([f"{g}:{t}" for g, t in data["tags"]]) or "暂无"
        target_concept = self.cb_q_concept.get()
        if not target_concept or target_concept == "全部概念":
            target_concept = data["concepts"][0][0] if data["concepts"] else ""

        def job():
            engine_name = self.cb_q_engine.get()
            if engine_name == "跟随当前默认":
                engine_name = None
            result = self.ai_tutor.chat(
                AIPrompts.question_variant(
                    content=row[8],
                    subject=row[11],
                    concept=target_concept,
                    question_type=row[12],
                    difficulty=int(row[13] or 3),
                    exam_value=int(row[14] or 3),
                    concepts=concepts,
                    profile_tags=profile_tags,
                    university=row[2],
                ),
                engine_name=engine_name,
            )
            folder = data_dir() / "QuestionBank_Generated" / safe_name(row[11])
            engine_label = engine_name or self.config_store.current_engine_name
            path = write_question_card_html(
                folder,
                f"AI改编题_{row[11]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                f"训练题 #{row[0]} 改编题({datetime.now().strftime('%Y-%m-%d %H:%M')}，{engine_label})",
                result,
                metadata={
                    "学科": row[11],
                    "学校风格": row[2],
                    "题型": row[12],
                    "难度": f"{row[13]}/5",
                    "价值": f"{row[14]}/5",
                    "出题引擎": engine_label,
                    "参考题": f"#{row[0]}",
                },
            )
            return result, path

        def done(result):
            _text, path = result
            messagebox.showinfo("完成", f"训练题 HTML 已生成：{path}")
            open_file(path)

        self.run_bg("正在生成训练题...", job, on_success=done)

    # --- 计划调度 ---
    def create_schedule_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(tab, text=" 📅 计划 ")
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(left, text="复习日历", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        self.tr_sch = ttk.Treeview(left, columns=("d", "c"), show="headings", height=25)
        self.tr_sch.heading("d", text="日期")
        self.tr_sch.heading("c", text="任务数")
        self.tr_sch.column("d", width=150)
        self.tr_sch.column("c", width=80)
        self.tr_sch.pack(fill="y")
        self.tr_sch.bind("<<TreeviewSelect>>", self.show_date_tasks)

        right = ttk.Frame(tab)
        right.pack(side="right", fill="both", expand=True)
        bar = ttk.Frame(right)
        bar.pack(fill="x", pady=(0, 8))
        self.lbl_sch = ttk.Label(bar, text="选择日期", style="Title.TLabel")
        self.lbl_sch.pack(side="left")
        ttk.Button(bar, text="智能复习设置", command=self.open_review_settings).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="科目权重", command=self.open_subject_weights).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="今日智能清单", command=self.show_smart_plan).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="复习足迹", command=self.show_review_history).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="4天报告", command=self.show_four_day_report).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="请假/休息", command=self.add_leave_day_gui).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="导入知识点", command=self.import_tasks).pack(side="right")
        self.tr_det = ttk.Treeview(right, columns=("c", "t", "m", "i", "rounds"), show="headings")
        self.tr_det.heading("c", text="知识点")
        self.tr_det.heading("t", text="分类")
        self.tr_det.heading("m", text="分")
        self.tr_det.heading("i", text="重要度")
        self.tr_det.heading("rounds", text="已复习")
        self.tr_det.column("c", width=360)
        self.tr_det.column("t", width=160)
        self.tr_det.column("m", width=60)
        self.tr_det.column("i", width=70)
        self.tr_det.column("rounds", width=70)
        self.tr_det.pack(fill="both", expand=True)
        self.refresh_sch()

    def refresh_sch(self) -> None:
        if not hasattr(self, "tr_sch"):
            return
        for item in self.tr_sch.get_children():
            self.tr_sch.delete(item)
        for row in self.db.schedule_counts():
            self.tr_sch.insert("", "end", values=row)

    def show_date_tasks(self, _event=None) -> None:
        sel = self.tr_sch.selection()
        if not sel:
            return
        selected_date = self.tr_sch.item(sel[0])["values"][0]
        self.lbl_sch.config(text=f"{selected_date} 复习列表")
        for item in self.tr_det.get_children():
            self.tr_det.delete(item)
        for row in self.db.tasks_for_date(str(selected_date)):
            self.tr_det.insert("", "end", values=row)

    def show_smart_plan(self) -> None:
        self.db.rebuild_balanced_schedule(days=10)
        plan = self.db.get_scheduled_plan_for_date(date.today().isoformat())
        counts = self.db.scheduled_counts(days=10)
        today_count = len(plan)
        today_minutes = sum(int(r[15] or 0) for r in plan)
        total_future = sum(int(c[1]) for c in counts)
        self.lbl_sch.config(
            text=f"今日智能清单：{today_count}条 / {today_minutes}分钟，未来10天共{total_future}条"
        )
        for item in self.tr_det.get_children():
            self.tr_det.delete(item)
        for row in plan:
            self.tr_det.insert(
                "",
                "end",
                values=(f"{row[1]}（{row[14]}）", row[7], row[5], row[9], row[18]),
            )

    def show_review_history(self) -> None:
        summary = self.db.get_review_history_summary()
        top = tk.Toplevel(self)
        top.title("复习足迹")
        top.geometry("980x560")
        top.transient(self)
        header = ttk.Frame(top, padding=(14, 12))
        header.pack(fill="x")
        best = "暂无" if not summary["best_day"] else f"{summary['best_day']}（{summary['best_day_count']} 条）"
        ttk.Label(
            header,
            text=f"共复习 {summary['total']} 条，覆盖 {summary['days']} 天，平均得分 {summary['avg_score']}，最佳科目 {best}",
            style="Title.TLabel",
        ).pack(anchor="w")
        cols = ("date", "content", "subject", "score", "prev", "elapsed", "pred", "h_before", "h_after", "plan")
        tree = ttk.Treeview(top, columns=cols, show="headings")
        heads = {
            "date": "日期",
            "content": "知识点",
            "subject": "分类",
            "score": "得分",
            "prev": "上次",
            "elapsed": "间隔",
            "pred": "预测R",
            "h_before": "旧半衰期",
            "h_after": "新半衰期",
            "plan": "计划/完成",
        }
        widths = {
            "date": 100,
            "content": 220,
            "subject": 140,
            "score": 60,
            "prev": 70,
            "elapsed": 60,
            "pred": 70,
            "h_before": 80,
            "h_after": 80,
            "plan": 170,
        }
        for col in cols:
            tree.heading(col, text=heads[col])
            tree.column(col, width=widths[col], anchor="w")
        tree.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        for row in self.db.get_review_history(limit=200):
            planned = f"{row[9] or '-'} / {row[10] or '-'}"
            tree.insert("", "end", values=(row[0], row[1] or "未安排", row[2] or "未分类", row[3], row[4] or "-", row[5], row[6], row[7], row[8], planned))

    def open_review_settings(self) -> None:
        ReviewSettingsDialog(self, self.db, on_saved=lambda: (self.refresh_countdown(), self.refresh_sch(), self.show_smart_plan()))

    def open_subject_weights(self) -> None:
        SubjectWeightsDialog(self, self.db, on_saved=lambda: (self.refresh_lib(), self.show_smart_plan()))

    def add_leave_day_gui(self) -> None:
        leave_date = simpledialog.askstring("请假/休息", "请输入请假日期（YYYY-MM-DD）：", initialvalue=date.today().isoformat(), parent=self)
        if not leave_date:
            return
        try:
            date.fromisoformat(leave_date)
        except ValueError:
            messagebox.showwarning("提示", "请输入日期，格式 YYYY-MM-DD。")
            return
        reason = simpledialog.askstring("请假/休息", "原因（可留空）：", parent=self) or ""
        self.db.add_leave_day(leave_date, reason)
        self.db.rebuild_balanced_schedule(days=10)
        self.refresh_sch()
        messagebox.showinfo("完成", "已按请假/休息日重新平衡复习计划。")

    def show_four_day_report(self) -> None:
        report = self.db.get_recent_report(days=4)
        weak = report["weak_subjects"]
        weak_text = "暂无明显薄弱科目"
        if weak:
            weak_text = "\n".join([f"- {w[0] or '未分类'}：均分 {float(w[1] or 0):.2f}，{w[2]} 条" for w in weak])
        red = ""
        if report["red_light"]:
            red = f"\n\n红灯预警\n{report['red_message']}\n如果继续按当前节奏，考前覆盖可能不足，请考虑增加每日时间或降低低权重科目。"
        adaptive_text = "\n".join([f"- {x}" for x in report.get("adaptive_explanations", [])])
        buckets = report.get("projected_buckets", {})
        bucket_text = "\n".join([f"- {day}: {count} 条" for day, count in list(buckets.items())[:10]])
        text = (
            f"报告区间：{report['start']} 到 {report['end']}\n\n"
            f"执行力分：{report['execution_score']} / 100\n"
            f"记忆健康分：{report['memory_health']} / 100\n"
            f"计划/完成：{report['planned']} / {report['done']}\n"
            f"请假天数：{report['leave_days']}\n"
            f"平均评分：{report['avg_score']}\n"
            f"低分次数：{report['low_count']}\n"
            f"高分次数：{report['good_count']}\n\n"
            f"薄弱科目：\n{weak_text}\n\n"
            f"恢复建议：{report['recovery']}\n\n"
            f"自适应参数：\n{adaptive_text or '暂无'}\n\n"
            f"未来10天半衰期投影：\n{bucket_text or '暂无'}"
            f"{red}"
        )
        messagebox.showinfo("4天报告", text)

    def import_tasks(self) -> None:
        sel = self.tr_sch.selection()
        if not sel:
            messagebox.showinfo("提示", "请先选择日期。")
            return
        target_date = self.tr_sch.item(sel[0])["values"][0]
        top = tk.Toplevel(self)
        top.title("导入知识点到计划")
        top.geometry("620x460")
        top.transient(self)
        tree = ttk.Treeview(top, columns=("i", "c", "t"), show="headings", selectmode="extended")
        tree.heading("i", text="ID")
        tree.heading("c", text="知识点")
        tree.heading("t", text="分类")
        tree.column("i", width=60)
        tree.column("c", width=360)
        tree.column("t", width=160)
        tree.pack(fill="both", expand=True, padx=10, pady=10)
        for row in self.db.get_all_knowledge():
            tree.insert("", "end", values=(row[0], row[1], row[2]))

        def do_import():
            ids = [int(tree.item(s)["values"][0]) for s in tree.selection()]
            self.db.move_tasks_to_date(ids, str(target_date))
            top.destroy()
            self.refresh_sch()
            self.show_date_tasks()

        ttk.Button(top, text="确认导入选中项", command=do_import).pack(pady=(0, 10))

    # --- 研友互联 ---
    def create_network_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(tab, text=" 🌐 研友互联 ")

        prep = tk.Frame(tab, bg="#e8f5e9", padx=12, pady=10)
        prep.pack(fill="x", pady=(0, 10))
        tk.Label(
            prep,
            text="使用流程：双方开启 Tailscale，交换 100.x.x.x 地址，然后开启共享并连接。",
            bg="#e8f5e9",
            fg="#166534",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)
        ttk.Button(prep, text="下载 Tailscale", command=lambda: webbrowser.open("https://tailscale.com/download")).pack(side="right")

        left = ttk.LabelFrame(tab, text=" 通讯录 ", padding=10)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        friend_bar = ttk.Frame(left)
        friend_bar.pack(fill="x")
        ttk.Button(friend_bar, text="+ 好友", command=self.add_friend_gui).pack(side="left")
        ttk.Button(friend_bar, text="- 删除", command=self.del_friend_gui).pack(side="left", padx=5)
        self.tree_friends = ttk.Treeview(left, columns=("id", "rmk", "ip"), show="headings")
        self.tree_friends.heading("id", text="ID")
        self.tree_friends.heading("rmk", text="备注")
        self.tree_friends.heading("ip", text="暗号(IP)")
        self.tree_friends.column("id", width=50)
        self.tree_friends.column("rmk", width=180)
        self.tree_friends.column("ip", width=160)
        self.tree_friends.pack(fill="both", expand=True, pady=8)
        self.tree_friends.bind("<<TreeviewSelect>>", self.on_friend_select)

        right = ttk.Frame(tab)
        right.pack(side="right", fill="both", expand=True, padx=(8, 0))
        share = ttk.LabelFrame(right, text=" 我的共享 ", padding=10)
        share.pack(fill="x", pady=(0, 10))
        self.lbl_server_status = ttk.Label(share, text="● 未共享", foreground="gray")
        self.lbl_server_status.pack(side="left")
        self.btn_share = ttk.Button(share, text="开启共享", command=self.start_p2p_server)
        self.btn_share.pack(side="left", padx=10)
        ttk.Label(share, text="我的暗号").pack(side="left", padx=(18, 4))
        self.ent_my_ip = ttk.Entry(share, width=18)
        self.ent_my_ip.pack(side="left")
        self.ent_my_ip.insert(0, self.p2p.tailscale_ip())
        self.ent_my_ip.configure(state="readonly")

        connect = ttk.LabelFrame(right, text=" 潜入好友库 ", padding=10)
        connect.pack(fill="both", expand=True)
        connect_bar = ttk.Frame(connect)
        connect_bar.pack(fill="x")
        self.ent_friend_ip = ttk.Entry(connect_bar, width=18)
        self.ent_friend_ip.pack(side="left")
        ttk.Button(connect_bar, text="连接", command=self.connect_to_friend).pack(side="left", padx=5)
        ttk.Button(connect_bar, text="同步选中笔记", command=self.download_from_friend).pack(side="right")
        self.tree_remote = ttk.Treeview(connect, columns=("id", "c", "t", "r"), show="headings", selectmode="extended")
        self.tree_remote.heading("id", text="ID")
        self.tree_remote.heading("c", text="知识点")
        self.tree_remote.heading("t", text="分类")
        self.tree_remote.heading("r", text="心得")
        self.tree_remote.column("id", width=50)
        self.tree_remote.column("c", width=220)
        self.tree_remote.column("t", width=120)
        self.tree_remote.column("r", width=260)
        self.tree_remote.pack(fill="both", expand=True, pady=8)
        self.refresh_friends()

    def refresh_friends(self) -> None:
        if not hasattr(self, "tree_friends"):
            return
        for item in self.tree_friends.get_children():
            self.tree_friends.delete(item)
        for row in self.db.get_friends():
            self.tree_friends.insert("", "end", values=row)

    def add_friend_gui(self) -> None:
        remark = simpledialog.askstring("备注", "名字：", parent=self)
        ip = simpledialog.askstring("暗号", "100.x.x.x：", parent=self)
        if remark and ip:
            try:
                self.db.add_friend(remark, ip)
            except sqlite3.IntegrityError:
                messagebox.showwarning("重复", "暗号已在通讯录中")
            self.refresh_friends()

    def del_friend_gui(self) -> None:
        sel = self.tree_friends.selection()
        if not sel:
            return
        self.db.delete_friend(int(self.tree_friends.item(sel[0])["values"][0]))
        self.refresh_friends()

    def on_friend_select(self, _event=None) -> None:
        sel = self.tree_friends.selection()
        if not sel:
            return
        self.ent_friend_ip.delete(0, tk.END)
        self.ent_friend_ip.insert(0, self.tree_friends.item(sel[0])["values"][2])

    def start_p2p_server(self) -> None:
        try:
            self.p2p.start()
        except OSError as exc:
            messagebox.showerror("错误", f"共享端口启动失败：{exc}")
            return
        self.btn_share.config(state="disabled")
        self.lbl_server_status.config(text=f"● 共享中:{self.config_store.p2p_port}", foreground="green")
        self.set_status("共享已开启")

    def connect_to_friend(self) -> None:
        ip = self.ent_friend_ip.get().strip()
        if not ip:
            return

        def job():
            return self.p2p.connect(ip)

        def done(records):
            for item in self.tree_remote.get_children():
                self.tree_remote.delete(item)
            for record in records:
                self.tree_remote.insert("", "end", values=(record["id"], record["content"], record["tag"], record["reflection"]))
            messagebox.showinfo("成功", f"连接成功，找到 {len(records)} 条笔记")

        self.run_bg("正在连接好友库...", job, on_success=done)

    def download_from_friend(self) -> None:
        sel = self.tree_remote.selection()
        ip = self.ent_friend_ip.get().strip()
        if not sel or not ip:
            return
        remote_ids = [int(self.tree_remote.item(s)["values"][0]) for s in sel]

        def job():
            count = 0
            for remote_id in remote_ids:
                data = self.p2p.download(ip, remote_id)
                if not data:
                    continue
                new_id = self.db.add_knowledge(data["content"], data["reflection"], 2, data["tag"])
                new_path = self.get_note_path(new_id, data["content"])
                new_path.mkdir(parents=True, exist_ok=True)
                for filename, file_blob in data["files"].items():
                    (new_path / filename).write_bytes(file_blob.data)
                count += 1
            return count

        def done(count):
            self.refresh_lib()
            self.refresh_sch()
            messagebox.showinfo("成功", f"已同步 {count} 条好友笔记和 Word/AI 资料")

        self.run_bg("正在同步好友笔记...", job, on_success=done)


class AISettingsDialog(tk.Toplevel):
    def __init__(self, parent: StudyApp, config: AppConfig, ai: AITutor, on_saved=None):
        super().__init__(parent)
        self.parent = parent
        self.config = config
        self.ai = ai
        self.on_saved = on_saved
        self.title("AI 设置")
        self.geometry("720x500")
        self.transient(parent)
        self.grab_set()
        self._build()
        self.refresh_list()
        self.title("AI Settings")
        apply_public_english_ui(self)

    def _build(self) -> None:
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        left = ttk.Frame(outer)
        left.pack(side="left", fill="y", padx=(0, 12))
        ttk.Label(left, text="模型列表", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        self.engine_list = tk.Listbox(left, width=28, height=18)
        self.engine_list.pack(fill="y", expand=True)
        self.engine_list.bind("<<ListboxSelect>>", lambda _e: self.load_selected())
        btns = ttk.Frame(left)
        btns.pack(fill="x", pady=8)
        ttk.Button(btns, text="新增", command=self.new_engine).pack(side="left")
        ttk.Button(btns, text="删除", command=self.delete_engine).pack(side="left", padx=6)

        form = ttk.Frame(outer)
        form.pack(side="right", fill="both", expand=True)
        ttk.Label(form, text="引擎配置", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        self.var_name = tk.StringVar()
        self.var_base = tk.StringVar()
        self.var_model = tk.StringVar()
        self.var_key = tk.StringVar()
        self.var_vision = tk.BooleanVar()
        self.var_current = tk.BooleanVar()
        self.var_vision_default = tk.BooleanVar()

        self._entry(form, "显示名称", self.var_name)
        self._entry(form, "Base URL", self.var_base)
        self._entry(form, "模型名", self.var_model)
        self._entry(form, "API Key（保存在本机 config.json；也可用环境变量覆盖）", self.var_key, show="*")
        ttk.Checkbutton(form, text="这个模型支持图片/视觉解析", variable=self.var_vision).pack(anchor="w", pady=4)
        ttk.Checkbutton(form, text="设为当前默认文本模型", variable=self.var_current).pack(anchor="w", pady=4)
        ttk.Checkbutton(form, text="设为 Word 图片解析模型", variable=self.var_vision_default).pack(anchor="w", pady=4)

        hint = ttk.Label(
            form,
            text="安全建议：发给朋友时不要带自己的 data/config.json，让朋友在这里填写模型、Base URL 和 API Key。",
            style="Subtle.TLabel",
            wraplength=430,
        )
        hint.pack(anchor="w", pady=10)
        row = ttk.Frame(form)
        row.pack(fill="x", side="bottom", pady=8)
        ttk.Button(row, text="保存", style="Accent.TButton", command=self.save_engine).pack(side="right")
        ttk.Button(row, text="关闭", command=self.destroy).pack(side="right", padx=8)

    def _entry(self, parent, label: str, variable: tk.StringVar, show: str | None = None) -> None:
        ttk.Label(parent, text=label).pack(anchor="w", pady=(8, 2))
        ent = ttk.Entry(parent, textvariable=variable, show=show)
        ent.pack(fill="x")

    def refresh_list(self) -> None:
        self.engine_list.delete(0, tk.END)
        for name in self.config.engine_names():
            self.engine_list.insert(tk.END, name)
        if self.config.engine_names():
            self.engine_list.selection_set(0)
            self.load_selected()

    def load_selected(self) -> None:
        sel = self.engine_list.curselection()
        if not sel:
            return
        name = self.engine_list.get(sel[0])
        engine = self.config.get_engine(name)
        if not engine:
            return
        self.var_name.set(engine.name)
        self.var_base.set(engine.base_url)
        self.var_model.set(engine.model)
        self.var_key.set(engine.api_key)
        self.var_vision.set(engine.supports_vision)
        self.var_current.set(engine.name == self.config.current_engine_name)
        self.var_vision_default.set(engine.name == self.config.vision_engine_name)

    def new_engine(self) -> None:
        self.var_name.set("未命名")
        self.var_base.set("")
        self.var_model.set("")
        self.var_key.set("")
        self.var_vision.set(False)
        self.var_current.set(False)
        self.var_vision_default.set(False)

    def delete_engine(self) -> None:
        sel = self.engine_list.curselection()
        if not sel:
            return
        name = self.engine_list.get(sel[0])
        if not self.config.delete_engine(name):
            messagebox.showwarning("提示", "请先选择 AI 引擎。", parent=self)
            return
        self.refresh_list()
        if self.on_saved:
            self.on_saved()

    def save_engine(self) -> None:
        name = self.var_name.get().strip()
        if not name:
            messagebox.showwarning("提示", "显示名称不能为空。", parent=self)
            return
        engine = AIEngineConfig(
            name=name,
            api_key=self.var_key.get().strip(),
            base_url=self.var_base.get().strip(),
            model=self.var_model.get().strip(),
            supports_vision=bool(self.var_vision.get()),
        )
        self.config.upsert_engine(engine)
        if self.var_current.get():
            self.config.current_engine_name = name
        if self.var_vision_default.get():
            self.config.vision_engine_name = name
        self.config.save()
        self.refresh_list()
        if self.on_saved:
            self.on_saved()
        messagebox.showinfo("完成", "AI 设置已保存。", parent=self)


class ReviewSettingsDialog(tk.Toplevel):
    def __init__(self, parent: StudyApp, db: StudyDatabase, on_saved=None):
        super().__init__(parent)
        self.db = db
        self.on_saved = on_saved
        self.title("智能复习设置")
        self.geometry("520x430")
        self.transient(parent)
        self.grab_set()
        self.settings = db.get_review_settings()
        self._build()
        self.title("Smart Review Settings")
        apply_public_english_ui(self)

    def _build(self) -> None:
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="考试倒计时与每日预算", style="Title.TLabel").pack(anchor="w", pady=(0, 10))

        self.var_exam = tk.StringVar(value=self.settings.exam_date)
        self.var_minutes = tk.StringVar(value=str(self.settings.daily_minutes))
        self.var_items = tk.StringVar(value=str(self.settings.daily_max_items))
        self.var_preview = tk.StringVar(value=str(self.settings.preview_days))
        self.var_overdue = tk.StringVar(value=str(int(self.settings.max_overdue_ratio * 100)))
        self.var_tag = tk.StringVar(value=str(int(self.settings.max_tag_ratio * 100)))
        self.var_backlog = tk.StringVar(value=str(int(self.settings.max_backlog_ratio * 100)))
        self.var_importance = tk.StringVar(value=str(self.settings.default_importance))

        self._entry(outer, "考试日期（YYYY-MM-DD，留空则不启用倒计时）", self.var_exam)
        self._entry(outer, "每日复习时间上限（分钟）", self.var_minutes)
        self._entry(outer, "每日最多知识点条数", self.var_items)
        self._entry(outer, "允许提前复习未来几天", self.var_preview)
        self._entry(outer, "过载保护比例%", self.var_overdue)
        self._entry(outer, "积压恢复比例%", self.var_backlog)
        self._entry(outer, "同科目上限比例%", self.var_tag)
        self._entry(outer, "默认重要度1-5", self.var_importance)

        hint = ttk.Label(
            outer,
            text="这些参数会影响复习排班。系统仍会结合半衰期、熟练度、重要度和考试时间动态调整。",
            style="Subtle.TLabel",
            wraplength=470,
        )
        hint.pack(anchor="w", pady=10)
        row = ttk.Frame(outer)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="保存", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(row, text="关闭", command=self.destroy).pack(side="right", padx=8)

    def _entry(self, parent, label: str, variable: tk.StringVar) -> None:
        ttk.Label(parent, text=label).pack(anchor="w", pady=(6, 2))
        ttk.Entry(parent, textvariable=variable).pack(fill="x")

    def save(self) -> None:
        try:
            exam = self.var_exam.get().strip()
            if exam:
                date.fromisoformat(exam)
            settings = ReviewSettings(
                exam_date=exam,
                daily_minutes=max(5, int(self.var_minutes.get())),
                daily_max_items=max(1, int(self.var_items.get())),
                preview_days=max(0, int(self.var_preview.get())),
                max_overdue_ratio=max(0.1, min(1.0, int(self.var_overdue.get()) / 100)),
                max_tag_ratio=max(0.1, min(1.0, int(self.var_tag.get()) / 100)),
                max_backlog_ratio=max(0.1, min(1.0, int(self.var_backlog.get()) / 100)),
                max_relearn_ratio=self.settings.max_relearn_ratio,
                default_importance=max(1, min(5, int(self.var_importance.get()))),
            )
        except ValueError:
            messagebox.showwarning("提示", "请检查参数格式。", parent=self)
            return
        self.db.save_review_settings(settings)
        if self.on_saved:
            self.on_saved()
        messagebox.showinfo("完成", "智能复习设置已保存。", parent=self)


class SubjectWeightsDialog(tk.Toplevel):
    def __init__(self, parent: StudyApp, db: StudyDatabase, on_saved=None):
        super().__init__(parent)
        self.db = db
        self.on_saved = on_saved
        self.title("科目权重")
        self.geometry("520x430")
        self.transient(parent)
        self.grab_set()
        self.vars: dict[str, tk.StringVar] = {}
        self._build()
        self.title("Subject Weights")
        apply_public_english_ui(self)

    def _build(self) -> None:
        outer = ttk.Frame(self, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="科目/分类权重", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(
            outer,
            text="设置各科重要度，1-5 越高越优先；未设置默认 3。",
            style="Subtle.TLabel",
            wraplength=460,
        ).pack(anchor="w", pady=(0, 10))

        canvas = tk.Canvas(outer, highlightthickness=0, background="#f6f8fb")
        body = ttk.Frame(canvas)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))

        weights = self.db.get_subject_weights()
        if not weights:
            ttk.Label(body, text="暂无科目，请先录入知识点。").pack(anchor="w", pady=10)
        for tag, weight in weights.items():
            row = ttk.Frame(body)
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=tag, width=28).pack(side="left")
            var = tk.StringVar(value=str(weight))
            self.vars[tag] = var
            spin = ttk.Spinbox(row, from_=1, to=5, textvariable=var, width=6)
            spin.pack(side="left", padx=8)

        actions = ttk.Frame(outer)
        actions.pack(fill="x", side="bottom", pady=(10, 0))
        ttk.Button(actions, text="保存", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(actions, text="关闭", command=self.destroy).pack(side="right", padx=8)

    def save(self) -> None:
        try:
            for tag, var in self.vars.items():
                self.db.set_subject_weight(tag, int(var.get()))
        except ValueError:
            messagebox.showwarning("提示", "请输入 1-5 的整数。", parent=self)
            return
        if self.on_saved:
            self.on_saved()
        messagebox.showinfo("完成", "科目权重已保存。", parent=self)
