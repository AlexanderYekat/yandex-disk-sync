package coordinator

import (
	"context"
	"os"
	"path/filepath"
	"testing"
	"time"

	"yandex-disk-sync/internal/client"
	"yandex-disk-sync/internal/logger"
)

// TestNewSyncCoordinator tests the constructor
func TestNewSyncCoordinator(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client (with dummy token for testing)
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 10)

	if coordinator == nil {
		t.Fatal("Expected coordinator to be created")
	}
	if coordinator.client != yandexClient {
		t.Error("Client not set correctly")
	}
	if coordinator.logger != syncLogger {
		t.Error("Logger not set correctly")
	}
	if coordinator.retryDelay != 10*time.Second {
		t.Errorf("Expected retry delay of 10s, got %v", coordinator.retryDelay)
	}
	if coordinator.maxRetries != 3 {
		t.Errorf("Expected max retries of 3, got %d", coordinator.maxRetries)
	}
}

// TestTransferToYandex_FileNotExists tests transfer when source file doesn't exist
func TestTransferToYandex_FileNotExists(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 1)

	// Try to transfer non-existent file
	ctx := context.Background()
	err = coordinator.TransferToYandex(ctx, "/nonexistent/file.txt", "/remote/file.txt")

	if err == nil {
		t.Error("Expected error for non-existent file")
	}
}

// TestTransferToLocal_ContextCancellation tests that operations respect context cancellation
func TestTransferToLocal_ContextCancellation(t *testing.T) {
	// Skip this test as it requires a real Yandex.Disk connection
	// The FileExists check happens before we can test context cancellation in retry logic
	t.Skip("Skipping test that requires real Yandex.Disk connection")
}

// TestRetryOperation_Success tests successful operation on first try
func TestRetryOperation_Success(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 1)

	ctx := context.Background()
	callCount := 0

	// Operation that succeeds immediately
	err = coordinator.retryOperation(ctx, func() error {
		callCount++
		return nil
	})

	if err != nil {
		t.Errorf("Expected no error, got: %v", err)
	}
	if callCount != 1 {
		t.Errorf("Expected operation to be called once, got %d calls", callCount)
	}
}

// TestRetryOperation_EventualSuccess tests operation that succeeds after retries
func TestRetryOperation_EventualSuccess(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator with very short retry delay for testing
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 1)
	coordinator.retryDelay = 100 * time.Millisecond // Override for faster testing

	ctx := context.Background()
	callCount := 0

	// Operation that fails twice then succeeds
	err = coordinator.retryOperation(ctx, func() error {
		callCount++
		if callCount < 3 {
			return os.ErrPermission
		}
		return nil
	})

	if err != nil {
		t.Errorf("Expected no error after retries, got: %v", err)
	}
	if callCount != 3 {
		t.Errorf("Expected operation to be called 3 times, got %d calls", callCount)
	}
}

// TestRetryOperation_AllFail tests operation that fails all retries
func TestRetryOperation_AllFail(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator with very short retry delay for testing
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 1)
	coordinator.retryDelay = 100 * time.Millisecond // Override for faster testing

	ctx := context.Background()
	callCount := 0

	// Operation that always fails
	err = coordinator.retryOperation(ctx, func() error {
		callCount++
		return os.ErrPermission
	})

	if err == nil {
		t.Error("Expected error after all retries failed")
	}
	if callCount != 3 {
		t.Errorf("Expected operation to be called 3 times (max retries), got %d calls", callCount)
	}
}

// TestRetryOperation_ContextCancellation tests that retry respects context cancellation
func TestRetryOperation_ContextCancellation(t *testing.T) {
	// Create a temporary log file
	tmpLog := filepath.Join(t.TempDir(), "test.log")
	syncLogger, err := logger.NewSyncLogger(tmpLog)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer syncLogger.Close()

	// Create a client
	yandexClient := client.NewYandexClient("test_token")

	// Create coordinator
	coordinator := NewSyncCoordinator(yandexClient, syncLogger, 1)
	coordinator.retryDelay = 1 * time.Second // Longer delay to test cancellation

	ctx, cancel := context.WithCancel(context.Background())
	callCount := 0

	// Start operation in goroutine
	errChan := make(chan error, 1)
	go func() {
		errChan <- coordinator.retryOperation(ctx, func() error {
			callCount++
			return os.ErrPermission // Always fail to trigger retry
		})
	}()

	// Cancel context after a short delay
	time.Sleep(200 * time.Millisecond)
	cancel()

	// Wait for operation to complete
	err = <-errChan

	if err == nil {
		t.Error("Expected error due to context cancellation")
	}
	// Should have been called at least once, but not all 3 times due to cancellation
	if callCount >= 3 {
		t.Errorf("Expected fewer than 3 calls due to cancellation, got %d calls", callCount)
	}
}
