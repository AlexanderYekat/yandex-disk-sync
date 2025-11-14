# Implementation Plan (Go Version)

- [x] 1. Set up Go project structure and configuration management






  - Initialize Go module with `go mod init yandex-disk-sync`
  - Create project directory structure (internal/config, internal/client, internal/monitor, internal/logger, cmd/sync)
  - Define Config and SyncPair structs with JSON tags in internal/config package
  - Implement LoadConfig function to read and unmarshal JSON configuration
  - Implement ValidateConfig function to check sync pairs and token format
  - Create example config.json template with all required fields
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 2. Implement Yandex.Disk client wrapper






  - Create YandexClient struct in internal/client package using github.com/ilyabrin/disk library
  - Implement NewYandexClient constructor with token parameter
  - Implement CheckToken method with context timeout (30 seconds)
  - Implement UploadFile method with disk.WithOverwrite() option and 60 second timeout
  - Implement DownloadFile method with context timeout (60 seconds)
  - Implement DeleteFile method with disk.WithPermanently() option
  - Implement CreateFolder and FileExists helper methods
  - Implement ListFiles method for folder monitoring
  - _Requirements: 1.1, 1.2, 1.5, 2.1, 2.2, 2.5, 3.2, 3.4_

- [x] 3. Implement logging system






  - Create SyncLogger struct in internal/logger package with log.Logger and file handle
  - Implement NewSyncLogger constructor that opens log file
  - Configure io.MultiWriter for dual output (console and file)
  - Implement Info, Error, and Warning methods with level prefixes
  - Add timestamp formatting using log.SetFlags (log.LstdFlags)
  - Implement Close method to properly close log file
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

- [x] 4. Implement local folder monitoring






  - Create LocalMonitor struct in internal/monitor package using github.com/fsnotify/fsnotify
  - Implement NewLocalMonitor constructor with sync pairs and callback function
  - Implement addRecursive method using filepath.Walk to add all subdirectories to watcher
  - Implement Start method that launches goroutine for event processing
  - Handle fsnotify.Create events for new files (filter out directories using os.Stat)
  - Implement Stop method to close watcher and signal done channel
  - Map local file paths to corresponding Yandex paths based on sync pairs
  - _Requirements: 1.1, 1.4_

- [x] 5. Implement Yandex.Disk folder monitoring






  - Create YandexMonitor struct in internal/monitor package with YandexClient reference
  - Implement NewYandexMonitor constructor with sync pairs, callback, and interval parameters
  - Create knownFiles map[string]bool with sync.Mutex for thread-safe access
  - Implement Start method that launches goroutine with time.Ticker for periodic checks
  - Implement checkFolders method to list files from Yandex and detect new ones
  - Compare current files with knownFiles map to identify new additions
  - Implement Stop method to stop ticker and close done channel
  - Map Yandex file paths to corresponding local paths based on sync pairs
  - _Requirements: 2.1, 2.4_

- [x] 6. Implement file transfer coordination






  - Create SyncCoordinator struct in internal/coordinator package with YandexClient and logger
  - Implement NewSyncCoordinator constructor with retry delay and max retries parameters
  - Implement TransferToYandex method (upload file with context, verify, then delete local)
  - Implement TransferToLocal method (download file with context, verify, then delete remote)
  - Add file existence checks using os.Stat before transfer operations
  - Implement retryOperation helper function with exponential backoff (max 3 retries, 10 second base delay)
  - Add comprehensive error handling for network, filesystem, and API errors
  - Use context.WithTimeout for all transfer operations (60 seconds for transfers)
  - Log all operations (transfer start, success, failure, deletion)
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 4.1, 4.2, 4.3, 4.4_

- [x] 7. Implement graceful shutdown handling





  - Create signal channel with signal.Notify for os.Interrupt and syscall.SIGTERM
  - Create root context with context.WithCancel
  - Create sync.WaitGroup to track active transfer operations
  - Implement shutdown goroutine that waits for signal in main
  - Cancel context to stop all operations when signal received
  - Wait for WaitGroup to ensure all transfers complete
  - Stop LocalMonitor and YandexMonitor (call Stop methods)
  - Close logger and write final shutdown message
  - Exit with code 0
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 8. Create main application entry point









  - Create main.go in cmd/sync directory with main function
  - Load configuration using config.LoadConfig("config.json")
  - Validate configuration (check token, sync pairs)
  - Initialize YandexClient and validate token with context
  - Validate all sync pairs (check local folders exist using os.Stat)
  - Create Yandex folders if they don't exist (call CreateFolder)
  - Initialize SyncLogger with log file path from config
  - Create SyncCoordinator with client, logger, and retry settings
  - Initialize and start LocalMonitor with transfer callback to coordinator
  - Initialize and start YandexMonitor with transfer callback to coordinator
  - Set up signal handling for graceful shutdown (os.Interrupt, syscall.SIGTERM)
  - Block main goroutine with select{} until shutdown signal
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 5.1_

- [x] 9. Create Go module files and documentation





  - Create go.mod with module name and Go version (1.19+)
  - Add dependencies: github.com/ilyabrin/disk and github.com/fsnotify/fsnotify
  - Run `go mod tidy` to populate go.sum
  - Create README.md with setup and build instructions
  - Document OAuth token acquisition process from oauth.yandex.ru
  - Add config.json example with comments explaining each field
  - Include cross-compilation commands for Windows/Linux/macOS
  - Add troubleshooting section for common issues (token errors, folder permissions, network issues)
  - Document how to run as Windows service (NSSM) or Linux systemd service
  - _Requirements: 3.1_

- [ ]* 10. Create integration tests
  - Write test for local-to-Yandex transfer flow in internal/coordinator package
  - Write test for Yandex-to-local transfer flow
  - Write test for multiple sync pairs working simultaneously
  - Write test for error handling and retry logic with mock client
  - Write test for graceful shutdown with context cancellation
  - Use table-driven tests where appropriate
  - Mock YandexClient interface for unit tests
  - _Requirements: 1.1, 1.2, 2.1, 2.2, 5.1_
