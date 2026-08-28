from PyQt6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel,
                              QListWidget, QMessageBox, QPushButton,
                              QVBoxLayout)

import face_db
import permissions
from app_picker_dialog import AppPickerDialog
from pin_dialog import SetPinDialog


class PermissionsDialog(QDialog):
    """
    Per-person app blocklists: while that person is recognized in front of the
    camera, anything on their list gets force-closed within a couple of seconds.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Manage Permissions")
        self.resize(420, 480)

        self.person_combo = QComboBox()
        self.person_combo.addItems(sorted(face_db.list_people().keys()))
        self.person_combo.currentTextChanged.connect(self.refresh_apps)

        self.apps_list = QListWidget()

        add_btn = QPushButton("Block an App...")
        add_btn.clicked.connect(self.add_app)

        remove_btn = QPushButton("Unblock Selected")
        remove_btn.clicked.connect(self.remove_app)

        change_pin_btn = QPushButton("Change PIN")
        change_pin_btn.clicked.connect(self.change_pin)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addWidget(add_btn)
        btn_row.addWidget(remove_btn)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(change_pin_btn)
        bottom_row.addWidget(close_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Person:"))
        layout.addWidget(self.person_combo)
        layout.addWidget(QLabel("Blocked apps for this person:"))
        layout.addWidget(self.apps_list)
        layout.addLayout(btn_row)
        layout.addLayout(bottom_row)
        self.setLayout(layout)

        self.refresh_apps()

    def current_person(self):
        return self.person_combo.currentText() or None

    def refresh_apps(self):
        self.apps_list.clear()
        name = self.current_person()
        if not name:
            return
        for app in permissions.get_blocked_apps(name):
            self.apps_list.addItem(app)

    def add_app(self):
        name = self.current_person()
        if not name:
            QMessageBox.warning(self, "No one enrolled", "Enroll a person first (Add Person).")
            return
        dlg = AppPickerDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_process:
            permissions.add_blocked_app(name, dlg.selected_process)
            self.refresh_apps()

    def remove_app(self):
        name = self.current_person()
        item = self.apps_list.currentItem()
        if not name or not item:
            return
        permissions.remove_blocked_app(name, item.text())
        self.refresh_apps()

    def change_pin(self):
        SetPinDialog(self).exec()
