from agentforge.auth.password import hash_password, verify_password


def test_hash_and_verify():
    password = "my-secure-password-123!"
    hashed = hash_password(password)

    assert hashed != password
    assert ":" in hashed  # salt:hash format
    assert verify_password(password, hashed)


def test_wrong_password():
    hashed = hash_password("correct")
    assert not verify_password("wrong", hashed)


def test_different_hashes():
    h1 = hash_password("same")
    h2 = hash_password("same")
    # Different salts produce different hashes
    assert h1 != h2
    # But both verify correctly
    assert verify_password("same", h1)
    assert verify_password("same", h2)


def test_empty_password():
    hashed = hash_password("")
    assert verify_password("", hashed)
    assert not verify_password("notempty", hashed)


def test_special_characters():
    password = "p@$$w0rd!#%^&*()_+-=[]{}|;':\",./<>?"
    hashed = hash_password(password)
    assert verify_password(password, hashed)
