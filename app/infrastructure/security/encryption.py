"""Encryption utilities for sensitive data management."""

import base64
import logging
import os
from typing import Optional

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.domain.exceptions import ValidationError
from app.settings.config import settings

logger = logging.getLogger(__name__)


class EncryptionManager:
    """Manages encryption and decryption of sensitive data."""
    
    def __init__(self):
        self._fernet: Optional[Fernet] = None
        self._initialize_encryption()
    
    def _initialize_encryption(self):
        """Initialize encryption with key derivation."""
        try:
            # Get encryption key from settings or environment
            secret_key = settings.secret_key
            
            if not secret_key or len(secret_key) < 16:
                if settings.is_development:
                    logger.warning("Using default encryption key for development")
                    secret_key = "dev-secret-key-not-for-production-use"
                else:
                    raise ValidationError("SECRET_KEY must be at least 16 characters long")
            
            # Derive encryption key using PBKDF2
            salt = b'ado-sync-analyzer-salt'  # In production, this should be random and stored
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            
            key = base64.urlsafe_b64encode(kdf.derive(secret_key.encode()))
            self._fernet = Fernet(key)
            
            logger.info("Encryption manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize encryption: {e}")
            raise ValidationError(f"Encryption initialization failed: {e}")
    
    def encrypt(self, plaintext: str) -> str:
        """Encrypt plaintext string."""
        if not plaintext:
            raise ValidationError("Cannot encrypt empty string")
        
        try:
            encrypted_bytes = self._fernet.encrypt(plaintext.encode('utf-8'))
            return base64.urlsafe_b64encode(encrypted_bytes).decode('utf-8')
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            raise ValidationError(f"Encryption failed: {e}")
    
    def decrypt(self, encrypted_text: str) -> str:
        """Decrypt encrypted string."""
        if not encrypted_text:
            raise ValidationError("Cannot decrypt empty string")
        
        try:
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_text.encode('utf-8'))
            decrypted_bytes = self._fernet.decrypt(encrypted_bytes)
            return decrypted_bytes.decode('utf-8')
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            raise ValidationError(f"Decryption failed: {e}")
    
    def is_encrypted(self, text: str) -> bool:
        """Check if text appears to be encrypted."""
        try:
            # Try to decode as base64 and decrypt
            encrypted_bytes = base64.urlsafe_b64decode(text.encode('utf-8'))
            self._fernet.decrypt(encrypted_bytes)
            return True
        except Exception:
            return False


# Global encryption manager instance
encryption_manager = EncryptionManager()


class SecretManager:
    """Manages secrets and sensitive configuration."""
    
    def __init__(self):
        self.encryption_manager = encryption_manager
    
    def encrypt_pat(self, pat: str) -> str:
        """Encrypt a Personal Access Token."""
        if not pat or not pat.strip():
            raise ValidationError("PAT cannot be empty")
        
        # Validate PAT format (basic validation)
        if len(pat) < 10:
            raise ValidationError("PAT appears to be too short")
        
        return self.encryption_manager.encrypt(pat.strip())
    
    def decrypt_pat(self, encrypted_pat: str) -> str:
        """Decrypt a Personal Access Token."""
        if not encrypted_pat:
            raise ValidationError("Encrypted PAT cannot be empty")
        
        return self.encryption_manager.decrypt(encrypted_pat)
    
    def mask_pat_in_logs(self, text: str) -> str:
        """Mask PAT tokens in log messages."""
        import re
        
        # Pattern for Azure DevOps PATs (base64-like strings)
        pat_patterns = [
            r'\b[A-Za-z0-9+/]{52}={0,2}\b',  # Standard PAT format
            r'\b[A-Za-z0-9]{40,}\b',         # Generic long alphanumeric strings
        ]
        
        masked_text = text
        for pattern in pat_patterns:
            masked_text = re.sub(pattern, '***PAT_MASKED***', masked_text)
        
        return masked_text
    
    def validate_pat_format(self, pat: str) -> bool:
        """Validate PAT format."""
        if not pat or not isinstance(pat, str):
            return False
        
        # Basic validation - PATs are typically base64-encoded
        import re
        pat_pattern = r'^[A-Za-z0-9+/]{40,}={0,2}$'
        return bool(re.match(pat_pattern, pat.strip()))
    
    def get_environment_secret(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get secret from environment variables."""
        value = os.getenv(key, default)
        
        if value and key.upper() in ['PAT', 'TOKEN', 'PASSWORD', 'SECRET']:
            # Log that we retrieved a secret (but not the value)
            logger.debug(f"Retrieved secret from environment: {key}")
        
        return value
    
    def store_encrypted_secret(self, key: str, value: str) -> str:
        """Store a secret in encrypted form."""
        encrypted_value = self.encryption_manager.encrypt(value)
        
        logger.info(f"Secret encrypted and stored: {key}")
        return encrypted_value
    
    def retrieve_encrypted_secret(self, encrypted_value: str) -> str:
        """Retrieve and decrypt a secret."""
        return self.encryption_manager.decrypt(encrypted_value)


# Global secret manager instance
secret_manager = SecretManager()


def encrypt_sensitive_data(data: str) -> str:
    """Convenience function to encrypt sensitive data."""
    return encryption_manager.encrypt(data)


def decrypt_sensitive_data(encrypted_data: str) -> str:
    """Convenience function to decrypt sensitive data."""
    return encryption_manager.decrypt(encrypted_data)


def mask_sensitive_data(text: str) -> str:
    """Convenience function to mask sensitive data in logs."""
    return secret_manager.mask_pat_in_logs(text)


class SecureString:
    """A string wrapper that automatically masks sensitive content."""
    
    def __init__(self, value: str, is_sensitive: bool = True):
        self._value = value
        self._is_sensitive = is_sensitive
    
    def get_value(self) -> str:
        """Get the actual string value."""
        return self._value
    
    def __str__(self) -> str:
        """Return masked version for string representation."""
        if self._is_sensitive:
            return "***SENSITIVE***"
        return self._value
    
    def __repr__(self) -> str:
        """Return masked version for repr."""
        if self._is_sensitive:
            return "SecureString(***SENSITIVE***)"
        return f"SecureString({self._value})"
    
    def __len__(self) -> int:
        """Return length of actual value."""
        return len(self._value)
    
    def __bool__(self) -> bool:
        """Return True if value is not empty."""
        return bool(self._value)


def create_secure_string(value: str, is_sensitive: bool = True) -> SecureString:
    """Create a SecureString instance."""
    return SecureString(value, is_sensitive)