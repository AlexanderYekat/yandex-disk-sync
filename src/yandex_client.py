"""Yandex.Disk client wrapper for file operations."""
import yadisk
from typing import List, Optional
from pathlib import Path


class YandexClient:
    """Client for interacting with Yandex.Disk API."""
    
    def __init__(self, token: str):
        """Initialize Yandex.Disk client with OAuth token.
        
        Args:
            token: OAuth token for Yandex.Disk API access
        """
        self.client = yadisk.YaDisk(token=token)
    
    def check_token(self) -> bool:
        """Validate OAuth token by checking if it works.
        
        Returns:
            bool: True if token is valid, False otherwise
        """
        try:
            return self.client.check_token()
        except Exception as e:
            return False
    
    def upload_file(self, local_path: str, yandex_path: str) -> bool:
        """Upload file from local path to Yandex.Disk.
        
        Args:
            local_path: Path to local file
            yandex_path: Destination path on Yandex.Disk
            
        Returns:
            bool: True if upload successful, False otherwise
        """
        try:
            self.client.upload(local_path, yandex_path, overwrite=True)
            return True
        except yadisk.exceptions.YaDiskError as e:
            return False
        except Exception as e:
            return False
    
    def download_file(self, yandex_path: str, local_path: str) -> bool:
        """Download file from Yandex.Disk to local path.
        
        Args:
            yandex_path: Path to file on Yandex.Disk
            local_path: Destination path on local filesystem
            
        Returns:
            bool: True if download successful, False otherwise
        """
        try:
            self.client.download(yandex_path, local_path, overwrite=True)
            return True
        except yadisk.exceptions.YaDiskError as e:
            return False
        except Exception as e:
            return False
    
    def delete_file(self, yandex_path: str) -> bool:
        """Delete file from Yandex.Disk permanently.
        
        Args:
            yandex_path: Path to file on Yandex.Disk
            
        Returns:
            bool: True if deletion successful, False otherwise
        """
        try:
            self.client.remove(yandex_path, permanently=True)
            return True
        except yadisk.exceptions.YaDiskError as e:
            return False
        except Exception as e:
            return False
    
    def create_folder(self, yandex_path: str) -> bool:
        """Create folder on Yandex.Disk if it doesn't exist.
        
        Args:
            yandex_path: Path to folder on Yandex.Disk
            
        Returns:
            bool: True if folder created or already exists, False otherwise
        """
        try:
            if self.client.exists(yandex_path):
                return True
            self.client.mkdir(yandex_path)
            return True
        except yadisk.exceptions.YaDiskError as e:
            return False
        except Exception as e:
            return False
    
    def file_exists(self, yandex_path: str) -> bool:
        """Check if file or folder exists on Yandex.Disk.
        
        Args:
            yandex_path: Path to check on Yandex.Disk
            
        Returns:
            bool: True if path exists, False otherwise
        """
        try:
            return self.client.exists(yandex_path)
        except yadisk.exceptions.YaDiskError as e:
            return False
        except Exception as e:
            return False
    
    def list_files(self, yandex_path: str) -> List[str]:
        """List all files in a Yandex.Disk folder.
        
        Args:
            yandex_path: Path to folder on Yandex.Disk
            
        Returns:
            List[str]: List of file names in the folder, empty list on error
        """
        try:
            files = []
            for item in self.client.listdir(yandex_path):
                if item.type == 'file':
                    files.append(item.name)
            return files
        except yadisk.exceptions.YaDiskError as e:
            return []
        except Exception as e:
            return []
    
    def close(self) -> None:
        """Close the Yandex.Disk client and clean up resources.
        
        This method closes any open connections and releases resources.
        """
        try:
            if hasattr(self.client, 'close'):
                self.client.close()
        except Exception:
            # Silently ignore errors during cleanup
            pass
