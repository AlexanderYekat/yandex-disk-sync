"""Local folder monitoring using watchdog library."""
import os
from typing import List, Callable
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent

from src.models import SyncPair
from src.logger import SyncLogger


class LocalFileHandler(FileSystemEventHandler):
    """Handles file system events for local folder monitoring."""
    
    def __init__(self, sync_pair: SyncPair, callback: Callable[[str, str], None], 
                 logger: SyncLogger):
        """Initialize the file handler.
        
        Args:
            sync_pair: SyncPair containing local and Yandex folder paths
            callback: Function to call when new file is detected (local_path, yandex_path)
            logger: SyncLogger instance for logging
        """
        super().__init__()
        self.sync_pair = sync_pair
        self.callback = callback
        self.logger = logger
    
    def on_created(self, event: FileSystemEvent) -> None:
        """Handle file creation events.
        
        Args:
            event: FileSystemEvent containing event details
        """
        # Ignore directory events, only process files
        if event.is_directory:
            return
        
        local_path = event.src_path
        self.logger.info(f"Detected new file in local folder: {local_path}")
        
        # Calculate relative path and construct Yandex path
        try:
            relative_path = os.path.relpath(local_path, self.sync_pair.local_folder)
            yandex_path = os.path.join(self.sync_pair.yandex_folder, relative_path).replace('\\', '/')
            
            # Trigger callback to initiate transfer
            self.callback(local_path, yandex_path)
            
        except Exception as e:
            self.logger.error(f"Error processing file creation event for {local_path}: {str(e)}")


class LocalMonitor:
    """Monitors local folders for new files using watchdog."""
    
    def __init__(self, sync_pairs: List[SyncPair], callback: Callable[[str, str], None],
                 logger: SyncLogger):
        """Initialize the local monitor.
        
        Args:
            sync_pairs: List of SyncPair objects to monitor
            callback: Function to call when new file is detected (local_path, yandex_path)
            logger: SyncLogger instance for logging
        """
        self.sync_pairs = sync_pairs
        self.callback = callback
        self.logger = logger
        self.observer = Observer()
        self.handlers = []
    
    def start(self) -> None:
        """Start monitoring all local folders."""
        self.logger.info("Starting local folder monitoring...")
        
        for sync_pair in self.sync_pairs:
            if not sync_pair.validate():
                self.logger.error(f"Invalid sync pair: local folder does not exist: {sync_pair.local_folder}")
                continue
            
            # Create handler for this sync pair
            handler = LocalFileHandler(sync_pair, self.callback, self.logger)
            self.handlers.append(handler)
            
            # Schedule observer for this folder
            self.observer.schedule(handler, sync_pair.local_folder, recursive=False)
            self.logger.info(f"Monitoring local folder: {sync_pair.local_folder}")
        
        # Start the observer thread
        self.observer.start()
        self.logger.info("Local folder monitoring started successfully")
    
    def stop(self) -> None:
        """Stop monitoring all local folders."""
        self.logger.info("Stopping local folder monitoring...")
        self.observer.stop()
        self.observer.join()
        self.logger.info("Local folder monitoring stopped")
