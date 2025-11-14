package monitor

import (
	"context"
	"fmt"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"yandex-disk-sync/internal/config"
)

// YandexClient interface defines the methods needed from the Yandex client
type YandexClient interface {
	ListFiles(ctx context.Context, yandexPath string) ([]string, error)
}

// Logger interface for logging
type Logger interface {
	Info(message string)
	Error(message string)
	Warning(message string)
}

// YandexMonitor monitors Yandex.Disk folders for new files
type YandexMonitor struct {
	client     YandexClient
	syncPairs  []config.SyncPair
	callback   func(yandexPath, localPath string)
	interval   time.Duration
	knownFiles map[string]bool
	mu         sync.Mutex
	done       chan bool
	ticker     *time.Ticker
	logger     Logger
}

// NewYandexMonitor creates a new YandexMonitor instance
func NewYandexMonitor(client YandexClient, syncPairs []config.SyncPair, callback func(string, string), interval int, logger Logger) *YandexMonitor {
	return &YandexMonitor{
		client:     client,
		syncPairs:  syncPairs,
		callback:   callback,
		interval:   time.Duration(interval) * time.Second,
		knownFiles: make(map[string]bool),
		done:       make(chan bool),
		logger:     logger,
	}
}

// Start begins monitoring Yandex.Disk folders in a goroutine
func (ym *YandexMonitor) Start() {
	ym.ticker = time.NewTicker(ym.interval)
	go ym.monitorLoop()
}

// Stop stops the Yandex monitor and closes the ticker
func (ym *YandexMonitor) Stop() {
	if ym.ticker != nil {
		ym.ticker.Stop()
	}
	close(ym.done)
}

// monitorLoop runs the periodic check loop
func (ym *YandexMonitor) monitorLoop() {
	// Do an initial check immediately
	ctx := context.Background()
	ym.checkFolders(ctx)

	for {
		select {
		case <-ym.ticker.C:
			ctx := context.Background()
			ym.checkFolders(ctx)

		case <-ym.done:
			return
		}
	}
}

// checkFolders checks all Yandex folders for new files
func (ym *YandexMonitor) checkFolders(ctx context.Context) {
	for _, pair := range ym.syncPairs {
		ym.checkFolder(ctx, pair)
	}
}

// checkFolder checks a single Yandex folder for new files
func (ym *YandexMonitor) checkFolder(ctx context.Context, pair config.SyncPair) {
	// Check if this direction is enabled
	if pair.Direction != "to_local" && pair.Direction != "both" {
		return
	}
	
	// List files in the Yandex folder
	files, err := ym.client.ListFiles(ctx, pair.YandexFolder)
	if err != nil {
		if ym.logger != nil {
			ym.logger.Error(fmt.Sprintf("Error listing files in %s: %v", pair.YandexFolder, err))
		}
		return
	}

	if ym.logger != nil && len(files) > 0 {
		ym.logger.Info(fmt.Sprintf("Found %d files in %s", len(files), pair.YandexFolder))
	}

	// Check each file to see if it's new
	for _, filePath := range files {
		ym.mu.Lock()
		isKnown := ym.knownFiles[filePath]
		if !isKnown {
			// Mark as known before processing to avoid duplicate processing
			ym.knownFiles[filePath] = true
		}
		ym.mu.Unlock()

		if !isKnown {
			if ym.logger != nil {
				ym.logger.Info(fmt.Sprintf("Detected new file on Yandex.Disk: %s", filePath))
			}
			// Map to local path and trigger callback
			localPath := ym.mapToLocalPath(filePath, pair)
			if localPath != "" {
				ym.callback(filePath, localPath)
			} else if ym.logger != nil {
				ym.logger.Warning(fmt.Sprintf("Could not map Yandex path to local: %s", filePath))
			}
		}
	}
}

// mapToLocalPath maps a Yandex file path to its corresponding local path
func (ym *YandexMonitor) mapToLocalPath(yandexPath string, pair config.SyncPair) string {
	// Normalize the Yandex path
	yandexPath = strings.TrimSpace(yandexPath)
	
	// Remove "disk:" prefix if present
	yandexPath = strings.TrimPrefix(yandexPath, "disk:")
	
	// Ensure the Yandex folder path ends with /
	yandexFolder := pair.YandexFolder
	if !strings.HasSuffix(yandexFolder, "/") {
		yandexFolder += "/"
	}

	// Check if the file is within this sync pair's Yandex folder
	if strings.HasPrefix(yandexPath, yandexFolder) {
		// Get the relative path from the Yandex folder
		relPath := strings.TrimPrefix(yandexPath, yandexFolder)
		
		// Convert forward slashes to OS-specific path separators
		relPath = filepath.FromSlash(relPath)

		// Construct the local path
		localPath := filepath.Join(pair.LocalFolder, relPath)
		return localPath
	}

	return ""
}
