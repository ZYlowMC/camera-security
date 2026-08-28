import os

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel,
                              QPushButton, QTableWidget, QTableWidgetItem,
                              QTabWidget, QVBoxLayout)


class LogViewerDialog(QDialog):
    """Shows who used the computer and when, without leaving the app. Known people
    and unknown visitors are kept in separate tabs/logs."""

    def __init__(self, session_logger, parent=None):
        super().__init__(parent)
        self.session_logger = session_logger
        self.setWindowTitle("Activity Log")
        self.resize(820, 520)

        self.active_label = QLabel("")
        self.active_label.setWordWrap(True)

        self.known_table = self._build_table(
            ["Name", "From", "To", "Duration", "Confidence", "Apps Used"])
        self.unknown_table = self._build_table(
            ["From", "To", "Duration", "Apps Used", "Photo"])

        tabs = QTabWidget()
        tabs.addTab(self.known_table, "Known People")
        tabs.addTab(self.unknown_table, "Unknown Visitors")

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(close_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Currently in front of the camera:"))
        layout.addWidget(self.active_label)
        layout.addWidget(tabs)
        layout.addLayout(btn_row)
        self.setLayout(layout)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)  # auto-refresh while the dialog is open

        self.refresh()

    def _build_table(self, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        return table

    def refresh(self):
        active = self.session_logger.active_sessions()
        if active:
            self.active_label.setText(
                ", ".join(f"{name} (since {since})" for name, since in active)
            )
        else:
            self.active_label.setText("Nobody detected right now.")

        known_rows = list(reversed(self.session_logger.read_all_rows()))
        self.known_table.setRowCount(len(known_rows))
        for r, row in enumerate(known_rows):
            values = [row["name"], row["start_time"], row["end_time"], row["duration"],
                      row["confidence"], row.get("apps_used", "").replace(";", ", ")]
            for c, value in enumerate(values):
                self.known_table.setItem(r, c, QTableWidgetItem(value))

        unknown_rows = list(reversed(self.session_logger.read_unknown_rows()))
        self.unknown_table.setRowCount(len(unknown_rows))
        for r, row in enumerate(unknown_rows):
            values = [row["start_time"], row["end_time"], row["duration"],
                      row.get("apps_used", "").replace(";", ", ")]
            for c, value in enumerate(values):
                self.unknown_table.setItem(r, c, QTableWidgetItem(value))

            photo = row.get("photo", "")
            if photo and os.path.exists(photo):
                view_btn = QPushButton("View Photo")
                view_btn.clicked.connect(lambda _checked, p=photo: os.startfile(p))
                self.unknown_table.setCellWidget(r, 4, view_btn)
            else:
                self.unknown_table.setCellWidget(r, 4, None)
                self.unknown_table.setItem(r, 4, QTableWidgetItem(""))

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)

    def accept(self):
        self.timer.stop()
        super().accept()
