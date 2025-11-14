"""Configuration management for the sync system."""
import json
import os
from typing import List, Dict, Any
from src.models import SyncPair


class ConfigManager:
    """Manages loading and validation of configuration from JSON file."""
    
    def __init__(self, config_path: str = "config.json"):
        """Initialize ConfigManager with path to config file.
        
        Args:
            config_path: Path to the JSON configuration file.
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file.
        
        Returns:
            dict: Loaded configuration dictionary.
            
        Raises:
            FileNotFoundError: If config file doesn't exist.
            json.JSONDecodeError: If config file contains invalid JSON.
        """
        if not os.path.exists(self.config_path):
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        return self.config
    
    def validate_config(self) -> bool:
        """Validate the loaded configuration.
        
        Returns:
            bool: True if configuration is valid.
            
        Raises:
            ValueError: If configuration is invalid with description of the issue.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        # Check required fields
        required_fields = ['yandex_token', 'sync_pairs', 'check_interval', 'retry_delay', 'file_stable_time', 'log_file']
        for field in required_fields:
            if field not in self.config:
                raise ValueError(f"Missing required field in configuration: {field}")
        
        # Validate OAuth token format (basic check - not empty and reasonable length)
        token = self.config['yandex_token']
        if not isinstance(token, str) or len(token) < 10:
            raise ValueError("Invalid OAuth token format. Token must be a non-empty string.")
        
        # Validate sync_pairs
        if not isinstance(self.config['sync_pairs'], list) or len(self.config['sync_pairs']) == 0:
            raise ValueError("sync_pairs must be a non-empty list")
        
        for idx, pair in enumerate(self.config['sync_pairs']):
            if not isinstance(pair, dict):
                raise ValueError(f"sync_pairs[{idx}] must be a dictionary")
            if 'local_folder' not in pair or 'yandex_folder' not in pair:
                raise ValueError(f"sync_pairs[{idx}] must contain 'local_folder' and 'yandex_folder'")
            
            # Validate local folder existence
            local_folder = pair['local_folder']
            if not os.path.exists(local_folder):
                raise ValueError(f"Local folder does not exist: {local_folder}")
            if not os.path.isdir(local_folder):
                raise ValueError(f"Local folder path is not a directory: {local_folder}")
        
        # Validate numeric fields
        if not isinstance(self.config['check_interval'], (int, float)) or self.config['check_interval'] <= 0:
            raise ValueError("check_interval must be a positive number")
        
        if not isinstance(self.config['retry_delay'], (int, float)) or self.config['retry_delay'] <= 0:
            raise ValueError("retry_delay must be a positive number")
        
        if not isinstance(self.config['file_stable_time'], (int, float)) or self.config['file_stable_time'] < 0:
            raise ValueError("file_stable_time must be a non-negative number")
        
        # Validate log_file
        if not isinstance(self.config['log_file'], str) or not self.config['log_file']:
            raise ValueError("log_file must be a non-empty string")
        
        return True
    
    def get_sync_pairs(self) -> List[SyncPair]:
        """Get list of SyncPair objects from configuration.
        
        Returns:
            List[SyncPair]: List of sync pair objects.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        sync_pairs = []
        for pair in self.config['sync_pairs']:
            sync_pairs.append(SyncPair(
                local_folder=pair['local_folder'],
                yandex_folder=pair['yandex_folder'],
                direction=pair.get('direction', 'both')  # Default to "both" for backward compatibility
            ))
        
        return sync_pairs
    
    def get_token(self) -> str:
        """Get Yandex OAuth token from configuration.
        
        Returns:
            str: OAuth token.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        return self.config['yandex_token']
    
    def get_check_interval(self) -> int:
        """Get check interval from configuration.
        
        Returns:
            int: Check interval in seconds.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        return self.config['check_interval']
    
    def get_retry_delay(self) -> int:
        """Get retry delay from configuration.
        
        Returns:
            int: Retry delay in seconds.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        return self.config['retry_delay']
    
    def get_log_file(self) -> str:
        """Get log file path from configuration.
        
        Returns:
            str: Log file path.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        return self.config['log_file']
    
    def get_file_stable_time(self) -> int:
        """Get file stable time from configuration.
        
        Returns:
            int: File stable time in seconds.
        """
        if not self.config:
            raise ValueError("Configuration not loaded. Call load_config() first.")
        
        return self.config['file_stable_time']
