package monitor

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/fsnotify/fsnotify"
	"yandex-disk-sync/internal/config"
)

// LocalMonitor monitors local folders for new files
type LocalMonitor struct {
	watcher   *fsnotify.Watcher
	syncPairs []config.SyncPair
	callback  func(localPath, yandexPath string)
	done      chan bool
}

// NewLocalMonitor creates a new LocalMonitor instance
func NewLocalMonitor(syncPairs []config.SyncPair, callback func(string, string)) (*LocalMonitor, error) {
	watcher, err := fsnotify.NewWatcher()
	if err != nil {
		return nil, fmt.Errorf("failed to create watcher: %w", err)
	}

	lm := &LocalMonitor{
		watcher:   watcher,
		syncPairs: syncPairs,
		callback:  callback,
		done:      make(chan bool),
	}

	// Add all sync pair folders and their subdirectories to the watcher
	// This will NOT trigger callbacks for existing files, only for new ones
	for _, pair := range syncPairs {
		if err := lm.addRecursive(pair.LocalFolder); err != nil {
			watcher.Close()
			return nil, fmt.Errorf("failed to add folder %s: %w", pair.LocalFolder, err)
		}
	}

	return lm, nil
}

// addRecursive adds a directory and all its subdirectories to the watcher
func (lm *LocalMonitor) addRecursive(path string) error {
	return filepath.Walk(path, func(walkPath string, info os.FileInfo, err error) error {
		if err != nil {
			return err
		}
		if info.IsDir() {
			if err := lm.watcher.Add(walkPath); err != nil {
				return fmt.Errorf("failed to watch directory %s: %w", walkPath, err)
			}
		}
		return nil
	})
}

// Start begins monitoring local folders in a goroutine
func (lm *LocalMonitor) Start() error {
	// Do initial scan of existing files
	lm.initialScan()
	
	go lm.processEvents()
	return nil
}

// initialScan scans all local folders and processes existing files
func (lm *LocalMonitor) initialScan() {
	for _, pair := range lm.syncPairs {
		// Check if this direction is enabled
		if pair.Direction != "to_yandex" && pair.Direction != "both" {
			continue
		}
		
		// Walk through the local folder
		filepath.Walk(pair.LocalFolder, func(path string, info os.FileInfo, err error) error {
			if err != nil {
				return nil // Skip errors
			}
			
			// Only process files, not directories
			if !info.IsDir() {
				// Map to Yandex path and trigger callback
				yandexPath, shouldSync := lm.mapToYandexPath(path)
				if yandexPath != "" && shouldSync {
					lm.callback(path, yandexPath)
				}
			}
			
			return nil
		})
	}
}

// Stop stops the local monitor and closes the watcher
func (lm *LocalMonitor) Stop() error {
	close(lm.done)
	return lm.watcher.Close()
}

// processEvents handles file system events
func (lm *LocalMonitor) processEvents() {
	for {
		select {
		case event, ok := <-lm.watcher.Events:
			if !ok {
				return
			}
			
			// Handle Create events for new files
			if event.Op&fsnotify.Create == fsnotify.Create {
				lm.handleCreate(event.Name)
			}

		case err, ok := <-lm.watcher.Errors:
			if !ok {
				return
			}
			// Log error but continue monitoring
			fmt.Printf("Watcher error: %v\n", err)

		case <-lm.done:
			return
		}
	}
}

// handleCreate processes file creation events
func (lm *LocalMonitor) handleCreate(path string) {
	// Check if it's a file (not a directory)
	info, err := os.Stat(path)
	if err != nil {
		// File might have been deleted already, ignore
		return
	}

	if info.IsDir() {
		// If it's a new directory, add it to the watcher
		if err := lm.watcher.Add(path); err != nil {
			fmt.Printf("Failed to watch new directory %s: %v\n", path, err)
		}
		return
	}

	// It's a file, map it to the corresponding Yandex path
	yandexPath, shouldSync := lm.mapToYandexPath(path)
	if yandexPath != "" && shouldSync {
		lm.callback(path, yandexPath)
	}
}

// mapToYandexPath maps a local file path to its corresponding Yandex path
// Returns the Yandex path and a boolean indicating if this direction should be synced
func (lm *LocalMonitor) mapToYandexPath(localPath string) (string, bool) {
	// Normalize the local path
	localPath = filepath.Clean(localPath)

	// Find the matching sync pair
	for _, pair := range lm.syncPairs {
		cleanLocalFolder := filepath.Clean(pair.LocalFolder)
		
		// Check if the file is within this sync pair's local folder
		if strings.HasPrefix(localPath, cleanLocalFolder) {
			// Check if this direction is enabled
			if pair.Direction != "to_yandex" && pair.Direction != "both" {
				return "", false
			}
			
			// Get the relative path from the local folder
			relPath, err := filepath.Rel(cleanLocalFolder, localPath)
			if err != nil {
				continue
			}

			// Convert Windows path separators to forward slashes for Yandex
			relPath = filepath.ToSlash(relPath)

			// Construct the Yandex path
			yandexPath := pair.YandexFolder
			if !strings.HasSuffix(yandexPath, "/") {
				yandexPath += "/"
			}
			yandexPath += relPath

			return yandexPath, true
		}
	}

	return "", false
}
