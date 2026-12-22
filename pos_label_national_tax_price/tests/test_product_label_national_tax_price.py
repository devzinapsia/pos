# Part of Odoo. See LICENSE file for full copyright and licensing details.

import json

from lxml import html as lxml_html

from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProductLabelNationalTaxPrice(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.vat_group = cls.env["account.tax.group"].create(
            {
                "name": "VAT 21% (test)",
                "l10n_ar_vat_afip_code": "5",
            }
        )
        cls.vat_tax = cls.env["account.tax"].create(
            {
                "name": "VAT 21% (test)",
                "amount": 21,
                "amount_type": "percent",
                "tax_group_id": cls.vat_group.id,
                "price_include_override": "tax_included",
            }
        )
        cls.iibb_group = cls.env["account.tax.group"].create(
            {
                "name": "IIBB perception (test)",
                "l10n_ar_tribute_afip_code": "07",
            }
        )
        cls.iibb_tax = cls.env["account.tax"].create(
            {
                "name": "IIBB perception 3% (test)",
                "amount": 3,
                "amount_type": "percent",
                "tax_group_id": cls.iibb_group.id,
                "price_include_override": "tax_included",
            }
        )
        cls.product = cls.env["product.product"].create(
            {
                "name": "Test Product",
                "list_price": 121.0,
                "taxes_id": [(6, 0, (cls.vat_tax + cls.iibb_tax).ids)],
            }
        )
        cls.report_model = cls.env["report.pos_label_national_tax_price.comandera_label"]
        cls.report_action = cls.env.ref("pos_label_national_tax_price.report_product_template_label_comandera")

    def test_price_without_national_taxes_excludes_only_national_taxes(self):
        """Only the VAT (a national tax) is excluded; the provincial IIBB
        perception, even though price-included, must remain in the amount.

        Both taxes are price-included with the same sequence, so Odoo's tax
        engine back-solves them jointly: base * (1 + 0.21 + 0.03) = 121, i.e.
        base = 97.5806..., VAT = 20.4919..., IIBB = 2.9274...
        121 - VAT = 100.5081..., which rounds to 100.51.
        """
        price_without_national_taxes = self.report_model._get_price_without_national_taxes(
            self.product, self.product.list_price
        )
        self.assertAlmostEqual(price_without_national_taxes, 100.51, places=2)

    def test_price_without_national_taxes_no_taxes_returns_same_price(self):
        product_no_tax = self.env["product.product"].create(
            {"name": "Test Product No Tax", "list_price": 50.0, "taxes_id": [(5, 0, 0)]}
        )
        price = self.report_model._get_price_without_national_taxes(product_no_tax, product_no_tax.list_price)
        self.assertEqual(price, product_no_tax.list_price)

    def test_wizard_routes_to_comandera_report(self):
        wizard = self.env["product.label.layout"].create(
            {
                "print_format": "comandera_label",
                "product_ids": [(6, 0, self.product.ids)],
                "custom_quantity": 1,
            }
        )
        xml_id, data = wizard._prepare_report_data()
        self.assertEqual(
            xml_id,
            "pos_label_national_tax_price.report_product_template_label_comandera",
        )
        self.assertEqual(len(data["labels"]), 1)
        self.assertEqual(data["labels"][0]["copies"], 1)
        self.assertEqual(data["labels"][0]["comandera_product_id"], self.product.id)
        self.assertEqual(data["labels"][0]["comandera_price"], 121.0)

    def test_report_renders_without_error(self):
        wizard = self.env["product.label.layout"].create(
            {
                "print_format": "comandera_label",
                "product_ids": [(6, 0, self.product.ids)],
                "custom_quantity": 1,
            }
        )
        xml_id, data = wizard._prepare_report_data()
        # Mimic the JSON round-trip the report controller normally does on
        # `data` before it reaches the report values method.
        data = json.loads(json.dumps(data))
        html, _report_type = (
            self.env["ir.actions.report"]
            .with_context(lang="en_US")
            ._render_qweb_html(xml_id, [self.product.id], data=data)
        )
        self.assertIn(b"Amount without national taxes", html)

    def test_paperformat_height_scales_with_label_count(self):
        """The continuous-roll page height must be computed from the actual
        number of labels being printed in that job (each label's own 40mm,
        cut-guide row included, plus a small page margin), not a fixed
        value - regression test for a bug where printing a single label
        used a leftover, much taller page.
        """
        paperformat_one = self.report_action.with_context(pos_label_comandera_count=1).get_paperformat()
        self.assertEqual(paperformat_one.page_width, 72)
        self.assertEqual(paperformat_one.page_height, 48)  # 1*40 + 2*4 margin

        paperformat_three = self.report_action.with_context(pos_label_comandera_count=3).get_paperformat()
        self.assertEqual(paperformat_three.page_height, 128)  # 3*40 + 2*4 margin

    def test_name_font_size_steps_down_for_long_names(self):
        short_name_product = self.env["product.product"].create(
            {"name": "Short Name Product", "list_price": 10.0}
        )
        long_name_product = self.env["product.product"].create(
            {
                "name": "A Very Long Product Name That Will Not Fit In Two Lines At The Normal Size",
                "list_price": 10.0,
            }
        )
        self.assertEqual(self.report_model._get_name_font_size_em(short_name_product), 1.3)
        self.assertEqual(self.report_model._get_name_font_size_em(long_name_product), 1.0)

    def _render(self, **values):
        wizard = self.env["product.label.layout"].create({
            "print_format": "comandera_label", "custom_quantity": 1, **values,
        })
        xml_id, data = wizard._prepare_report_data()
        html, _report_type = (
            self.env["ir.actions.report"].with_context(lang="en_US")
            ._render_qweb_html(xml_id, None, data=json.loads(json.dumps(data)))
        )
        root = lxml_html.fromstring(html)
        return [" ".join(node.text_content().split()) for node in root.find_class("o_comandera_label")]

    def test_one_label_per_copy_for_variants_and_templates(self):
        other = self.env["product.template"].create({"name": "Other Product", "list_price": 50.0, "taxes_id": [(5, 0, 0)]})
        labels = self._render(product_ids=[(6, 0, self.product.ids)], custom_quantity=3)
        self.assertEqual(len(labels), 3)
        self.assertIn("Test Product", labels[0])
        self.assertIn("100.51", labels[0])
        self.assertIn("121.00", labels[0])
        labels = self._render(product_tmpl_ids=[(6, 0, (self.product.product_tmpl_id + other).ids)])
        self.assertEqual(len(labels), 2)
        self.assertIn("Other Product", " ".join(labels))

    def test_pricelist_price_even_without_the_price_option(self):
        """The option to hide the price belongs to the core labels: this one
        always prints it, taken from the chosen pricelist."""
        pricelist = self.env["product.pricelist"].create({
            "name": "Counter price",
            "item_ids": [(0, 0, {"compute_price": "fixed", "fixed_price": 60.5, "applied_on": "3_global"})],
        })
        labels = self._render(
            product_ids=[(6, 0, self.product.ids)], pricelist_id=pricelist.id, with_price=False,
        )
        self.assertIn("60.50", labels[0])

    def test_page_height_follows_the_copies(self):
        """The PDF of a print job is as tall as its labels."""
        heights = []

        def render_html(report, report_ref, docids, data=None):
            heights.append(report._get_report(report_ref).get_paperformat().page_height)
            return b"", "html"

        self.patch(self.registry["ir.actions.report"], "_render_qweb_html", render_html)
        wizard = self.env["product.label.layout"].create({
            "print_format": "comandera_label", "product_ids": [(6, 0, self.product.ids)], "custom_quantity": 3,
        })
        xml_id, data = wizard._prepare_report_data()
        self.env["ir.actions.report"]._render_qweb_pdf(xml_id, None, data=json.loads(json.dumps(data)))
        self.assertEqual(heights, [128])

    def test_other_formats_unchanged(self):
        for print_format in ("dymo", "2x7", "zpl"):
            with self.subTest(print_format=print_format):
                wizard = self.env["product.label.layout"].create({
                    "print_format": print_format, "product_ids": [(6, 0, self.product.ids)],
                })
                xml_id, data = wizard._prepare_report_data()
                self.assertTrue(xml_id.startswith("product."))
                self.assertTrue(data["label_template"].startswith("product."))
                self.assertNotIn("comandera_price", data["labels"][0])

    def test_wizard_view(self):
        view = self.env.ref("product.product_label_layout_form")
        arch = self.env["product.label.layout"].get_view(view.id, "form")["arch"]
        self.assertIn("print_format == 'comandera_label'", arch)
