"""Yandex.Disk folder monitoring with polling mechanism."""
import threading
import time
from typing import List, Callable, Set, Dict
import os

from src.yandex_client import YandexClient
from src.models import SyncPair
from src.logger import SyncLogger


class YandexMonitor:
    """Monitors Yandex.Disk folders for new files using polling."""
    
    def __init__(self, client: YandexClient, sync_pairs: List[SyncPair], 
                 callback: Callable[[str, str], None], interval: int, logger: SyncLogger):
        """Initialize the Yandex.Disk monitor.
        
        Args:
            client: YandexClient instance for API operations
            sync_pairs: List of SyncPair objects to monitor
            callback: Function to call when new file is detected (yandex_path, local_path)
            interval: Polling interval in seconds
            logger: SyncLogger instance for logging
        """
        self.client = client
        self.sync_pairs = sync_pairs
        self.callback = callback
        self.interval = interval
        self.logger = logger
        
        # Track previously seen files for each Yandex folder
        self.known_files: Dict[str, Set[str]] = {}
        for sync_pair in sync_pairs:
            self.known_files[sync_pair.yandex_folder] = set()
        
        # Thread control
        self._stop_event = threading.Event()
        self._thread: threading.Thread = None
        self._lock = threading.Lock()
    
    def start(self) -> None:
        """Start monitoring Yandex.Disk folders in a separate thread."""
        self.logger.info("Starting Yandex.Disk folder monitoring...")
        
        # Initialize known files for each folder
        for sync_pair in self.sync_pairs:
            # Only monitor folders that sync to local
            if not sync_pair.should_sync_to_local():
                self.logger.info(f"Skipping Yandex monitoring for {sync_pair.yandex_folder} (direction: {sync_pair.direction})")
                continue
            
            try:
                files = self.client.list_files(sync_pair.yandex_folder)
                with self._lock:
                    self.known_files[sync_pair.yandex_folder] = set(files)
                self.logger.info(f"Initialized monitoring for Yandex folder: {sync_pair.yandex_folder} ({len(files)} existing files) -> Local")
            except Exception as e:
                self.logger.error(f"Failed to initialize monitoring for {sync_pair.yandex_folder}: {str(e)}")
        
        # Start polling thread
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._polling_loop, daemon=True)
        self._thread.start()
        self.logger.info("Yandex.Disk folder monitoring started successfully")
    
    def stop(self) -> None:
        """Stop monitoring Yandex.Disk folders and wait for thread to finish."""
        self.logger.info("Stopping Yandex.Disk folder monitoring...")
        self._stop_event.set()
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=self.interval + 5)
        
        self.logger.info("Yandex.Disk folder monitoring stopped")
    
    def _polling_loop(self) -> None:
        """Main polling loop that runs in a separate thread."""
        while not self._stop_event.is_set():
            try:
                self.check_folders()
            except Exception as e:
                self.logger.error(f"Error in Yandex.Disk polling loop: {str(e)}")
            
            # Wait for interval or until stop event is set
            self._stop_event.wait(self.interval)
    
    def check_folders(self) -> None:
        """Check all Yandex.Disk folders for new files."""
        for sync_pair in self.sync_pairs:
            # Only check folders that sync to local
            if not sync_pair.should_sync_to_local():
                continue
            
            try:
                # Get current list of files
                current_files = set(self.client.list_files(sync_pair.yandex_folder))
                
                # Get previously known files
                with self._lock:
                    known_files = self.known_files.get(sync_pair.yandex_folder, set()).copy()
                
                # Detect new files
                new_files = current_files - known_files
                
                if new_files:
                    self.logger.info(f"Detected {len(new_files)} new file(s) in Yandex folder: {sync_pair.yandex_folder}")
                
                # Process each new file
                for filename in new_files:
                    yandex_path = os.path.join(sync_pair.yandex_folder, filename).replace('\\', '/')
                    local_path = os.path.join(sync_pair.local_folder, filename)
                    
                    self.logger.info(f"Detected new file on Yandex.Disk: {yandex_path}")
                    
                    # Trigger callback to initiate transfer
                    try:
                        self.callback(yandex_path, local_path)
                    except Exception as e:
                        self.logger.error(f"Error in callback for {yandex_path}: {str(e)}")
                
                # Update known files
                with self._lock:
                    self.known_files[sync_pair.yandex_folder] = current_files
                    
            except Exception as e:
                self.logger.error(f"Error checking Yandex folder {sync_pair.yandex_folder}: {str(e)}")
