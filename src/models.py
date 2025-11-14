"""Data models for the sync system."""
from dataclasses import dataclass
import os


@dataclass
class SyncPair:
    """Represents a pair of folders to sync between local and Yandex.Disk."""
    local_folder: str
    yandex_folder: str
    direction: str = "both"  # "to_yandex", "to_local", or "both"
    
    def validate(self) -> bool:
        """Validates that the local folder exists and is a directory.
        
        Returns:
            bool: True if local folder exists and is a directory, False otherwise.
        """
        return os.path.exists(self.local_folder) and os.path.isdir(self.local_folder)
    
    def should_sync_to_yandex(self) -> bool:
        """Check if this pair should sync from local to Yandex.
        
        Returns:
            bool: True if direction allows local-to-Yandex sync.
        """
        return self.direction in ("to_yandex", "both")
    
    def should_sync_to_local(self) -> bool:
        """Check if this pair should sync from Yandex to local.
        
        Returns:
            bool: True if direction allows Yandex-to-local sync.
        """
        return self.direction in ("to_local", "both")
