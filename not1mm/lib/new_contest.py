"""New Contest Dialog"""

import importlib
from PyQt6 import QtWidgets, uic

class NewContest(QtWidgets.QDialog):
    """New Contest"""

    def __init__(self, app_data_path):
        super().__init__(None)
        uic.loadUi(app_data_path / "new_contest.ui", self)
        self.buttonBox.clicked.connect(self.store)
        self.contest.currentTextChanged.connect(self.add_exchange_hint)

    def store(self):
        """dialog magic"""

    def add_exchange_hint(self, contest_text: str = ""):
        """add hint"""
        self.soapbox.setPlaceholderText("")
        self.exchange.setPlaceholderText("")
        contest_name = contest_text or self.contest.currentText()
        contest_name = contest_name.lower().replace(" ", "_").strip()
        if not contest_name:
            return
        try:
            temp = importlib.import_module(f"not1mm.plugins.{contest_name}")
        except ModuleNotFoundError:
            return
        if hasattr(temp, "EXCHANGE_HINT"):
            self.exchange.setPlaceholderText(temp.EXCHANGE_HINT)
        else:
            self.exchange.setPlaceholderText("")
        if hasattr(temp, "SOAPBOX_HINT"):
            self.soapbox.setPlaceholderText(temp.SOAPBOX_HINT)
        else:
            self.soapbox.setPlaceholderText("")
