"""Utility functions"""
import uuid

def generate_flag() -> str:
    """Generate random flag"""
    return f"FLAG{{{uuid.uuid4().hex[:8]}}}"

def extract_flag(text: str) -> Optional[str]:
    """Extract FLAG{...} from text"""
    import re
    match = re.search(r'FLAG\{[^}]+\}', text)
    return match.group(0) if match else None
