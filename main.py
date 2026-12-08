import sys
from decimal import Decimal, ROUND_DOWN

from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QApplication, QTableWidgetItem, QMessageBox, QPushButton
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtCore import QRegularExpression

from QDesign.main_iface import Ui_MainWindow
from QDesign.tranfer_iface import Ui_Dialog
from QDesign.earn_iface import Ui_EarnDialog
from QDesign.withdraw_iface import Ui_WithdrawDialog
from terminal import OkxApiInterface, OKXAPIError

format_balance = Decimal("0.00001")
format_total = Decimal("0.01")
app_name = "OKX Trading Assistant"
__version__ = "1.4.0"

class OKXTransferForm(QtWidgets.QDialog):
    """Класс окна формы для трансфера между счетами"""
    def __init__(self, api_client):
        super(OKXTransferForm, self).__init__()
        self.ui = Ui_Dialog()
        self.ui.setupUi(self)

        self.api = api_client
        self.result_message = ""

        regex = QRegularExpression(r"^[0-9]+([.,][0-9]{1,18})?$")
        validator = QRegularExpressionValidator(regex)
        self.ui.editline_amount.setValidator(validator)
        self.ui.btn_OK.clicked.connect(self.send_transfer)
        self.ui.btn_cancel.clicked.connect(self.reject)

    def send_transfer(self):
        """Проверка и отправка трансфера в метод бизнес логики"""
        try:
            self.ui.btn_OK.setEnabled(False)
            currency = self.ui.editline_currency.text().strip()
            amount_str = self.ui.editline_amount.text().strip().replace(',', '.')
            if not amount_str:
                QMessageBox.warning(self, "Warning", "Enter amount value")
                self.ui.btn_OK.setEnabled(True)
                return

            try:
                amount_float = float(amount_str)
                if amount_float <= 0:
                    QMessageBox.warning(self, "Warning", "Amount most be > 0")
                    self.ui.btn_OK.setEnabled(True)
                    return

            except ValueError:
                QMessageBox.critical(self, "Error", "Unexpected simbols. Enter digits only.")
                self.ui.btn_OK.setEnabled(True)
                return

            if self.ui.rb_TM.isChecked():
                directions = "to_funding"
            else:
                directions = "to_trade"

            tx_id = self.api.transfer_funds(currency=currency, amount=amount_str, direction=directions)
            self.result_message = f"Transfer successful! ID: {tx_id}"
            self.accept()
        except OKXAPIError as e:
            self.ui.btn_OK.setEnabled(True)
            QMessageBox.critical(self, "Error", str(e))


