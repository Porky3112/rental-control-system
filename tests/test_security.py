from app.core.security import hash_password, verify_password, create_access_token, decode_token

def test_password_hash_roundtrip():
    hashed=hash_password("Long-strong-password-123!")
    assert hashed!="Long-strong-password-123!"
    assert verify_password("Long-strong-password-123!",hashed)
    assert not verify_password("wrong",hashed)

def test_token_roundtrip():
    token=create_access_token("person@example.com")
    assert decode_token(token)=="person@example.com"
