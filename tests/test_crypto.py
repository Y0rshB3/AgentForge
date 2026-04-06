
from agentforge.utils.crypto import decrypt_value, encrypt_value, generate_encryption_key


def test_encrypt_decrypt_roundtrip():
    plaintext = "ghp_myGitHubToken123456"
    encrypted = encrypt_value(plaintext)
    assert isinstance(encrypted, bytes)
    assert encrypted != plaintext.encode()

    decrypted = decrypt_value(encrypted)
    assert decrypted == plaintext


def test_encrypt_different_values_produce_different_output():
    enc1 = encrypt_value("token-1")
    enc2 = encrypt_value("token-2")
    assert enc1 != enc2


def test_generate_encryption_key():
    key = generate_encryption_key()
    assert isinstance(key, str)
    assert len(key) == 44  # Fernet key length in base64


def test_encrypt_empty_string():
    encrypted = encrypt_value("")
    decrypted = decrypt_value(encrypted)
    assert decrypted == ""


def test_encrypt_special_characters():
    special = "ghp_t0k3n!@#$%^&*()_+-=[]{}|;':\",./<>?"
    encrypted = encrypt_value(special)
    decrypted = decrypt_value(encrypted)
    assert decrypted == special