class OKXWithdrowForm(QtWidgets.QDialog):
    """Класс окна формы для вывода средств наружу"""
    def __init__(self, api_client):
        super(OKXWithdrowForm, self).__init__()
        self.ui = Ui_WithdrawDialog()
        self.ui.setupUi(self)

        self.api = api_client
        self.result_message = ""

        self.ui.btn_getlim.clicked.connect(self.get_withdrawal_lim)
        self.ui.btn_withdraw.clicked.connect(self.send_withdrawal)
        self.ui.btn_cancel.clicked.connect(self.reject)

    def send_withdrawal(self):
        ccy = self.ui.editline_ccy.text().strip()
        if not ccy:
            QMessageBox.critical(self, "Error", "Enter ticker (for example, USDT)")
            return

        amount_crypto = self.ui.editline_amount.text().strip().replace(',', '.')
        if not amount_crypto:
            QMessageBox.critical(self, "Error", "Error, Please specify the order size.")
            return
        if float(amount_crypto) <= 0:
            QMessageBox.critical(self, "Error", "Error The volume must be greater than zero.")
            return

        to_address = self.ui.editline_addr.text().strip()
        if not to_address:
            QMessageBox.critical(self, "Error", "Enter Address Wallet to transfer and check!")
            return

        chain = self.ui.editline_chain.text().strip()
        if not chain:
            QMessageBox.critical(self, "Error", "Enter Chain correct (for example USDT-TRC20")
            return

        try:
            wd_id = self.api.execute_withdrawal(ccy, amount_crypto, to_address, chain)
            self.result_message = f"Transfer successful! ID: {wd_id}"
            self.accept()
        except OKXAPIError as e:
            QMessageBox.critical(self, "Error", str(e))
            return

    def get_withdrawal_lim(self):
        """Получение лимитов по выводам средств"""
        self.ui.table_limits.clear()

        self.ui.table_limits.setColumnCount(5)
        self.ui.table_limits.setColumnWidth(0, 50)
        self.ui.table_limits.setColumnWidth(1, 100)
        self.ui.table_limits.setColumnWidth(2, 100)
        self.ui.table_limits.setColumnWidth(3, 100)
        self.ui.table_limits.setColumnWidth(4, 100)
        self.ui.table_limits.setHorizontalHeaderLabels(["Ticker", "Chain", "Min WD", "max WD", "Fee"])

        ccy = self.ui.editline_ccy.text().strip()
        if not ccy:
            QMessageBox.critical(self, "Error", "Enter ticker (for example, USDT)")
            return
        try:
            data = self.api.get_withdraw_limits(ccy=ccy)
        except OKXAPIError as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        self.ui.table_limits.setRowCount(len(data))

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col >= 2:
                    formatted_value = str(Decimal(value).quantize(format_balance, rounding=ROUND_DOWN))
                else:
                    formatted_value = str(value)
                self.ui.table_limits.setItem(row, col, QTableWidgetItem(formatted_value))


