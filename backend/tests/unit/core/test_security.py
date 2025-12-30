"""
Unit tests for app/core/security.py - Password hashing and JWT tokens.
"""
from datetime import timedelta
from uuid import uuid4

from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
    verify_token,
)


class TestPasswordHashing:
    """Tests for password hashing and verification."""

    def test_hash_password_returns_different_string(self):
        """Hashed password should be different from plain password."""
        password = "SecurePass123!"
        hashed = get_password_hash(password)

        assert hashed != password
        assert len(hashed) > 0

    def test_hash_password_is_bcrypt_format(self):
        """Hashed password should be in bcrypt format."""
        password = "TestPassword123!"
        hashed = get_password_hash(password)

        # Bcrypt hashes start with $2b$ (or $2a$, $2y$)
        assert hashed.startswith("$2")

    def test_same_password_produces_different_hashes(self):
        """Same password should produce different hashes (due to salt)."""
        password = "SamePassword123!"
        hash1 = get_password_hash(password)
        hash2 = get_password_hash(password)

        assert hash1 != hash2

    def test_verify_correct_password(self):
        """Correct password should verify successfully."""
        password = "CorrectPassword123!"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True

    def test_verify_incorrect_password(self):
        """Incorrect password should fail verification."""
        password = "CorrectPassword123!"
        wrong_password = "WrongPassword456!"
        hashed = get_password_hash(password)

        assert verify_password(wrong_password, hashed) is False

    def test_verify_empty_password(self):
        """Empty password should fail verification."""
        password = "RealPassword123!"
        hashed = get_password_hash(password)

        assert verify_password("", hashed) is False

    def test_verify_against_malformed_hash(self):
        """Verification against malformed hash should return False."""
        assert verify_password("anypassword", "not-a-valid-hash") is False

    def test_hash_unicode_password(self):
        """Unicode passwords should hash and verify correctly."""
        password = "密码Пароль123!"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True

    def test_hash_long_password(self):
        """Long passwords should hash successfully (bcrypt truncates at 72 bytes)."""
        password = "A" * 100
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True


class TestJWTTokens:
    """Tests for JWT token creation and verification."""

    def test_create_access_token(self):
        """Access token should be created successfully."""
        user_id = str(uuid4())
        token = create_access_token(subject=user_id)

        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_access_token_with_custom_expiry(self):
        """Access token with custom expiry should be created."""
        user_id = str(uuid4())
        custom_expiry = timedelta(hours=1)
        token = create_access_token(subject=user_id, expires_delta=custom_expiry)

        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_refresh_token(self):
        """Refresh token should be created successfully."""
        user_id = str(uuid4())
        token = create_refresh_token(subject=user_id)

        assert isinstance(token, str)
        assert len(token) > 0

    def test_verify_valid_access_token(self):
        """Valid access token should verify and return subject."""
        user_id = str(uuid4())
        token = create_access_token(subject=user_id)

        result = verify_token(token, token_type="access")

        assert result == user_id

    def test_verify_valid_refresh_token(self):
        """Valid refresh token should verify with correct type."""
        user_id = str(uuid4())
        token = create_refresh_token(subject=user_id)

        result = verify_token(token, token_type="refresh")

        assert result == user_id

    def test_verify_access_token_as_refresh_fails(self):
        """Access token should not verify as refresh token."""
        user_id = str(uuid4())
        token = create_access_token(subject=user_id)

        result = verify_token(token, token_type="refresh")

        assert result is None

    def test_verify_refresh_token_as_access_fails(self):
        """Refresh token should not verify as access token."""
        user_id = str(uuid4())
        token = create_refresh_token(subject=user_id)

        result = verify_token(token, token_type="access")

        assert result is None

    def test_verify_invalid_token(self):
        """Invalid token should return None."""
        result = verify_token("not-a-valid-token", token_type="access")

        assert result is None

    def test_verify_tampered_token(self):
        """Tampered token should return None."""
        user_id = str(uuid4())
        token = create_access_token(subject=user_id)

        # Tamper with the token by modifying multiple characters in the signature
        parts = token.split(".")
        if len(parts) == 3:
            # Corrupt the signature portion significantly
            sig = parts[2]
            corrupted_sig = sig[:10] + "XXXX" + sig[14:]
            tampered = f"{parts[0]}.{parts[1]}.{corrupted_sig}"
        else:
            tampered = "invalid.token.format"

        result = verify_token(tampered, token_type="access")

        assert result is None

    def test_verify_empty_token(self):
        """Empty token should return None."""
        result = verify_token("", token_type="access")

        assert result is None

    def test_token_contains_subject(self):
        """Token payload should contain the subject."""
        user_id = str(uuid4())
        token = create_access_token(subject=user_id)

        # Verify by decoding - if it verifies, subject was embedded
        result = verify_token(token, token_type="access")
        assert result == user_id

    def test_access_token_expire_minutes_is_reasonable(self):
        """Access token expiry should be reasonable (15-60 minutes)."""
        assert 15 <= ACCESS_TOKEN_EXPIRE_MINUTES <= 60


class TestTokenExpiry:
    """Tests for token expiration handling."""

    def test_expired_token_returns_none(self):
        """Expired token should return None on verification."""
        user_id = str(uuid4())
        # Create token that expires immediately
        token = create_access_token(subject=user_id, expires_delta=timedelta(seconds=-1))

        result = verify_token(token, token_type="access")

        assert result is None

    def test_token_near_expiry_still_valid(self):
        """Token near expiry but not expired should still verify."""
        user_id = str(uuid4())
        # Create token that expires in 5 seconds
        token = create_access_token(subject=user_id, expires_delta=timedelta(seconds=5))

        result = verify_token(token, token_type="access")

        assert result == user_id
