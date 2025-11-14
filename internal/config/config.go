package config

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"
)

// Config represents the application configuration
type Config struct {
	YandexToken     string     `json:"yandex_token"`
	SyncPairs       []SyncPair `json:"sync_pairs"`
	CheckInterval   int        `json:"check_interval"`
	RetryDelay      int        `json:"retry_delay"`
	FileStableTime  int        `json:"file_stable_time"`
	LogFile         string     `json:"log_file"`
}

// SyncPair represents a pair of folders to synchronize
type SyncPair struct {
	LocalFolder  string `json:"local_folder"`
	YandexFolder string `json:"yandex_folder"`
	Direction    string `json:"direction"` // "to_yandex", "to_local", or "both"
}

// LoadConfig reads and unmarshals the JSON configuration file
func LoadConfig(configPath string) (*Config, error) {
	data, err := os.ReadFile(configPath)
	if err != nil {
		return nil, fmt.Errorf("failed to read config file: %w", err)
	}

	var config Config
	if err := json.Unmarshal(data, &config); err != nil {
		return nil, fmt.Errorf("failed to parse config JSON: %w", err)
	}

	return &config, nil
}

// ValidateConfig checks if the configuration is valid
func ValidateConfig(config *Config) error {
	if config == nil {
		return fmt.Errorf("config is nil")
	}

	// Validate OAuth token
	if config.YandexToken == "" {
		return fmt.Errorf("yandex_token is required")
	}
	if len(config.YandexToken) < 10 {
		return fmt.Errorf("yandex_token appears to be invalid (too short)")
	}

	// Validate sync pairs
	if len(config.SyncPairs) == 0 {
		return fmt.Errorf("at least one sync pair is required")
	}

	for i, pair := range config.SyncPairs {
		if err := validateSyncPair(&pair, i); err != nil {
			return err
		}
	}

	// Set defaults if not specified
	if config.CheckInterval <= 0 {
		config.CheckInterval = 10
	}
	if config.RetryDelay <= 0 {
		config.RetryDelay = 10
	}
	if config.FileStableTime < 0 {
		config.FileStableTime = 5
	}
	if config.LogFile == "" {
		config.LogFile = "sync.log"
	}

	return nil
}

// validateSyncPair validates a single sync pair
func validateSyncPair(pair *SyncPair, index int) error {
	if pair.LocalFolder == "" {
		return fmt.Errorf("sync_pairs[%d]: local_folder is required", index)
	}
	if pair.YandexFolder == "" {
		return fmt.Errorf("sync_pairs[%d]: yandex_folder is required", index)
	}

	// Check if local folder exists
	info, err := os.Stat(pair.LocalFolder)
	if err != nil {
		if os.IsNotExist(err) {
			return fmt.Errorf("sync_pairs[%d]: local folder does not exist: %s", index, pair.LocalFolder)
		}
		return fmt.Errorf("sync_pairs[%d]: failed to check local folder: %w", index, err)
	}
	if !info.IsDir() {
		return fmt.Errorf("sync_pairs[%d]: local path is not a directory: %s", index, pair.LocalFolder)
	}

	// Validate Yandex folder path format
	if !strings.HasPrefix(pair.YandexFolder, "/") {
		return fmt.Errorf("sync_pairs[%d]: yandex_folder must start with '/': %s", index, pair.YandexFolder)
	}

	// Validate direction field (default to "both" if not specified)
	if pair.Direction == "" {
		pair.Direction = "both"
	}
	validDirections := map[string]bool{"to_yandex": true, "to_local": true, "both": true}
	if !validDirections[pair.Direction] {
		return fmt.Errorf("sync_pairs[%d]: direction must be 'to_yandex', 'to_local', or 'both': got '%s'", index, pair.Direction)
	}

	return nil
}