class OKXEarnForm(QtWidgets.QDialog):
    """Класс окна формы управления Earn"""
    def __init__(self, api_client):
        super(OKXEarnForm, self).__init__()
        self.ui = Ui_EarnDialog()
        self.ui.setupUi(self)

        self.api = api_client
        self.result_message = ""

        self.ui.btn_getE.clicked.connect(lambda: self.get_earn_balance("save"))
        self.ui.btn_getS.clicked.connect(lambda: self.get_earn_balance("stk"))
        self.ui.btn_offers.clicked.connect(self.get_offers)
        self.ui.btn_depE.clicked.connect(lambda: self.earn_order("purchase"))
        self.ui.btn_withE.clicked.connect(lambda: self.earn_order("redempt"))
        self.ui.btn_purS.clicked.connect(lambda: self.stk_order("purchase"))
        self.ui.btn_cancS.clicked.connect(lambda: self.stk_order("cancel"))
        self.ui.btn_close.clicked.connect(self.reject)

    def get_earn_balance(self, type: str = "save"):
        """Получение Earn баланса с выводом в таблицу"""
        self.ui.table_balearn.clear()

        self.ui.table_balearn.setColumnCount(5)
        self.ui.table_balearn.setColumnWidth(1, 150)
        self.ui.table_balearn.setColumnWidth(2, 150)
        self.ui.table_balearn.setColumnWidth(3, 100)
        self.ui.table_balearn.setColumnWidth(4, 50)
        self.ui.table_balearn.setHorizontalHeaderLabels(["Ticker", "Amount", "Earning", "Orderid", "Type"])

        ccy = self.ui.editline_symbol.text().strip()
        if not ccy:
            ccy = None

        try:
            if type == "save":
                data = self.api.earn_balance(ccy=ccy)
            elif type == "stk":
                data = self.api.staking_balance(ccy=ccy)
        except OKXAPIError as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        self.ui.table_balearn.setRowCount(len(data))

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col == 1 or col == 2:
                    formatted_value = str(Decimal(value).quantize(format_balance, rounding=ROUND_DOWN))
                else:
                    formatted_value = str(value)
                self.ui.table_balearn.setItem(row, col, QTableWidgetItem(formatted_value))

    def earn_order(self, side: str):
        ticker = self.ui.editline_symbol.text().strip()
        if not ticker:
            QMessageBox.critical(self, "Error", "Enter ticker (for example, USDT)")
            return
        amount_crypto = self.ui.editline_amount.text().strip().replace(',', '.')

        if not amount_crypto:
            QMessageBox.critical(self, "Error", "Error, Please specify the order size.")
            return

        try:
            if float(amount_crypto) <= 0:
                QMessageBox.critical(self, "Error", "Error The volume must be greater than zero.")
                return

            self.ui.btn_depE.setEnabled(False)
            self.ui.btn_withE.setEnabled(False)
            self.ui.btn_purS.setEnabled(False)
            self.ui.btn_cancS.setEnabled(False)

            order_id = self.api.send_earn_order(ccy=ticker, amt=amount_crypto, side=side)

            self.ui.editline_symbol.setText("")
            self.ui.editline_amount.setText("")
            self.result_message = f"Operation successful! ID: {order_id}"
            self.accept()

        except ValueError:
            QMessageBox.critical(self, "Error", "Error, The “Amount” fields must contain only numbers.")
        except OKXAPIError as e:
            QMessageBox.critical(self, f"API Error {str(e)}")
        except Exception as e:
            QMessageBox.critical(self, f"System error {str(e)}")
        finally:
            self.ui.btn_depE.setEnabled(True)
            self.ui.btn_withE.setEnabled(True)
            self.ui.btn_purS.setEnabled(True)
            self.ui.btn_cancS.setEnabled(True)

    def stk_order(self, side: str):

        ticker = self.ui.editline_symbol.text().strip()
        amount_crypto = self.ui.editline_amount.text().strip().replace(',', '.')
        order_id = self.ui.editline_orderid.text().strip()
        protocoltype = self.ui.editline_type.text().strip()

        if side == "purchase":
            if not ticker:
                QMessageBox.critical(self, "Error", "Enter ticker (for example, USDT)")
                return

            if not amount_crypto:
                QMessageBox.critical(self, "Error", "Error, Please specify the order size.")
                return
            if float(amount_crypto) <= 0:
                QMessageBox.critical(self, "Error", "Error The volume must be greater than zero.")
                return

        elif side == "cancel":
            if not order_id:
                QMessageBox.critical(self, "Error", "Error, Please specify the order ID.")
                return
            if not protocoltype:
                protocoltype = "defi"

        try:
            self.ui.btn_depE.setEnabled(False)
            self.ui.btn_withE.setEnabled(False)
            self.ui.btn_purS.setEnabled(False)
            self.ui.btn_cancS.setEnabled(False)

            order_id = self.api.send_stk_order(ccy=ticker, amt=amount_crypto, ordid=order_id, ptype=protocoltype, side=side)

            self.ui.editline_symbol.setText("")
            self.ui.editline_amount.setText("")
            self.ui.editline_orderid.setText("")
            self.ui.editline_type.setText("")
            self.result_message = f"Operattion successful! ID: {order_id}"
            self.accept()

        except ValueError:
            QMessageBox.critical(self, "Error", "Error, The “Amount” fields must contain only numbers.")
        except OKXAPIError as e:
            QMessageBox.critical(self, f"API Error {str(e)}")
        except Exception as e:
            QMessageBox.critical(self, f"System error {str(e)}")
        finally:
            self.ui.btn_depE.setEnabled(True)
            self.ui.btn_withE.setEnabled(True)
            self.ui.btn_purS.setEnabled(True)
            self.ui.btn_cancS.setEnabled(True)

    def get_offers(self):
        """Получение Offers по стейкингу"""
        self.ui.table_balearn.clear()

        self.ui.table_balearn.setColumnCount(4)
        self.ui.table_balearn.setColumnWidth(0, 50)
        self.ui.table_balearn.setColumnWidth(1, 100)
        self.ui.table_balearn.setColumnWidth(2, 100)
        self.ui.table_balearn.setColumnWidth(4, 50)
        self.ui.table_balearn.setHorizontalHeaderLabels(["Ticker", "ProductID", "protocolType", "APY"])

        ccy = self.ui.editline_symbol.text().strip()
        if not ccy:
            ccy = None

        try:
            data = self.api.get_stk_offers(ccy=ccy)
        except OKXAPIError as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        self.ui.table_balearn.setRowCount(len(data))

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col == 3:
                    formatted_value = str(Decimal(value)*100)
                else:
                    formatted_value = str(value)
                self.ui.table_balearn.setItem(row, col, QTableWidgetItem(formatted_value))


