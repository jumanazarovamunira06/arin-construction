"""Where uploaded documents are stored on disk."""
from pathlib import PurePath
from uuid import uuid4

from django.utils.deconstruct import deconstructible

from .validators import EXTENSION_TYPES


@deconstructible  # lets Django write this into migrations
class DocumentUploadPath:
    """upload_to callable: documents/<category>/<random uuid>.<ext>.

    The client's file name is discarded: it could contain "../" or reveal
    whose document it is, and a random name cannot be guessed.
    """

    def __init__(self, category: str):
        self.category = category

    def __call__(self, instance, filename: str) -> str:
        ext = PurePath(filename).suffix.lower()
        if ext not in EXTENSION_TYPES:
            ext = ""
        return f"documents/{self.category}/{uuid4().hex}{ext}"

    def __eq__(self, other):
        return isinstance(other, DocumentUploadPath) and self.category == other.category
