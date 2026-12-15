"""Static wiring checks for the finance UI served by the application."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_finance_panels_and_contract_rules_are_present_in_served_frontend():
    html = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "app/static/app.js").read_text(encoding="utf-8")
    contracts_js = (ROOT / "app/static/contracts.js").read_text(encoding="utf-8")

    for element_id in (
        "obligation-module",
        "finance-review-module",
        "finance-review-list",
        "finance-processing-status",
        "bank-notice-filter",
        "email-delivery-filter",
        "contract-late-daily-rate",
        "contract-allocation-order",
    ):
        assert f'id="{element_id}"' in html

    assert "request('/finance/obligations')" in app_js
    assert "request('/finance/payment-intents'" in app_js
    assert "request('/payments')" in app_js
    assert "Historial de pagos y comprobantes" in app_js
    assert "request(`/finance/bank-notices?status=${encodeURIComponent(noticeStatus)}`)" in app_js
    assert "request('/finance/processing-status')" in app_js
    assert "pausado en modo de pruebas" in app_js
    assert "request(`/finance/email-deliveries?status=${encodeURIComponent(emailStatus)}`)" in app_js
    assert "delivery.status === 'failed'" in app_js
    assert "email-deliveries/${delivery.id}/retry" in app_js
    assert "function attachReceiptDownload(link, path, paymentId)" in app_js
    assert "fetch(link.href, { headers })" in app_js
    assert "Authorization: `Bearer ${token}`" in app_js
    assert "link.target = '_blank'" not in app_js
    assert "encodeURIComponent(noticeStatus)" in app_js
    assert "request('/finance/unallocated-payments')" in app_js
    assert "late_fee_daily_rate" in contracts_js
    assert "payment_allocation_order" in contracts_js


def test_tenant_can_select_obligations_and_edit_partial_amounts():
    app_js = (ROOT / "app/static/app.js").read_text(encoding="utf-8")

    assert "checkbox.type = 'checkbox'" in app_js
    assert "checkbox.addEventListener('change', () => { amount.disabled = !checkbox.checked; })" in app_js
    assert "amount.max=obligation.available_to_pay" in app_js
    assert "input[type=\"checkbox\"]:checked" in app_js
    assert "amount:Number(form.querySelector(`[data-amount-for=\"${box.dataset.obligationId}\"]`).value)" in app_js


def test_each_logged_in_role_can_configure_and_verify_report_email():
    html = (ROOT / "app/static/index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "app/static/app.js").read_text(encoding="utf-8")

    assert 'id="report-email-module"' in html
    assert 'id="report-email-input"' in html
    assert "request('/auth/me/report-email'" in app_js
    assert "request('/auth/verify-report-email'" in app_js
    assert "No se enviarán datos hasta verificarlo" in app_js
