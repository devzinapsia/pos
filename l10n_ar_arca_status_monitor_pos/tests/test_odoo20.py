from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingHttpCommon
from odoo.addons.l10n_ar.tests.common import TestArCommon
from odoo.addons.l10n_ar_arca_status_monitor.models.arca_service_status import PARAM_PREFIX


@tagged("post_install_l10n", "post_install", "-at_install")
class TestArcaStatusPosScreen(AccountTestInvoicingHttpCommon, TestArCommon):
    _test_user_groups = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.company.l10n_ar_afip_ws_environment = "production"
        cls.env["ir.config_parameter"].sudo().set_bool(PARAM_PREFIX + "enabled", True)
        cls.env["arca.service.status"].search([]).in_use = False
        cls.status = cls.env["arca.service.status"]._get_or_create_status("wsfe", "production")
        cls.status.in_use = True
        no_response = {"responded": False, "error": "timed out"}
        cls.status._apply_probe_result(no_response, "cron")
        cls.status._apply_probe_result(no_response, "cron")

        invoice_journal = cls.company_data["default_journal_sale"].copy({
            "name": "ARCA web service",
            "code": "ARCWS",
            "l10n_ar_afip_pos_number": 77,
            "l10n_ar_afip_pos_system": "RAW_MAW",
        })
        cash_method = cls.env["pos.payment.method"].sudo().create({
            "name": "Cash",
            "type": "cash",
            "journal_id": cls.company_data["default_journal_cash"].id,
            "company_id": cls.company.id,
        })
        cls.config = cls.env["pos.config"].sudo().create({
            "name": "ARCA shop",
            "journal_id": invoice_journal.id,
            "payment_method_ids": [(6, 0, cash_method.ids)],
        })
        cls.pos_user = new_test_user(
            cls.env, login="arca_pos",
            groups="base.group_user,point_of_sale.group_pos_user,account.group_account_manager",
            company_id=cls.company.id, company_ids=[(6, 0, cls.company.ids)],
        )
        cls.product_a.write({"name": "ARCA test product", "available_in_pos": True})

    def test_pos_screen(self):
        self.assertEqual(self.status.state, "down")
        self.config.with_user(self.pos_user).open_ui()
        self.start_tour(f"/pos/ui/{self.config.id}", "ArcaStatusPosTour", login="arca_pos")
        self.assertTrue(self.env["arca.service.status"]._is_manual_check_pending())

    def test_pos_small_screen(self):
        self.config.with_user(self.pos_user).open_ui()
        self.browser_size = "375x667"
        self.touch_enabled = True
        self.start_tour(f"/pos/ui/{self.config.id}", "ArcaStatusPosTour", login="arca_pos")

    def test_session_data(self):
        record = self.env["pos.config"]._load_pos_data_read(self.config, self.config)[0]
        self.assertTrue(record["_arca_status"]["visible"])
        self.assertEqual(record["_arca_status"]["service_states"]["wsfe"], "down")
        self.assertEqual(record["_arca_invoice_service"], "wsfe")

    def test_session_data_never_breaks(self):
        with patch.object(
            type(self.env["arca.service.status"]), "get_ui_status", side_effect=RuntimeError("boom")
        ), self.assertLogs("odoo.addons.l10n_ar_arca_status_monitor_pos.models.pos_config", "WARNING"):
            record = self.env["pos.config"]._load_pos_data_read(self.config, self.config)[0]
        self.assertEqual(record["_arca_status"], {"visible": False})

    def test_pos_user_only_reads(self):
        cashier = new_test_user(
            self.env, login="arca_cashier", groups="base.group_user,point_of_sale.group_pos_user",
            company_id=self.company.id, company_ids=[(6, 0, self.company.ids)],
        )
        status = self.status.with_user(cashier)
        self.assertEqual(status.state, "down")
        self.assertTrue(status.get_ui_status()["visible"])
        for operation in ("write", "create", "unlink"):
            with self.subTest(operation=operation), self.assertRaises(AccessError):
                status.check_access(operation)
