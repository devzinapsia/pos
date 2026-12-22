# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ProductLabelLayout(models.TransientModel):
    _inherit = "product.label.layout"

    print_format = fields.Selection(
        selection_add=[("comandera_label", "Label for comandera with price")],
        ondelete={"comandera_label": "set default"},
    )

    def _get_report_xml_id(self):
        if self.print_format == "comandera_label":
            return "pos_label_national_tax_price.report_product_template_label_comandera"
        return super()._get_report_xml_id()

    def _get_label_template_xml_id(self):
        if self.print_format == "comandera_label":
            return "pos_label_national_tax_price.report_simple_label_comandera"
        return super()._get_label_template_xml_id()

    def _prepare_label_values(self, product, barcode_value, copies, packaging, **kwargs):
        values = super()._prepare_label_values(product, barcode_value, copies, packaging, **kwargs)
        if self.print_format == "comandera_label":
            # This label always shows the price, and needs it as a number to
            # take the national taxes out of it.
            currency = self.pricelist_id.currency_id or product.currency_id
            values.update(
                comandera_is_variant=product.is_product_variant and product._name == "product.product",
                comandera_product_id=product.id,
                comandera_price=self.pricelist_id._get_product_price(product, 1, currency=currency, uom=packaging),
                comandera_currency_id=currency.id,
            )
        return values
