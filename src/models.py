"""Data models for the sync system."""
from dataclasses import dataclass
import os


@dataclass
class SyncPair:
    """Represents a pair of folders to sync between local and Yandex.Disk."""
    local_folder: str
    yandex_folder: str
    
    def validate(self) -> bool:
        """Validates that the local folder exists and is a directory.
        
        Returns:
            bool: True if local folder exists and is a directory, False otherwise.
        """
        return os.path.exists(self.local_folder) and os.path.isdir(self.local_folder)
