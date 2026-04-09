"""
Utility Helper Functions
========================
Common helper functions used across all modules.
"""

import os
import uuid
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename: str) -> bool:
    """Check if uploaded file has an allowed image extension."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_filename(original_filename: str, prefix: str = '') -> str:
    """
    Generate a unique filename to avoid overwriting existing files.

    Args:
        original_filename : the original uploaded file name
        prefix            : optional prefix like 'vaccinated_' or 'recovered_'

    Returns:
        unique filename string
    """
    ext       = original_filename.rsplit('.', 1)[1].lower() \
                if '.' in original_filename else 'png'
    unique_id = uuid.uuid4().hex[:10]
    safe_name = secure_filename(original_filename.rsplit('.', 1)[0])
    return f"{prefix}{safe_name}_{unique_id}.{ext}"


def ensure_upload_folder(app):
    """Create the uploads folder if it doesn't exist."""
    upload_path = os.path.join(app.root_path, 'static', 'uploads')
    os.makedirs(upload_path, exist_ok=True)
    return upload_path


def get_upload_path(app, filename: str) -> str:
    """Get full path for a file in the uploads folder."""
    return os.path.join(app.root_path, 'static', 'uploads', filename)