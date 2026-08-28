from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                              QMessageBox, QPushButton, QVBoxLayout)

import permissions


class SetPinDialog(QDialog):
    """Creates or changes the PIN that protects Manage People / Manage Permissions."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set a PIN")
        self.resize(320, 170)

        self.pin_edit = QLineEdit()
        self.pin_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_edit.setPlaceholderText("Enter a PIN (4+ characters)")

        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit.setPlaceholderText("Confirm PIN")

        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.save_pin)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("This PIN protects Manage People and Manage Permissions."))
        layout.addWidget(self.pin_edit)
        layout.addWidget(self.confirm_edit)
        layout.addLayout(btn_row)
        self.setLayout(layout)

    def save_pin(self):
        pin = self.pin_edit.text().strip()
        confirm = self.confirm_edit.text().strip()
        if len(pin) < 4:
            QMessageBox.warning(self, "Too short", "PIN must be at least 4 characters.")
            return
        if pin != confirm:
            QMessageBox.warning(self, "Mismatch", "PINs don't match.")
            return
        permissions.set_pin(pin)
        self.accept()


class EnterPinDialog(QDialog):
    """Prompts for the existing PIN."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Enter PIN")
        self.resize(280, 130)

        self.pin_edit = QLineEdit()
        self.pin_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin_edit.setPlaceholderText("PIN")
        self.pin_edit.returnPressed.connect(self.check_pin)

        ok_btn = QPushButton("Unlock")
        ok_btn.clicked.connect(self.check_pin)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Enter PIN to continue:"))
        layout.addWidget(self.pin_edit)
        layout.addLayout(btn_row)
        self.setLayout(layout)

    def check_pin(self):
        if permissions.verify_pin(self.pin_edit.text().strip()):
            self.accept()
        else:
            QMessageBox.warning(self, "Incorrect PIN", "That PIN is incorrect.")
            self.pin_edit.clear()


def require_pin(parent):
    """
    Shows the PIN setup dialog on first use, or the unlock dialog afterwards.
    Returns True if access should be granted.
    """
    dlg = SetPinDialog(parent) if not permissions.pin_is_set() else EnterPinDialog(parent)
    return dlg.exec() == QDialog.DialogCode.Accepted
