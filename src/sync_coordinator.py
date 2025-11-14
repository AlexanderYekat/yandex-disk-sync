"""File transfer coordination with retry logic and error handling."""
import os
import time
from typing import Optional
from pathlib import Path

from src.yandex_client import YandexClient
from src.logger import SyncLogger


class SyncCoordinator:
    """Coordinates file transfers between local folders and Yandex.Disk."""
    
    def __init__(self, yandex_client: YandexClient, logger: SyncLogger, 
                 retry_delay: int = 10, max_retries: int = 3):
        """Initialize the sync coordinator.
        
        Args:
            yandex_client: YandexClient instance for API operations
            logger: SyncLogger instance for logging operations
            retry_delay: Delay in seconds between retry attempts (default: 10)
            max_retries: Maximum number of retry attempts (default: 3)
        """
        self.yandex_client = yandex_client
        self.logger = logger
        self.retry_delay = retry_delay
        self.max_retries = max_retries
    
    def transfer_to_yandex(self, local_path: str, yandex_path: str) -> bool:
        """Transfer file from local folder to Yandex.Disk with retry logic.
        
        Process:
        1. Verify local file exists
        2. Upload file to Yandex.Disk
        3. Verify upload success
        4. Delete local file
        5. Log all operations
        
        Args:
            local_path: Path to local file
            yandex_path: Destination path on Yandex.Disk
            
        Returns:
            bool: True if transfer completed successfully, False otherwise
        """
        self.logger.info(f"Starting transfer: {local_path} -> {yandex_path}")
        
        for attempt in range(1, self.max_retries + 1):
            try:
                # Verify source file exists
                if not os.path.exists(local_path):
                    self.logger.error(f"Source file does not exist: {local_path}")
                    return False
                
                if not os.path.isfile(local_path):
                    self.logger.error(f"Source path is not a file: {local_path}")
                    return False
                
                # Upload file to Yandex.Disk
                upload_success = self.yandex_client.upload_file(local_path, yandex_path)
                
                if not upload_success:
                    raise Exception("Upload failed")
                
                # Verify file exists on Yandex.Disk
                if not self.yandex_client.file_exists(yandex_path):
                    raise Exception("File verification failed after upload")
                
                self.logger.info(f"Successfully uploaded: {os.path.basename(local_path)}")
                
                # Delete local file after successful transfer
                try:
                    os.remove(local_path)
                    self.logger.info(f"Deleted local file: {local_path}")
                except OSError as e:
                    self.logger.error(f"Failed to delete local file {local_path}: {str(e)}")
                    return False
                
                return True
                
            except Exception as e:
                error_msg = f"Transfer attempt {attempt}/{self.max_retries} failed: {local_path} -> {yandex_path}"
                if attempt < self.max_retries:
                    self.logger.warning(f"{error_msg}. Retrying in {self.retry_delay} seconds...")
                    time.sleep(self.retry_delay)
                else:
                    self.logger.error(f"{error_msg}. Max retries reached. Error: {str(e)}")
                    return False
        
        return False
    
    def transfer_to_local(self, yandex_path: str, local_path: str) -> bool:
        """Transfer file from Yandex.Disk to local folder with retry logic.
        
        Process:
        1. Verify remote file exists
        2. Download file to local folder
        3. Verify download success
        4. Delete remote file
        5. Log all operations
        
        Args:
            yandex_path: Path to file on Yandex.Disk
            local_path: Destination path on local filesystem
            
        Returns:
            bool: True if transfer completed successfully, False otherwise
        """
        self.logger.info(f"Starting transfer: {yandex_path} -> {local_path}")
        
        for attempt in range(1, self.max_retries + 1):
            try:
                # Verify source file exists on Yandex.Disk
                if not self.yandex_client.file_exists(yandex_path):
                    self.logger.error(f"Source file does not exist on Yandex.Disk: {yandex_path}")
                    return False
                
                # Ensure local directory exists
                local_dir = os.path.dirname(local_path)
                if local_dir and not os.path.exists(local_dir):
                    os.makedirs(local_dir)
                
                # Download file from Yandex.Disk
                download_success = self.yandex_client.download_file(yandex_path, local_path)
                
                if not download_success:
                    raise Exception("Download failed")
                
                # Verify file exists locally
                if not os.path.exists(local_path):
                    raise Exception("File verification failed after download")
                
                self.logger.info(f"Successfully downloaded: {os.path.basename(local_path)}")
                
                # Delete remote file after successful transfer
                delete_success = self.yandex_client.delete_file(yandex_path)
                if delete_success:
                    self.logger.info(f"Deleted remote file: {yandex_path}")
                else:
                    self.logger.error(f"Failed to delete remote file: {yandex_path}")
                    return False
                
                return True
                
            except Exception as e:
                error_msg = f"Transfer attempt {attempt}/{self.max_retries} failed: {yandex_path} -> {local_path}"
                if attempt < self.max_retries:
                    self.logger.warning(f"{error_msg}. Retrying in {self.retry_delay} seconds...")
                    time.sleep(self.retry_delay)
                else:
                    self.logger.error(f"{error_msg}. Max retries reached. Error: {str(e)}")
                    return False
        
        return False
