from tiger_local.redaction import account_for_audit, redact


def test_redact_masks_sensitive_keys():
    payload = [{"account": "DU12345678", "cash": 100, "nested": {"token": "abcdef"}}]
    assert redact(payload) == [{"account": "******5678", "cash": 100, "nested": {"token": "****cdef"}}]


def test_account_for_audit_masks_account_id():
    assert account_for_audit("DU12345678") == "******5678"
