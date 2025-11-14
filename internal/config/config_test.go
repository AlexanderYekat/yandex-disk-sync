package config

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

func TestLoadConfig(t *testing.T) {
	// Create a temporary config file
	tmpDir := t.TempDir()
	configPath := filepath.Join(tmpDir, "config.json")
	
	// Create the config using proper JSON marshaling to handle path escaping
	testConfig := Config{
		YandexToken: "test_token_1234567890",
		SyncPairs: []SyncPair{
			{
				LocalFolder:  tmpDir,
				YandexFolder: "/test/folder",
			},
		},
		CheckInterval: 15,
		RetryDelay:    5,
		LogFile:       "test.log",
	}
	
	configBytes, err := json.Marshal(testConfig)
	if err != nil {
		t.Fatalf("Failed to marshal test config: %v", err)
	}
	
	if err := os.WriteFile(configPath, configBytes, 0644); err != nil {
		t.Fatalf("Failed to create test config: %v", err)
	}
	
	config, err := LoadConfig(configPath)
	if err != nil {
		t.Fatalf("LoadConfig failed: %v", err)
	}
	
	if config.YandexToken != "test_token_1234567890" {
		t.Errorf("Expected token 'test_token_1234567890', got '%s'", config.YandexToken)
	}
	if len(config.SyncPairs) != 1 {
		t.Errorf("Expected 1 sync pair, got %d", len(config.SyncPairs))
	}
	if config.CheckInterval != 15 {
		t.Errorf("Expected check_interval 15, got %d", config.CheckInterval)
	}
}

func TestLoadConfigInvalidJSON(t *testing.T) {
	tmpDir := t.TempDir()
	configPath := filepath.Join(tmpDir, "invalid.json")
	
	if err := os.WriteFile(configPath, []byte("invalid json"), 0644); err != nil {
		t.Fatalf("Failed to create test config: %v", err)
	}
	
	_, err := LoadConfig(configPath)
	if err == nil {
		t.Error("Expected error for invalid JSON, got nil")
	}
}

func TestValidateConfig(t *testing.T) {
	tmpDir := t.TempDir()
	
	tests := []struct {
		name    string
		config  *Config
		wantErr bool
	}{
		{
			name: "valid config",
			config: &Config{
				YandexToken: "valid_token_1234567890",
				SyncPairs: []SyncPair{
					{
						LocalFolder:  tmpDir,
						YandexFolder: "/test/folder",
					},
				},
				CheckInterval: 10,
				RetryDelay:    10,
				LogFile:       "test.log",
			},
			wantErr: false,
		},
		{
			name: "missing token",
			config: &Config{
				SyncPairs: []SyncPair{
					{
						LocalFolder:  tmpDir,
						YandexFolder: "/test/folder",
					},
				},
			},
			wantErr: true,
		},
		{
			name: "short token",
			config: &Config{
				YandexToken: "short",
				SyncPairs: []SyncPair{
					{
						LocalFolder:  tmpDir,
						YandexFolder: "/test/folder",
					},
				},
			},
			wantErr: true,
		},
		{
			name: "no sync pairs",
			config: &Config{
				YandexToken: "valid_token_1234567890",
				SyncPairs:   []SyncPair{},
			},
			wantErr: true,
		},
		{
			name: "invalid yandex folder path",
			config: &Config{
				YandexToken: "valid_token_1234567890",
				SyncPairs: []SyncPair{
					{
						LocalFolder:  tmpDir,
						YandexFolder: "no_leading_slash",
					},
				},
			},
			wantErr: true,
		},
	}
	
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			err := ValidateConfig(tt.config)
			if (err != nil) != tt.wantErr {
				t.Errorf("ValidateConfig() error = %v, wantErr %v", err, tt.wantErr)
			}
		})
	}
}
