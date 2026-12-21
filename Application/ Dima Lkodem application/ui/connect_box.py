
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QPushButton
)
from PySide6.QtCore import Qt


class ConnectBoxPage(QWidget):

    def __init__(self):
        super().__init__()

        self.setStyleSheet("""
            QWidget {
                background-color: #F4F6FA;
                color: #203653;
                font-family: Arial;
            }

            QFrame#card {
                background-color: white;
                border: 1px solid #E8EDF4;
                border-radius: 12px;
            }

            QPushButton {
                background-color: #203653;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 12px 18px;
                font-weight: bold;
            }

            QPushButton:disabled {
                background-color: #C7D0DC;
                color: #718096;
            }
        """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)

        # HEADER
        title = QLabel("Connect Educational Box")
        title.setStyleSheet("font-size: 26px; font-weight: bold;")

        subtitle = QLabel(
            "Manage communication and data synchronization "
            "with the Dima Lkodem learning box."
        )
        subtitle.setStyleSheet("color: #8793A5; font-size: 13px;")
        subtitle.setWordWrap(True)

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)

        # CONNECTION STATUS
        connection_card = QFrame()
        connection_card.setObjectName("card")

        connection_layout = QVBoxLayout(connection_card)
        connection_layout.setContentsMargins(22, 20, 22, 20)
        connection_layout.setSpacing(12)

        section_title = QLabel("Box Connection")
        section_title.setStyleSheet(
            "font-size: 17px; font-weight: bold;"
        )

        status_layout = QHBoxLayout()

        self.status_indicator = QLabel("●")
        self.status_indicator.setStyleSheet(
            "color: #E05252; font-size: 20px;"
        )

        self.status_label = QLabel("No hardware detected")
        self.status_label.setStyleSheet(
            "font-size: 16px; font-weight: bold; color: #E05252;"
        )

        status_layout.addWidget(self.status_indicator)
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()

        self.port_label = QLabel("USB Port: not detected — real hardware validation pending")
        self.port_label.setStyleSheet("color: #8793A5;")

        connection_layout.addWidget(section_title)
        connection_layout.addLayout(status_layout)
        connection_layout.addWidget(self.port_label)

        main_layout.addWidget(connection_card)

        # SYNCHRONIZATION
        sync_title = QLabel("Data Synchronization")
        sync_title.setStyleSheet(
            "font-size: 18px; font-weight: bold;"
        )

        main_layout.addWidget(sync_title)

        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(15)

        # SEND DATA CARD
        send_card = self.create_sync_card(
            "Send to Box",
            "Transfer learning modules and exercises "
            "from Teacher Portal to the educational box.",
            "Upload Learning Content"
        )

        self.upload_button = send_card.findChild(QPushButton)
        self.upload_button.setEnabled(False)

        # RECEIVE DATA CARD
        receive_card = self.create_sync_card(
            "Receive from Box",
            "Import student answers and exercise results "
            "collected by the educational box.",
            "Import Student Results"
        )

        self.import_button = receive_card.findChild(QPushButton)
        self.import_button.setEnabled(False)

        cards_layout.addWidget(send_card)
        cards_layout.addWidget(receive_card)

        main_layout.addLayout(cards_layout)

        # LAST SYNCHRONIZATION
        info_card = QFrame()
        info_card.setObjectName("card")

        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(22, 18, 22, 18)

        info_title = QLabel("Synchronization Information")
        info_title.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        self.last_sync_label = QLabel("Last synchronization: Never")
        self.last_sync_label.setStyleSheet(
            "color: #8793A5; font-size: 13px;"
        )

        self.sync_status_label = QLabel(
            "Status: Waiting for hardware validation; no real box transfer has been verified"
        )
        self.sync_status_label.setStyleSheet(
            "color: #8793A5; font-size: 13px;"
        )

        self.hardware_note = QLabel(
            "Transport architecture: USB CDC v1 + SD-card fallback. "
            "The portal is prepared for package export and result import, but live hardware validation is still required."
        )
        self.hardware_note.setWordWrap(True)
        self.hardware_note.setStyleSheet("color: #5F6F86; font-size: 12px;")

        info_layout.addWidget(info_title)
        info_layout.addWidget(self.last_sync_label)
        info_layout.addWidget(self.sync_status_label)
        info_layout.addWidget(self.hardware_note)

        main_layout.addWidget(info_card)
        main_layout.addStretch()

    def create_sync_card(self, title, description, button_text):

        card = QFrame()
        card.setObjectName("card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        heading = QLabel(title)
        heading.setStyleSheet(
            "font-size: 16px; font-weight: bold;"
        )

        description_label = QLabel(description)
        description_label.setWordWrap(True)
        description_label.setMinimumHeight(65)
        description_label.setStyleSheet(
            "color: #8793A5; font-size: 12px;"
        )

        button = QPushButton(button_text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)

        layout.addWidget(heading)
        layout.addWidget(description_label)
        layout.addStretch()
        layout.addWidget(button)

        return card
