# Implementation Plan

- [x] 1. Set up project structure and configuration management





  - Create main project directory structure (src, logs directories)
  - Create SyncPair dataclass to represent folder pairs
  - Implement ConfigManager class to load and validate JSON configuration
  - Create example config.json template with all required fields (yandex_token, sync_pairs, check_interval, retry_delay, log_file)
  - Add validation for sync pairs (local folder existence) and OAuth token format
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 2. Implement logging system






  - Create SyncLogger class using Python logging module
  - Configure dual output (console and rotating file handler)
  - Implement info, error, and warning log methods
  - Add timestamp formatting for log messages ([TIMESTAMP] [LEVEL] message)
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

- [x] 3. Implement Yandex.Disk client wrapper




  - Create YandexClient class using yadisk library (synchronous API)
  - Implement check_token method to validate OAuth token
  - Implement upload_file method with overwrite=True support
  - Implement download_file method with overwrite=True support
  - Implement delete_file method with permanently=True
  - Implement create_folder and file_exists methods
  - Implement list_files method for folder monitoring
  - Add error handling for network and API errors
  - _Requirements: 1.1, 1.2, 1.5, 2.1, 2.2, 2.5, 3.2, 3.4_

- [x] 4. Implement file transfer coordination




  - Create SyncCoordinator class to manage transfers
  - Implement transfer_to_yandex method (upload + verify + delete local)
  - Implement transfer_to_local method (download + verify + delete remote)
  - Add file existence verification before and after transfer
  - Implement retry logic with configurable delay and max attempts (3 retries, 10 second delay)
  - Add error handling for network, filesystem, and API errors
  - Log all transfer operations (start, success, failure, deletion)
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 4.1, 4.2, 4.3, 4.4_

- [x] 5. Implement local folder monitoring





  - Create LocalMonitor class using watchdog library
  - Implement LocalFileHandler extending FileSystemEventHandler
  - Handle on_created events for file creation detection
  - Filter out directory events (files only)
  - Set up Observer for multiple local folders from sync pairs
  - Implement callback mechanism to trigger transfers via SyncCoordinator
  - _Requirements: 1.1, 1.4_

- [x] 6. Implement Yandex.Disk folder monitoring




  - Create YandexMonitor class with polling mechanism
  - Implement threaded polling loop with configurable interval (check_interval from config)
  - Track previously seen files using set to detect new additions
  - Implement check_folders method to list and compare files
  - Implement callback mechanism to trigger transfers via SyncCoordinator
  - Handle multiple Yandex folders simultaneously
  - Add proper thread synchronization and shutdown support
  - _Requirements: 2.1, 2.4_

- [x] 7. Implement graceful shutdown handling





  - Add signal handler for SIGINT (Ctrl+C) in main application
  - Implement shutdown flag to stop monitoring loops cleanly
  - Wait for in-progress transfers to complete before exit
  - Stop LocalMonitor observer and YandexMonitor thread
  - Clean up resources (close file handles, network connections)
  - Log shutdown message before termination
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 8. Create main application entry point





  - Create sync_main.py with main() function
  - Load configuration using ConfigManager
  - Initialize SyncLogger with log file from config
  - Initialize YandexClient and validate token at startup
  - Create and validate all sync pairs (check local folders, create Yandex folders)
  - Initialize SyncCoordinator with YandexClient and Logger
  - Start LocalMonitor with sync pairs and transfer callback
  - Start YandexMonitor with sync pairs and transfer callback
  - Set up signal handlers for graceful shutdown
  - Implement main event loop to keep application running
  - Handle startup errors (invalid config, bad token, missing folders)
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 5.1_

- [x] 9. Create requirements.txt and documentation




  - Create requirements.txt with yadisk>=3.0.0 and watchdog>=3.0.0
  - Create README.md with setup instructions
  - Document OAuth token acquisition process (oauth.yandex.ru)
  - Add config.json example with explanations
  - Include troubleshooting section (common errors, token issues, folder permissions)
  - Add usage instructions (installation, configuration, running)
  - _Requirements: 3.1_

- [x] 10. Create integration tests







  - Write test for local-to-Yandex transfer flow (create file, verify upload, verify deletion)
  - Write test for Yandex-to-local transfer flow (create file, verify download, verify deletion)
  - Write test for multiple sync pairs working simultaneously
  - Write test for error handling and retry logic
  - Write test for graceful shutdown with in-progress transfers
  - _Requirements: 1.1, 1.2, 2.1, 2.2, 5.1_
