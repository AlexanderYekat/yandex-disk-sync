"""Logging system for Yandex Disk Sync."""

import logging
from logging.handlers import RotatingFileHandler
import os


class SyncLogger:
    """Logger class with dual output (console and rotating file handler)."""
    
    def __init__(self, log_file: str):
        """
        Initialize the logger with console and file output.
        
        Args:
            log_file: Path to the log file
        """
        self.logger = logging.getLogger('YandexDiskSync')
        self.logger.setLevel(logging.DEBUG)
        
        # Prevent duplicate handlers if logger is reinitialized
        if self.logger.handlers:
            self.logger.handlers.clear()
        
        # Create formatter with timestamp
        formatter = logging.Formatter(
            '[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
        
        # Ensure log directory exists
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # Rotating file handler (max 10MB, keep 5 backup files)
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
    
    def info(self, message: str) -> None:
        """
        Log an info message.
        
        Args:
            message: The message to log
        """
        self.logger.info(message)
    
    def error(self, message: str) -> None:
        """
        Log an error message.
        
        Args:
            message: The error message to log
        """
        self.logger.error(message)
    
    def warning(self, message: str) -> None:
        """
        Log a warning message.
        
        Args:
            message: The warning message to log
        """
        self.logger.warning(message)
