Nothing to configure here: everything (on/off switch, intervals, timeout,
threshold) is set in **Accounting ‣ Configuration ‣ Settings ‣
Argentinean Localization ‣ ARCA server status**, provided by
``l10n_ar_arca_status_monitor``.

``l10n_ar_arca_status_monitor`` lives in the
`account-financial-tools <https://github.com/devzinapsia/account-financial-tools>`_
repository, so both repositories must be in the addons path.

The module is not installed automatically: install it on the databases
that use the point of sale.

Point of sale users (**Point of Sale ‣ User**) see the indicator. The
**Check now** button in its detail is only offered to accounting
administrators.
