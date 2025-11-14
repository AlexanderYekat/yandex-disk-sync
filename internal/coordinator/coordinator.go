package coordinator

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"yandex-disk-sync/internal/client"
	"yandex-disk-sync/internal/logger"
)

// SyncCoordinator coordinates file transfers between local and Yandex.Disk
type SyncCoordinator struct {
	client     *client.YandexClient
	logger     *logger.SyncLogger
	retryDelay time.Duration
	maxRetries int
}

// NewSyncCoordinator creates a new SyncCoordinator with the specified parameters
func NewSyncCoordinator(yandexClient *client.YandexClient, syncLogger *logger.SyncLogger, retryDelay int) *SyncCoordinator {
	return &SyncCoordinator{
		client:     yandexClient,
		logger:     syncLogger,
		retryDelay: time.Duration(retryDelay) * time.Second,
		maxRetries: 3,
	}
}

// TransferToYandex uploads a file from local path to Yandex.Disk, then deletes the local file
func (sc *SyncCoordinator) TransferToYandex(ctx context.Context, localPath, yandexPath string) error {
	// Log transfer start
	sc.logger.Info(fmt.Sprintf("Starting transfer to Yandex: %s -> %s", localPath, yandexPath))

	// Check if source file exists
	if _, err := os.Stat(localPath); err != nil {
		if os.IsNotExist(err) {
			sc.logger.Error(fmt.Sprintf("Source file does not exist: %s", localPath))
			return fmt.Errorf("source file does not exist: %w", err)
		}
		sc.logger.Error(fmt.Sprintf("Failed to check source file: %s", err.Error()))
		return fmt.Errorf("failed to check source file: %w", err)
	}

	// Perform upload with retry logic
	err := sc.retryOperation(ctx, func() error {
		// Create context with timeout for upload operation
		uploadCtx, cancel := context.WithTimeout(ctx, 60*time.Second)
		defer cancel()

		return sc.client.UploadFile(uploadCtx, localPath, yandexPath)
	})

	if err != nil {
		sc.logger.Error(fmt.Sprintf("Failed to upload file after %d retries: %s -> %s: %s", sc.maxRetries, localPath, yandexPath, err.Error()))
		return fmt.Errorf("upload failed after retries: %w", err)
	}

	// Verify file was uploaded successfully with retry
	verifyCtx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	
	verified := false
	for attempt := 0; attempt < 5; attempt++ {
		if sc.client.FileExists(verifyCtx, yandexPath) {
			verified = true
			break
		}
		// Wait a bit before retrying (Yandex might need time to process)
		if attempt < 4 {
			time.Sleep(time.Second)
		}
	}
	
	if !verified {
		sc.logger.Error(fmt.Sprintf("File verification failed after upload: %s", yandexPath))
		return fmt.Errorf("file verification failed: file not found on Yandex.Disk")
	}

	// Delete local file after successful upload
	if err := os.Remove(localPath); err != nil {
		sc.logger.Warning(fmt.Sprintf("Failed to delete local file after upload: %s: %s", localPath, err.Error()))
		return fmt.Errorf("failed to delete local file: %w", err)
	}

	sc.logger.Info(fmt.Sprintf("Successfully transferred to Yandex: %s", filepath.Base(localPath)))
	sc.logger.Info(fmt.Sprintf("Deleted local file: %s", localPath))

	return nil
}

// TransferToLocal downloads a file from Yandex.Disk to local path, then deletes the remote file
func (sc *SyncCoordinator) TransferToLocal(ctx context.Context, yandexPath, localPath string) error {
	// Log transfer start
	sc.logger.Info(fmt.Sprintf("Starting transfer to local: %s -> %s", yandexPath, localPath))

	// Check if source file exists on Yandex.Disk
	checkCtx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	
	if !sc.client.FileExists(checkCtx, yandexPath) {
		sc.logger.Error(fmt.Sprintf("Source file does not exist on Yandex.Disk: %s", yandexPath))
		return fmt.Errorf("source file does not exist on Yandex.Disk")
	}

	// Perform download with retry logic
	err := sc.retryOperation(ctx, func() error {
		// Create context with timeout for download operation
		downloadCtx, cancel := context.WithTimeout(ctx, 60*time.Second)
		defer cancel()

		return sc.client.DownloadFile(downloadCtx, yandexPath, localPath)
	})

	if err != nil {
		sc.logger.Error(fmt.Sprintf("Failed to download file after %d retries: %s -> %s: %s", sc.maxRetries, yandexPath, localPath, err.Error()))
		return fmt.Errorf("download failed after retries: %w", err)
	}

	// Verify file was downloaded successfully
	if _, err := os.Stat(localPath); err != nil {
		sc.logger.Error(fmt.Sprintf("File verification failed after download: %s", localPath))
		return fmt.Errorf("file verification failed: %w", err)
	}

	// Delete remote file after successful download
	deleteCtx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	
	if err := sc.client.DeleteFile(deleteCtx, yandexPath); err != nil {
		sc.logger.Warning(fmt.Sprintf("Failed to delete remote file after download: %s: %s", yandexPath, err.Error()))
		return fmt.Errorf("failed to delete remote file: %w", err)
	}

	sc.logger.Info(fmt.Sprintf("Successfully transferred to local: %s", filepath.Base(localPath)))
	sc.logger.Info(fmt.Sprintf("Deleted remote file: %s", yandexPath))

	return nil
}

// retryOperation executes an operation with exponential backoff retry logic
func (sc *SyncCoordinator) retryOperation(ctx context.Context, operation func() error) error {
	var lastErr error
	
	for attempt := 0; attempt < sc.maxRetries; attempt++ {
		// Check if context is cancelled
		select {
		case <-ctx.Done():
			return fmt.Errorf("operation cancelled: %w", ctx.Err())
		default:
		}

		// Execute the operation
		err := operation()
		if err == nil {
			return nil
		}

		lastErr = err
		
		// Don't retry on the last attempt
		if attempt < sc.maxRetries-1 {
			// Calculate delay with exponential backoff
			delay := sc.retryDelay * time.Duration(1<<uint(attempt))
			sc.logger.Warning(fmt.Sprintf("Operation failed (attempt %d/%d), retrying in %v: %s", attempt+1, sc.maxRetries, delay, err.Error()))
			
			// Wait before retry, but respect context cancellation
			select {
			case <-time.After(delay):
				// Continue to next retry
			case <-ctx.Done():
				return fmt.Errorf("operation cancelled during retry: %w", ctx.Err())
			}
		}
	}

	return fmt.Errorf("operation failed after %d attempts: %w", sc.maxRetries, lastErr)
}
