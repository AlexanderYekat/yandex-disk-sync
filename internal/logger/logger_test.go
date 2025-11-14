package logger

import (
	"os"
	"strings"
	"testing"
)

func TestNewSyncLogger(t *testing.T) {
	// Create a temporary log file
	logFile := "test_sync.log"
	defer os.Remove(logFile)

	logger, err := NewSyncLogger(logFile)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}
	defer logger.Close()

	if logger.logger == nil {
		t.Error("Logger should not be nil")
	}

	if logger.file == nil {
		t.Error("File handle should not be nil")
	}
}

func TestLoggerMethods(t *testing.T) {
	// Create a temporary log file
	logFile := "test_sync_methods.log"
	defer os.Remove(logFile)

	logger, err := NewSyncLogger(logFile)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}

	// Test logging methods
	logger.Info("Test info message")
	logger.Error("Test error message")
	logger.Warning("Test warning message")

	// Close the logger
	err = logger.Close()
	if err != nil {
		t.Errorf("Failed to close logger: %v", err)
	}

	// Read the log file and verify content
	content, err := os.ReadFile(logFile)
	if err != nil {
		t.Fatalf("Failed to read log file: %v", err)
	}

	logContent := string(content)

	// Verify all log levels are present
	if !strings.Contains(logContent, "[INFO] Test info message") {
		t.Error("Log file should contain INFO message")
	}

	if !strings.Contains(logContent, "[ERROR] Test error message") {
		t.Error("Log file should contain ERROR message")
	}

	if !strings.Contains(logContent, "[WARNING] Test warning message") {
		t.Error("Log file should contain WARNING message")
	}
}

func TestLoggerClose(t *testing.T) {
	logFile := "test_sync_close.log"
	defer os.Remove(logFile)

	logger, err := NewSyncLogger(logFile)
	if err != nil {
		t.Fatalf("Failed to create logger: %v", err)
	}

	// Close the logger
	err = logger.Close()
	if err != nil {
		t.Errorf("Failed to close logger: %v", err)
	}

	// Closing again should not cause an error
	err = logger.Close()
	if err != nil {
		t.Errorf("Closing logger twice should not cause an error: %v", err)
	}
}

func TestNewSyncLoggerInvalidPath(t *testing.T) {
	// Try to create logger with invalid path
	_, err := NewSyncLogger("/invalid/path/that/does/not/exist/test.log")
	if err == nil {
		t.Error("Expected error when creating logger with invalid path")
	}
}
