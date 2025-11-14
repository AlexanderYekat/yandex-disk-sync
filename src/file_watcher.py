"""File stability watcher to ensure files are fully written before processing."""
import os
import time
import threading
from typing import Dict, Callable, Tuple
from pathlib import Path

from src.logger import SyncLogger


class FileWatcher:
    """Watches files to ensure they are stable before processing.
    
    A file is considered stable when its size hasn't changed for a specified duration.
    This prevents processing files that are still being written or copied.
    """
    
    def __init__(self, stable_time: int, logger: SyncLogger):
        """Initialize the file watcher.
        
        Args:
            stable_time: Time in seconds a file must remain unchanged to be considered stable
            logger: SyncLogger instance for logging
        """
        self.stable_time = stable_time
        self.logger = logger
        
        # Track pending files: {file_path: (size, timestamp, callback, args)}
        self._pending_files: Dict[str, Tuple[int, float, Callable, tuple]] = {}
        self._lock = threading.Lock()
        
        # Background thread for checking file stability
        self._stop_event = threading.Event()
        self._thread: threading.Thread = None
    
    def start(self) -> None:
        """Start the file watcher background thread."""
        if self._thread and self._thread.is_alive():
            self.logger.warning("FileWatcher already running")
            return
        
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._check_loop, daemon=True)
        self._thread.start()
        self.logger.info(f"FileWatcher started (stable_time={self.stable_time}s)")
    
    def stop(self) -> None:
        """Stop the file watcher background thread."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        self.logger.info("FileWatcher stopped")
    
    def watch_file(self, file_path: str, callback: Callable, *args) -> None:
        """Add a file to watch for stability.
        
        Args:
            file_path: Path to the file to watch
            callback: Function to call when file is stable
            *args: Arguments to pass to callback
        """
        try:
            # Get initial file size
            if not os.path.exists(file_path):
                self.logger.warning(f"File does not exist, cannot watch: {file_path}")
                return
            
            file_size = os.path.getsize(file_path)
            current_time = time.time()
            
            with self._lock:
                self._pending_files[file_path] = (file_size, current_time, callback, args)
            
            self.logger.info(f"Watching file for stability: {file_path} (size={file_size} bytes)")
            
        except Exception as e:
            self.logger.error(f"Error adding file to watch: {file_path}: {str(e)}")
    
    def _check_loop(self) -> None:
        """Background loop to check file stability."""
        while not self._stop_event.is_set():
            try:
                self._check_pending_files()
            except Exception as e:
                self.logger.error(f"Error in FileWatcher check loop: {str(e)}")
            
            # Check every second
            self._stop_event.wait(1.0)
    
    def _check_pending_files(self) -> None:
        """Check all pending files for stability."""
        current_time = time.time()
        files_to_process = []
        files_to_update = {}
        files_to_remove = []
        
        with self._lock:
            for file_path, (last_size, last_check_time, callback, args) in list(self._pending_files.items()):
                try:
                    # Check if file still exists
                    if not os.path.exists(file_path):
                        self.logger.warning(f"File disappeared while watching: {file_path}")
                        files_to_remove.append(file_path)
                        continue
                    
                    # Get current file size
                    current_size = os.path.getsize(file_path)
                    
                    # Check if size changed
                    if current_size != last_size:
                        # File is still changing, update tracking info
                        files_to_update[file_path] = (current_size, current_time, callback, args)
                        self.logger.debug(f"File size changed: {file_path} ({last_size} -> {current_size} bytes)")
                    else:
                        # Size hasn't changed, check if stable time elapsed
                        time_stable = current_time - last_check_time
                        
                        if time_stable >= self.stable_time:
                            # File is stable, ready to process
                            files_to_process.append((file_path, callback, args))
                            files_to_remove.append(file_path)
                            self.logger.info(f"File is stable after {time_stable:.1f}s: {file_path}")
                
                except Exception as e:
                    self.logger.error(f"Error checking file {file_path}: {str(e)}")
                    files_to_remove.append(file_path)
            
            # Update tracking info for changed files
            for file_path, info in files_to_update.items():
                self._pending_files[file_path] = info
            
            # Remove processed or failed files
            for file_path in files_to_remove:
                if file_path in self._pending_files:
                    del self._pending_files[file_path]
        
        # Process stable files (outside lock to avoid blocking)
        for file_path, callback, args in files_to_process:
            try:
                self.logger.info(f"Processing stable file: {file_path}")
                callback(*args)
            except Exception as e:
                self.logger.error(f"Error processing stable file {file_path}: {str(e)}")
    
    def get_pending_count(self) -> int:
        """Get number of files currently being watched.
        
        Returns:
            int: Number of pending files
        """
        with self._lock:
            return len(self._pending_files)
