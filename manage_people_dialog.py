from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QListWidget,
                              QMessageBox, QPushButton, QVBoxLayout)

import face_db
import permissions


class ManagePeopleDialog(QDialog):
    """Lists enrolled people and lets you remove someone, or make someone the administrator."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Manage People")
        self.resize(380, 460)

        info = QLabel(
            "The administrator overrides everything: while they're in front of the "
            "camera, no blocked apps get closed for anyone and unknown-person alerts "
            "are silenced. Only one person can hold this role at a time."
        )
        info.setWordWrap(True)

        self.list_widget = QListWidget()
        self.list_widget.currentItemChanged.connect(self.update_admin_btn_text)

        delete_btn = QPushButton("Delete Selected")
        delete_btn.clicked.connect(self.delete_selected)

        self.admin_btn = QPushButton("Make Administrator")
        self.admin_btn.clicked.connect(self.toggle_admin)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addWidget(delete_btn)
        btn_row.addWidget(close_btn)

        layout = QVBoxLayout()
        layout.addWidget(info)
        layout.addWidget(self.list_widget)
        layout.addWidget(self.admin_btn)
        layout.addLayout(btn_row)
        self.setLayout(layout)

        self.refresh_list()

    def refresh_list(self):
        self.list_widget.clear()
        admin = permissions.get_admin()
        for name, count in face_db.list_people().items():
            label = f"{name}  ({count} samples)"
            if name == admin:
                label += "  [Administrator]"
            self.list_widget.addItem(label)
        self.update_admin_btn_text()

    def current_name(self):
        item = self.list_widget.currentItem()
        if not item:
            return None
        return item.text().split("  (")[0]

    def update_admin_btn_text(self, *_args):
        name = self.current_name()
        self.admin_btn.setEnabled(name is not None)
        if name and name == permissions.get_admin():
            self.admin_btn.setText("Remove Administrator")
        else:
            self.admin_btn.setText("Make Administrator")

    def toggle_admin(self):
        name = self.current_name()
        if not name:
            return
        current = permissions.get_admin()
        if current == name:
            permissions.clear_admin()
        else:
            if current and QMessageBox.question(
                self, "Replace administrator",
                f'"{current}" is currently the administrator. Make "{name}" the '
                f'administrator instead?'
            ) != QMessageBox.StandardButton.Yes:
                return
            permissions.set_admin(name)
        self.refresh_list()

    def delete_selected(self):
        name = self.current_name()
        if not name:
            return
        confirm = QMessageBox.question(self, "Confirm delete", f"Remove {name}?")
        if confirm == QMessageBox.StandardButton.Yes:
            face_db.delete_person(name)
            if permissions.get_admin() == name:
                permissions.clear_admin()
            self.refresh_list()
