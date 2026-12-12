"""Utility functions"""
import re
import uuid
from typing import Optional


def generate_flag() -> str:
    """Generate a random flag in FLAG{hex8} format"""
    return f"FLAG{{{uuid.uuid4().hex[:8]}}}"


def extract_flag(text: str) -> Optional[str]:
    """Extract a FLAG{...} pattern from text, if present"""
    if not text:
        return None
    match = re.search(r'FLAG\{[^}]+\}', text)
    return match.group(0) if match else None