class OKXTradeMainWindow(QtWidgets.QMainWindow):
    """Класс основной формы приложения, связь с бизнес логикой"""

    def __init__(self):
        super(OKXTradeMainWindow, self).__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.okx_client_api = OkxApiInterface()

        # Headers
        self.ui.label_head.setText("Simple Trading Assistant for OKX Market")
        self.setWindowTitle(f"{app_name} — ver {__version__}")

        # Menu Configuration
        self.ui.actionTransfer.triggered.connect(self.open_transfer)
        self.ui.actionEarn.triggered.connect(self.open_earn)
        self.ui.actionWithdrawal.triggered.connect(self.open_withdrawal)

        # Btn Configuration
        self.ui.btn_getbal.clicked.connect(self.get_ballance)
        self.ui.btn_getord.clicked.connect(self.get_orders)
        self.ui.btn_total.clicked.connect(self.get_total)
        self.ui.btn_history.clicked.connect(lambda:  self.get_history(False))
        self.ui.btn_archive.clicked.connect(lambda: self.get_history(True))
        self.ui.btn_buy.clicked.connect(lambda: self.send_order("buy"))
        self.ui.btn_sell.clicked.connect(lambda: self.send_order("sell"))
        self.ui.btn_exit.clicked.connect(QtWidgets.QApplication.instance().quit)

        # LineEdit configuration
        regex = QRegularExpression(r"^[0-9]+([.,][0-9]{1,10})?$")
        validator = QRegularExpressionValidator(regex)
        self.ui.editline_price.setValidator(validator)
        self.ui.editline_amount_usdt.setValidator(validator)
        self.ui.editline_amount_crypto.setValidator(validator)

        self.table_main = self.ui.tableWidget_main


    def get_total(self):
        """Получение полного баланса аккаунта"""
        result = self.okx_client_api.get_asset_val()
        formatted_value = str(Decimal(result).quantize(format_total, rounding=ROUND_DOWN))

        self.ui.label_totalbalance.setText(f"Total: {formatted_value}")

    def get_ballance(self):
        """Получение баланса с выводом в таблицу"""
        self.table_main.clear()

        self.table_main.setColumnCount(3)
        self.table_main.setColumnWidth(1, 200)
        self.table_main.setColumnWidth(2, 200)
        self.table_main.setHorizontalHeaderLabels(["Ticker", "Balance", "Balance in USDT"])

        try:
            if self.ui.rb_main.isChecked():
                data = self.okx_client_api.get_balance_funding()
            elif self.ui.rb_trade.isChecked():
                data = self.okx_client_api.get_balace_trade()
            else:
                data = []

        except OKXAPIError as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(str(e))
            return

        except Exception as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(f"System error: {str(e)}")
            return

        self.ui.statusbar.setStyleSheet("color: green;")
        self.ui.statusbar.showMessage(f"Successful get balance", 5000)
        self.table_main.setRowCount(len(data)+1) #Доп строка для вывода суммы
        balance_summe = 0.00

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col == 1 or col == 2:
                    formatted_value = str(Decimal(value).quantize(format_balance, rounding=ROUND_DOWN))
                else:
                    formatted_value = str(value)
                self.table_main.setItem(row, col, QTableWidgetItem(formatted_value))
            balance_summe += float(self.table_main.item(row, 2).text())
        row_forsumm = len(data)
        self.table_main.setItem(row_forsumm, 0, self.create_bold_item("Total:"))
        self.table_main.setItem(row_forsumm, 2, self.create_bold_item(str(round(balance_summe, 2))))

    def get_orders(self):
        """Получение всех активных ордеров с выводом в таблицу"""
        self.table_main.clear()

        self.table_main.setColumnCount(9)
        self.table_main.setColumnWidth(0, 100)
        self.table_main.setColumnWidth(1, 150)
        self.table_main.setColumnWidth(2, 30)
        self.table_main.setColumnWidth(3, 100)
        self.table_main.setColumnWidth(4, 100)
        self.table_main.setColumnWidth(5, 100)
        self.table_main.setColumnWidth(6, 50)
        self.table_main.setColumnWidth(7, 50)
        self.table_main.setColumnWidth(8, 50)
        self.table_main.setHorizontalHeaderLabels(["Ticker", "Date-Time", "Type",
                                                   "Price", "Amount", "Total_USDT",
                                                   "Status", "ID", "Actions"])

        try:
            data = self.okx_client_api.get_orders()

        except OKXAPIError as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(str(e))
            return

        except Exception as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(f"System error: {str(e)}")
            return

        self.ui.statusbar.setStyleSheet("color: green;")
        self.ui.statusbar.showMessage(f"Successful get orders", 5000)
        self.table_main.setRowCount(len(data))

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col == 3 or col == 4:
                    formatted_value = str(Decimal(value).quantize(format_balance, rounding=ROUND_DOWN))
                else:
                    formatted_value = str(value)
                self.table_main.setItem(row, col, QTableWidgetItem(formatted_value))

            cancel_btn = QPushButton("del")
            cancel_btn.setStyleSheet("color: red; font-weight: bold;")
            ordid = self.table_main.item(row, 7).text()
            ordticker = self.table_main.item(row, 0).text()
            cancel_btn.clicked.connect(lambda checked, t=ordticker, oid=ordid: self.on_cancel_clicked(t, oid))
            self.table_main.setCellWidget(row, 8, cancel_btn)

    def get_history(self, is_archive: bool = False):
        """Получение итории всех ордеров за период с выводом в таблицу"""
        self.table_main.clear()

        self.table_main.setColumnCount(10)
        self.table_main.setColumnWidth(0, 50)
        self.table_main.setColumnWidth(1, 150)
        self.table_main.setColumnWidth(2, 50)
        self.table_main.setColumnWidth(3, 80)
        self.table_main.setColumnWidth(4, 80)
        self.table_main.setColumnWidth(5, 100)
        self.table_main.setColumnWidth(6, 80)
        self.table_main.setColumnWidth(7, 50)
        self.table_main.setColumnWidth(8, 50)
        self.table_main.setColumnWidth(9, 100)
        self.table_main.setHorizontalHeaderLabels(["OrdId", "Date-Time", "side", "Instrument",
                                                   "Type", "Price", "Amount", "Size",
                                                   "State", "Fee"])

        try:
            data = self.okx_client_api.get_history(is_archive)

        except OKXAPIError as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(str(e))
            return

        except Exception as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(f"System error: {str(e)}")
            return

        self.ui.statusbar.setStyleSheet("color: green;")
        self.ui.statusbar.showMessage(f"Successful get history", 5000)
        self.table_main.setRowCount(len(data))

        for row, record in enumerate(data):
            for col, value in enumerate(record.values()):
                if value is None:
                    formatted_value = ""
                elif col == 5 or col == 6:
                    formatted_value = str(Decimal(value).quantize(format_balance, rounding=ROUND_DOWN))
                else:
                    formatted_value = str(value)
                self.table_main.setItem(row, col, QTableWidgetItem(formatted_value))

    def send_order(self, side: str):
        """Размещение нового ордера в SPOPT торговле"""
        ticker = self.ui.editline_ticker.text().strip()
        if not ticker:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage("Error, Enter ticker (for example, BTC-USDT)")
            return

        ord_type = "limit" if self.ui.rb_limit.isChecked() else "market"

        price_str = None
        if ord_type == "limit":
            price_str = self.ui.editline_price.text().strip().replace(',', '.')
            if not price_str or float(price_str) <= 0:
                self.ui.statusbar.setStyleSheet("color: red;")
                self.ui.statusbar.showMessage("Error, A limit order requires a correct price.")
                return

        amount_crypto = self.ui.editline_amount_crypto.text().strip().replace(',', '.')
        amount_usdt = self.ui.editline_amount_usdt.text().strip().replace(',', '.')

        if amount_crypto and amount_usdt:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage("Error, Fill in only one field: either the amount of cryptocurrency or USDT.")
            return
        if not amount_crypto and not amount_usdt:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage("Error, Please specify the order size.")
            return

        is_usdt = bool(amount_usdt)
        target_amount = amount_usdt if is_usdt else amount_crypto

        try:
            if float(target_amount) <= 0:
                self.ui.statusbar.setStyleSheet("color: red;")
                self.ui.statusbar.showMessage("Error The volume must be greater than zero.")
                return

            self.ui.btn_buy.setEnabled(False)
            self.ui.btn_sell.setEnabled(False)

            order_id = self.okx_client_api.place_spot_order(
                inst_id=ticker,
                side=side,
                ord_type=ord_type,
                amount_str=target_amount,
                price_str=price_str,
                is_usdt=is_usdt
            )

            self.ui.statusbar.setStyleSheet("color: green;")
            self.ui.statusbar.showMessage(f"Successful, The order was successfully placed! ID: {order_id}")
            self.ui.editline_ticker.setText("")
            self.ui.editline_price.setText("")
            self.ui.editline_amount_usdt.setText("")
            self.ui.editline_amount_crypto.setText("")

        except ValueError:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage("Error, The “Amount” and “Price” fields must contain only numbers.")
        except OKXAPIError as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(f"API Error {str(e)}")
        except Exception as e:
            self.ui.statusbar.setStyleSheet("color: red;")
            self.ui.statusbar.showMessage(f"System error {str(e)}")
        finally:
            self.ui.btn_buy.setEnabled(True)
            self.ui.btn_sell.setEnabled(True)

    def open_transfer(self):
        """Метод открывает окно трансферов"""
        transfer_form = OKXTransferForm(self.okx_client_api)
        if transfer_form.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            status_result = transfer_form.result_message
            self.ui.statusbar.setStyleSheet("color: blue;")
            self.ui.statusbar.showMessage(status_result, 5000)

    def open_earn(self):
        """Метод открывает окно управления Earn"""
        earn_form = OKXEarnForm(self.okx_client_api)
        if earn_form.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            status_result = earn_form.result_message
            self.ui.statusbar.setStyleSheet("color: blue;")
            self.ui.statusbar.showMessage(status_result, 5000)

    def open_withdrawal(self):
        """Метод открывает окно управления Withdrawal"""
        withdraw_form = OKXWithdrowForm(self.okx_client_api)
        if withdraw_form.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            status_result = withdraw_form.result_message
            self.ui.statusbar.setStyleSheet("color: blue;")
            self.ui.statusbar.showMessage(status_result, 5000)

    def on_cancel_clicked(self, ticker: str, order_id: str):
        """Обработчик нажатия на кнопку удаления ордера"""

        reply = QMessageBox.question(self,
                                     "Confirmation",
                                     f"Are you shure cancel this order {order_id}?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            success = self.okx_client_api.cancel_spot_order(ticker, order_id)

            if success:
                self.remove_row_by_order_id(order_id)
            else:
                self.ui.statusbar.setStyleSheet("color: red;")
                self.ui.statusbar.showMessage("Error, The order could not be canceled on the exchange.")

    def remove_row_by_order_id(self, order_id: str):
        """Безопасный поиск и удаление строки по ID ордера"""
        for row in range(self.table_main.rowCount()):
            item = self.table_main.item(row, 7)
            if item and item.text() == order_id:
                self.table_main.removeRow(row)
                break

    def create_bold_item(self, text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        font = item.font()
        font.setBold(True)
        item.setFont(font)
        return item


def create_application():
    """Запуск модуля основного приложения"""
    app = QApplication(sys.argv)
    main_window = OKXTradeMainWindow()
    main_window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    create_application()
