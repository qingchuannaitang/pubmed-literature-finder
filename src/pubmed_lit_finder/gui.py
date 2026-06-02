from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from pubmed_lit_finder.exporter import export_articles
from pubmed_lit_finder.models import Article, SearchSettings
from pubmed_lit_finder.ncbi import PubMedClient, PubMedError

try:
    from PySide6.QtCore import QObject, QThread, Signal
    from PySide6.QtWidgets import (
        QApplication,
        QFileDialog,
        QFormLayout,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QSpinBox,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:  # pragma: no cover - only used for missing GUI dependency
    raise SystemExit("请先安装依赖：pip install -r requirements.txt") from exc


class SearchWorker(QObject):
    finished = Signal(list)
    failed = Signal(str)
    progress = Signal(int, int)

    def __init__(self, settings: SearchSettings) -> None:
        super().__init__()
        self.settings = settings

    def run(self) -> None:
        try:
            client = PubMedClient()
            articles = client.search_and_fetch(self.settings, self.progress.emit)
        except PubMedError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # pragma: no cover - GUI safety net
            self.failed.emit(f"发生未知错误：{exc}")
        else:
            self.finished.emit(articles)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PubMed 文献检索工具")
        self.resize(1180, 760)
        self.articles: list[Article] = []
        self.thread: Optional[QThread] = None
        self.worker: Optional[SearchWorker] = None

        self.query_input = QPlainTextEdit()
        self.query_input.setPlaceholderText("输入关键词或 PubMed 高级检索式，例如：cancer immunotherapy")
        self.query_input.setFixedHeight(92)

        self.max_results_input = QSpinBox()
        self.max_results_input.setRange(1, 10000)
        self.max_results_input.setValue(100)

        self.start_year_input = QSpinBox()
        self.start_year_input.setRange(0, 3000)
        self.start_year_input.setSpecialValueText("不限")

        self.end_year_input = QSpinBox()
        self.end_year_input.setRange(0, 3000)
        self.end_year_input.setSpecialValueText("不限")

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("建议填写，例：name@example.com")

        self.tool_input = QLineEdit("pubmed_literature_finder")
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.Password)
        self.api_key_input.setPlaceholderText("可选，填写后提高官方 API 限额")

        self.search_button = QPushButton("开始检索")
        self.search_button.clicked.connect(self.start_search)
        self.export_csv_button = QPushButton("导出 CSV")
        self.export_csv_button.clicked.connect(lambda: self.export_results("csv"))
        self.export_xlsx_button = QPushButton("导出 Excel")
        self.export_xlsx_button.clicked.connect(lambda: self.export_results("xlsx"))
        self.export_csv_button.setEnabled(False)
        self.export_xlsx_button.setEnabled(False)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.status_label = QLabel("准备就绪")

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["PMID", "标题", "作者", "期刊", "年份", "DOI", "PubMed"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._search_tab(), "检索")
        self.tabs.addTab(self._settings_tab(), "设置")
        self.setCentralWidget(self.tabs)

    def _search_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        search_group = QGroupBox("检索条件")
        search_layout = QGridLayout(search_group)
        search_layout.addWidget(QLabel("检索式"), 0, 0)
        search_layout.addWidget(self.query_input, 0, 1, 1, 5)
        search_layout.addWidget(QLabel("最大结果数"), 1, 0)
        search_layout.addWidget(self.max_results_input, 1, 1)
        search_layout.addWidget(QLabel("起始年份"), 1, 2)
        search_layout.addWidget(self.start_year_input, 1, 3)
        search_layout.addWidget(QLabel("结束年份"), 1, 4)
        search_layout.addWidget(self.end_year_input, 1, 5)

        button_row = QHBoxLayout()
        button_row.addWidget(self.search_button)
        button_row.addWidget(self.export_csv_button)
        button_row.addWidget(self.export_xlsx_button)
        button_row.addStretch(1)

        layout.addWidget(search_group)
        layout.addLayout(button_row)
        layout.addWidget(self.progress)
        layout.addWidget(self.status_label)
        layout.addWidget(self.table, 1)
        return page

    def _settings_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        form_box = QGroupBox("NCBI E-utilities 设置")
        form = QFormLayout(form_box)
        form.addRow("Email", self.email_input)
        form.addRow("Tool name", self.tool_input)
        form.addRow("API key", self.api_key_input)
        layout.addWidget(form_box)
        layout.addStretch(1)
        return page

    def start_search(self) -> None:
        settings = self._settings_from_form()
        if not settings.query:
            QMessageBox.warning(self, "缺少检索式", "请输入关键词或 PubMed 检索式。")
            return

        self.search_button.setEnabled(False)
        self.export_csv_button.setEnabled(False)
        self.export_xlsx_button.setEnabled(False)
        self.progress.setValue(0)
        self.status_label.setText("正在连接 PubMed...")
        self.table.setRowCount(0)
        self.articles = []

        self.thread = QThread()
        self.worker = SearchWorker(settings)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.search_finished)
        self.worker.failed.connect(self.search_failed)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.start()

    def _settings_from_form(self) -> SearchSettings:
        return SearchSettings(
            query=self.query_input.toPlainText().strip(),
            max_results=self.max_results_input.value(),
            start_year=self.start_year_input.value() or None,
            end_year=self.end_year_input.value() or None,
            email=self.email_input.text().strip(),
            tool=self.tool_input.text().strip() or "pubmed_literature_finder",
            api_key=self.api_key_input.text().strip(),
        )

    def update_progress(self, current: int, total: int) -> None:
        percent = int(current / max(total, 1) * 100)
        self.progress.setValue(percent)
        self.status_label.setText(f"已获取 {current}/{total} 条记录")

    def search_finished(self, articles: list[Article]) -> None:
        self.articles = articles
        self.populate_table(articles)
        self.progress.setValue(100)
        self.status_label.setText(f"检索完成，共 {len(articles)} 条记录")
        self.search_button.setEnabled(True)
        has_results = bool(articles)
        self.export_csv_button.setEnabled(has_results)
        self.export_xlsx_button.setEnabled(has_results)
        self.worker = None
        self.thread = None

    def search_failed(self, message: str) -> None:
        self.status_label.setText("检索失败")
        self.search_button.setEnabled(True)
        self.worker = None
        self.thread = None
        QMessageBox.critical(self, "检索失败", message)

    def populate_table(self, articles: list[Article]) -> None:
        self.table.setRowCount(len(articles))
        for row, article in enumerate(articles):
            values = [
                article.pmid,
                article.title,
                "; ".join(article.authors),
                article.journal,
                article.publication_year,
                article.doi,
                article.pubmed_url,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)

    def export_results(self, extension: str) -> None:
        if not self.articles:
            QMessageBox.information(self, "没有结果", "请先完成检索。")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出结果",
            str(Path.home() / f"pubmed_results.{extension}"),
            "CSV 文件 (*.csv)" if extension == "csv" else "Excel 文件 (*.xlsx)",
        )
        if not path:
            return
        try:
            export_articles(path, self.articles)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))
        else:
            QMessageBox.information(self, "导出完成", f"结果已保存到：\n{path}")


def main() -> None:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
