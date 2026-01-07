"""Domain value objects for the ADO Sync Analyzer system."""

import re
from dataclasses import dataclass
from typing import Optional

from cryptography.fernet import Fernet
from pydantic import BaseModel, Field, SecretStr, validator

from app.domain.exceptions import ValidationError


class EncryptedPAT(BaseModel):
    """Value object for encrypted Personal Access Token."""
    
    encrypted_value: str = Field(description="Encrypted PAT value")
    
    @classmethod
    def encrypt(cls, pat: str, key: bytes) -> "EncryptedPAT":
        """Encrypt a PAT using the provided key."""
        if not pat or not pat.strip():
            raise ValidationError("PAT cannot be empty")
        
        fernet = Fernet(key)
        encrypted_bytes = fernet.encrypt(pat.encode())
        return cls(encrypted_value=encrypted_bytes.decode())
    
    def decrypt(self, key: bytes) -> str:
        """Decrypt the PAT using the provided key."""
        fernet = Fernet(key)
        decrypted_bytes = fernet.decrypt(self.encrypted_value.encode())
        return decrypted_bytes.decode()
    
    @staticmethod
    def mask_pat_in_text(text: str) -> str:
        """Mask PAT tokens in text for logging."""
        # Pattern for Azure DevOps PATs (base64-like strings)
        pat_pattern = r'\b[A-Za-z0-9+/]{52}={0,2}\b'
        return re.sub(pat_pattern, '***PAT_MASKED***', text)


@dataclass(frozen=True)
class SyncStats:
    """Value object representing synchronization statistics."""
    
    client_id: str
    projects_discovered: int
    stories_processed: int
    stories_created: int
    stories_updated: int
    analyses_triggered: int
    errors_count: int
    duration_seconds: float
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.stories_processed == 0:
            return 100.0
        return ((self.stories_processed - self.errors_count) / self.stories_processed) * 100


@dataclass(frozen=True)
class AnalysisComponents:
    """Value object representing parsed analysis components."""
    
    overall_score: Optional[int]
    smart_analysis: Optional[dict]
    feasibility_analysis: Optional[dict]
    testability_analysis: Optional[dict]
    raw_text: str
    
    def __post_init__(self):
        """Validate analysis components after initialization."""
        if self.overall_score is not None:
            if not (1 <= self.overall_score <= 5):
                raise ValidationError(f"Overall score must be between 1-5, got {self.overall_score}")


class AdoWorkItemId(BaseModel):
    """Value object for Azure DevOps Work Item ID."""
    
    value: str = Field(min_length=1, max_length=255)
    
    @validator('value')
    def validate_ado_id(cls, v):
        """Validate ADO ID format."""
        if not v or not v.strip():
            raise ValidationError("ADO ID cannot be empty")
        
        # ADO IDs are typically numeric but can be alphanumeric
        if not re.match(r'^[A-Za-z0-9\-_]+$', v.strip()):
            raise ValidationError(f"Invalid ADO ID format: {v}")
        
        return v.strip()
    
    def __str__(self) -> str:
        return self.value


class OrganizationName(BaseModel):
    """Value object for Azure DevOps organization name."""
    
    value: str = Field(min_length=1, max_length=255)
    
    @validator('value')
    def validate_organization_name(cls, v):
        """Validate organization name format."""
        if not v or not v.strip():
            raise ValidationError("Organization name cannot be empty")
        
        # ADO organization names have specific format requirements
        if not re.match(r'^[a-zA-Z0-9\-_]+$', v.strip()):
            raise ValidationError(f"Invalid organization name format: {v}")
        
        return v.strip().lower()
    
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class RetryConfig:
    """Value object for retry configuration."""
    
    max_attempts: int = 3
    base_delay_ms: int = 1000
    max_delay_ms: int = 30000
    jitter_ms: int = 100
    exponential_base: float = 2.0
    
    def __post_init__(self):
        """Validate retry configuration."""
        if self.max_attempts < 1:
            raise ValidationError("max_attempts must be at least 1")
        if self.base_delay_ms < 0:
            raise ValidationError("base_delay_ms must be non-negative")
        if self.max_delay_ms < self.base_delay_ms:
            raise ValidationError("max_delay_ms must be >= base_delay_ms")
        if self.exponential_base <= 1.0:
            raise ValidationError("exponential_base must be > 1.0")


@dataclass(frozen=True)
class BatchConfig:
    """Value object for batch processing configuration."""
    
    size: int = 200
    timeout_seconds: int = 300
    
    def __post_init__(self):
        """Validate batch configuration."""
        if self.size < 1:
            raise ValidationError("Batch size must be at least 1")
        if self.size > 1000:
            raise ValidationError("Batch size cannot exceed 1000")
        if self.timeout_seconds < 1:
            raise ValidationError("Timeout must be at least 1 second")