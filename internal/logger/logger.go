package logger

import (
	"fmt"
	"io"
	"log"
	"os"
)

// SyncLogger handles logging to both console and file
type SyncLogger struct {
	logger *log.Logger
	file   *os.File
}

// NewSyncLogger creates a new logger that writes to both console and file
func NewSyncLogger(logFile string) (*SyncLogger, error) {
	// Open log file with append mode, create if doesn't exist
	file, err := os.OpenFile(logFile, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0666)
	if err != nil {
		return nil, fmt.Errorf("failed to open log file: %w", err)
	}

	// Create MultiWriter for dual output (console and file)
	multiWriter := io.MultiWriter(os.Stdout, file)

	// Create logger with timestamp formatting
	logger := log.New(multiWriter, "", log.LstdFlags)

	return &SyncLogger{
		logger: logger,
		file:   file,
	}, nil
}

// Info logs an informational message
func (sl *SyncLogger) Info(message string) {
	sl.logger.Printf("[INFO] %s", message)
}

// Error logs an error message
func (sl *SyncLogger) Error(message string) {
	sl.logger.Printf("[ERROR] %s", message)
}

// Warning logs a warning message
func (sl *SyncLogger) Warning(message string) {
	sl.logger.Printf("[WARNING] %s", message)
}

// Close properly closes the log file
func (sl *SyncLogger) Close() error {
	if sl.file != nil {
		err := sl.file.Close()
		sl.file = nil // Set to nil to prevent double close
		return err
	}
	return nil
}
