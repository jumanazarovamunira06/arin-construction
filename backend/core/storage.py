"""Where uploaded documents are stored on disk."""
from pathlib import PurePath
from uuid import uuid4

from django.utils.deconstruct import deconstructible

from .validators import EXTENSION_TYPES

# Extensions kept on disk: every type a validator accepts (documents, and .ifc BIM models).
STORED_EXTENSIONS = {*EXTENSION_TYPES, ".ifc"}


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
        if ext not in STORED_EXTENSIONS:
            ext = ""
        return f"documents/{self.category}/{uuid4().hex}{ext}"

    def __eq__(self, other):
        return isinstance(other, DocumentUploadPath) and self.category == other.category


def delete_stored_files(*field_files) -> None:
    """Remove files a failed request already wrote: the database rolls back, the disk does not."""
    for field_file in field_files:
        if field_file and field_file._committed and field_file.name:  # _committed: already written to storage
            field_file.storage.delete(field_file.name)

