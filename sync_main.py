"""Main application entry point for Yandex.Disk sync system."""
import signal
import sys
import time
from typing import Optional

from src.config_manager import ConfigManager
from src.logger import SyncLogger
from src.yandex_client import YandexClient
from src.sync_coordinator import SyncCoordinator
from src.local_monitor import LocalMonitor
from src.yandex_monitor import YandexMonitor
from src.file_watcher import FileWatcher


class SyncApplication:
    """Main application class for managing the sync system."""
    
    def __init__(self):
        """Initialize the sync application."""
        self.logger: Optional[SyncLogger] = None
        self.config_manager: Optional[ConfigManager] = None
        self.yandex_client: Optional[YandexClient] = None
        self.sync_coordinator: Optional[SyncCoordinator] = None
        self.file_watcher: Optional[FileWatcher] = None
        self.local_monitor: Optional[LocalMonitor] = None
        self.yandex_monitor: Optional[YandexMonitor] = None
        self.shutdown_requested = False
    
    def setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            """Handle interrupt signals (Ctrl+C)."""
            if not self.shutdown_requested:
                self.shutdown_requested = True
                if self.logger:
                    self.logger.info("\nShutdown signal received (Ctrl+C). Initiating graceful shutdown...")
                else:
                    print("\nShutdown signal received (Ctrl+C). Initiating graceful shutdown...")
                self.shutdown()
            else:
                if self.logger:
                    self.logger.warning("Shutdown already in progress. Please wait...")
                else:
                    print("Shutdown already in progress. Please wait...")
        
        # Register signal handler for SIGINT (Ctrl+C)
        signal.signal(signal.SIGINT, signal_handler)
        
        # On Windows, also handle SIGBREAK (Ctrl+Break)
        if hasattr(signal, 'SIGBREAK'):
            signal.signal(signal.SIGBREAK, signal_handler)
    
    def initialize(self, config_path: str = "config.json") -> bool:
        """Initialize all components of the sync system.
        
        Args:
            config_path: Path to configuration file
            
        Returns:
            bool: True if initialization successful, False otherwise
        """
        try:
            # Load configuration
            self.config_manager = ConfigManager(config_path)
            config = self.config_manager.load_config()
            
            if not self.config_manager.validate_config():
                print("ERROR: Invalid configuration file")
                return False
            
            # Initialize logger
            log_file = config.get('log_file', 'sync.log')
            self.logger = SyncLogger(log_file)
            self.logger.info("=" * 60)
            self.logger.info("Yandex.Disk Sync System Starting")
            self.logger.info("=" * 60)
            
            # Initialize Yandex client and validate token
            token = self.config_manager.get_token()
            self.yandex_client = YandexClient(token)
            
            self.logger.info("Validating Yandex.Disk OAuth token...")
            if not self.yandex_client.check_token():
                self.logger.error("Invalid or expired OAuth token")
                return False
            self.logger.info("OAuth token validated successfully")
            
            # Get sync pairs and validate
            sync_pairs = self.config_manager.get_sync_pairs()
            self.logger.info(f"Loaded {len(sync_pairs)} sync pair(s)")
            
            # Validate local folders and create Yandex folders
            for sync_pair in sync_pairs:
                if not sync_pair.validate():
                    self.logger.error(f"Local folder does not exist: {sync_pair.local_folder}")
                    return False
                
                self.logger.info(f"Validated local folder: {sync_pair.local_folder}")
                
                # Create Yandex folder if it doesn't exist
                if not self.yandex_client.file_exists(sync_pair.yandex_folder):
                    self.logger.info(f"Creating Yandex folder: {sync_pair.yandex_folder}")
                    if not self.yandex_client.create_folder(sync_pair.yandex_folder):
                        self.logger.error(f"Failed to create Yandex folder: {sync_pair.yandex_folder}")
                        return False
                else:
                    self.logger.info(f"Yandex folder exists: {sync_pair.yandex_folder}")
            
            # Initialize sync coordinator
            retry_delay = config.get('retry_delay', 10)
            self.sync_coordinator = SyncCoordinator(
                self.yandex_client,
                self.logger,
                retry_delay=retry_delay
            )
            
            # Initialize file watcher for stability checking
            file_stable_time = config.get('file_stable_time', 10)
            self.file_watcher = FileWatcher(file_stable_time, self.logger)
            
            # Initialize monitors
            check_interval = config.get('check_interval', 10)
            
            # Local monitor with callback for local-to-yandex transfers
            self.local_monitor = LocalMonitor(
                sync_pairs,
                lambda local_path, yandex_path: self.sync_coordinator.transfer_to_yandex(local_path, yandex_path),
                self.logger,
                self.file_watcher
            )
            
            # Yandex monitor with callback for yandex-to-local transfers
            self.yandex_monitor = YandexMonitor(
                self.yandex_client,
                sync_pairs,
                lambda yandex_path, local_path: self.sync_coordinator.transfer_to_local(yandex_path, local_path),
                check_interval,
                self.logger
            )
            
            self.logger.info("All components initialized successfully")
            return True
            
        except FileNotFoundError:
            print(f"ERROR: Configuration file not found: {config_path}")
            return False
        except Exception as e:
            if self.logger:
                self.logger.error(f"Initialization failed: {str(e)}")
            else:
                print(f"ERROR: Initialization failed: {str(e)}")
            return False
    
    def start(self) -> None:
        """Start all monitoring components."""
        if not self.local_monitor or not self.yandex_monitor or not self.file_watcher:
            raise RuntimeError("Application not initialized. Call initialize() first.")
        
        self.logger.info("Starting monitoring services...")
        
        # Start file watcher
        self.file_watcher.start()
        
        # Start local folder monitoring
        self.local_monitor.start()
        
        # Start Yandex.Disk folder monitoring
        self.yandex_monitor.start()
        
        self.logger.info("=" * 60)
        self.logger.info("Sync system is now running")
        self.logger.info("Press Ctrl+C to stop")
        self.logger.info("=" * 60)
    
    def shutdown(self) -> None:
        """Perform graceful shutdown of all components."""
        if not self.logger:
            return
        
        self.logger.info("=" * 60)
        self.logger.info("Initiating graceful shutdown...")
        self.logger.info("=" * 60)
        
        # Stop accepting new transfers
        if self.sync_coordinator:
            self.logger.info("Stopping new transfer requests...")
            self.sync_coordinator.request_shutdown()
        
        # Stop monitors
        if self.local_monitor:
            self.logger.info("Stopping local folder monitoring...")
            try:
                self.local_monitor.stop()
            except Exception as e:
                self.logger.error(f"Error stopping local monitor: {str(e)}")
        
        if self.yandex_monitor:
            self.logger.info("Stopping Yandex.Disk folder monitoring...")
            try:
                self.yandex_monitor.stop()
            except Exception as e:
                self.logger.error(f"Error stopping Yandex monitor: {str(e)}")
        
        # Stop file watcher
        if self.file_watcher:
            self.logger.info("Stopping file watcher...")
            try:
                self.file_watcher.stop()
            except Exception as e:
                self.logger.error(f"Error stopping file watcher: {str(e)}")
        
        # Wait for in-progress transfers to complete
        if self.sync_coordinator:
            self.logger.info("Waiting for in-progress transfers to complete...")
            completed = self.sync_coordinator.wait_for_transfers(timeout=30.0)
            if not completed:
                self.logger.warning("Some transfers did not complete within timeout period")
        
        # Close Yandex client connection
        if self.yandex_client:
            try:
                self.yandex_client.close()
                self.logger.info("Closed Yandex.Disk client connection")
            except Exception as e:
                self.logger.error(f"Error closing Yandex client: {str(e)}")
        
        self.logger.info("=" * 60)
        self.logger.info("Shutdown complete. Goodbye!")
        self.logger.info("=" * 60)
    
    def run(self) -> None:
        """Main event loop to keep the application running."""
        try:
            while not self.shutdown_requested:
                time.sleep(1)
        except KeyboardInterrupt:
            # This should be caught by signal handler, but just in case
            if not self.shutdown_requested:
                self.shutdown()


def main():
    """Main entry point for the application."""
    app = SyncApplication()
    
    # Set up signal handlers for graceful shutdown
    app.setup_signal_handlers()
    
    # Initialize the application
    if not app.initialize():
        print("Failed to initialize application. Exiting.")
        sys.exit(1)
    
    # Start monitoring
    try:
        app.start()
        app.run()
    except Exception as e:
        if app.logger:
            app.logger.error(f"Fatal error: {str(e)}")
        else:
            print(f"FATAL ERROR: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
