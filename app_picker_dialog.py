from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QListWidget, QMessageBox,
                              QPushButton, QVBoxLayout)

import process_utils


class AppPickerDialog(QDialog):
    """Lets you pick a currently running program to block, without needing its exact process name."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pick an App to Block")
        self.resize(360, 460)
        self.selected_process = None

        self.list_widget = QListWidget()
        self.refresh()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)

        select_btn = QPushButton("Block Selected")
        select_btn.clicked.connect(self.select)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(select_btn)
        btn_row.addWidget(cancel_btn)

        layout = QVBoxLayout()
        layout.addWidget(self.list_widget)
        layout.addLayout(btn_row)
        self.setLayout(layout)

    def refresh(self):
        self.list_widget.clear()
        for name in process_utils.list_running_process_names():
            self.list_widget.addItem(name)

    def select(self):
        item = self.list_widget.currentItem()
        if not item:
            QMessageBox.warning(self, "Nothing selected", "Choose a program from the list first.")
            return
        self.selected_process = item.text()
        self.accept()
