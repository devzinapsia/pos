/* global posmodel */
import * as Chrome from "@point_of_sale/../tests/pos/tours/utils/chrome_util";
import * as Dialog from "@point_of_sale/../tests/generic_helpers/dialog_util";
import * as PaymentScreen from "@point_of_sale/../tests/pos/tours/utils/payment_screen_util";
import * as ProductScreen from "@point_of_sale/../tests/pos/tours/utils/product_screen_util";
import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("ArcaStatusPosTour", {
    steps: () =>
        [
            Chrome.startPoS(),
            Dialog.confirm("Open Register"),
            {
                content: "ARCA is down: open the detail",
                trigger: ".pos-topheader .o_arca_status_pill_down",
                run: "click",
            },
            {
                content: "the detail shows the service",
                trigger: ".modal .o_arca_status_panel:has(.alert-danger):contains('WSFE')",
            },
            {
                content: "ask for a check",
                trigger: ".modal .o_arca_status_panel button:enabled",
                run: "click",
            },
            {
                content: "the open dialog follows the state of the store",
                trigger: ".modal .o_arca_status_panel button:disabled",
            },
            {
                content: "close the detail",
                trigger: ".modal-footer .btn-primary",
                run: "click",
            },
            ProductScreen.clickDisplayedProduct("ARCA test product"),
            ProductScreen.clickPayButton(),
            // The Argentine localization invoices every order by default.
            PaymentScreen.isInvoiceButtonChecked(),
            {
                content: "the payment screen warns once",
                trigger: ".payment-screen:has(.o_arca_payment_warning.alert-danger)",
                run: () => {
                    const warnings = document.querySelectorAll(".o_arca_payment_warning");
                    if (warnings.length !== 1) {
                        throw new Error(`Expected 1 warning, found ${warnings.length}`);
                    }
                },
            },
            PaymentScreen.clickInvoiceButton(false),
            {
                content: "no invoice, no warning",
                trigger: ".payment-screen:not(:has(.o_arca_payment_warning))",
            },
            PaymentScreen.clickInvoiceButton(),
            {
                content: "warning again; pretend that ARCA is only slow",
                trigger: ".o_arca_payment_warning.alert-danger",
                run: () => {
                    const status = posmodel.arcaState.status;
                    posmodel.arcaState.status = {
                        ...status,
                        state: "degraded",
                        service_states: { ...status.service_states, wsfe: "degraded" },
                    };
                },
            },
            {
                content: "softer warning; read the real status from the server",
                trigger: ".o_arca_payment_warning.alert-warning",
                run: () => posmodel.refreshArcaStatus(),
            },
            {
                content: "back to the real status",
                trigger: ".o_arca_payment_warning.alert-danger",
            },
            {
                content: "it never blocks the validation",
                trigger: ".payment-screen button.validation-button.next:enabled",
            },
        ].flat(),
});
