package client

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/ilyabrin/disk"
)

// YandexClient wraps the Yandex.Disk API client
type YandexClient struct {
	client *disk.Client
	token  string
}

// NewYandexClient creates a new YandexClient with the provided OAuth token
func NewYandexClient(token string) *YandexClient {
	client := disk.New(token)
	return &YandexClient{
		client: client,
		token:  token,
	}
}

// CheckToken validates the OAuth token by making a direct API call
func (yc *YandexClient) CheckToken(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()

	// Make a direct HTTP request to validate the token
	req, err := http.NewRequestWithContext(ctx, "GET", "https://cloud-api.yandex.net/v1/disk", nil)
	if err != nil {
		return fmt.Errorf("failed to create request: %w", err)
	}

	// Set the authorization header with the token
	req.Header.Set("Authorization", "OAuth "+yc.token)

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return fmt.Errorf("failed to validate token: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode == 401 {
		return fmt.Errorf("invalid or expired token")
	}
	
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		body, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("token validation failed with status %d: %s", resp.StatusCode, string(body))
	}

	return nil
}

// UploadFile uploads a file from local path to Yandex.Disk with overwrite option
func (yc *YandexClient) UploadFile(ctx context.Context, localPath, yandexPath string) error {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()

	// Build the API URL with overwrite parameter
	apiURL := "https://cloud-api.yandex.net/v1/disk/resources/upload?path=" + url.QueryEscape(yandexPath) + "&overwrite=true"
	
	// Make direct HTTP request to get upload link
	req, err := http.NewRequestWithContext(ctx, "GET", apiURL, nil)
	if err != nil {
		return fmt.Errorf("failed to create request: %w", err)
	}
	req.Header.Set("Authorization", "OAuth "+yc.token)

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return fmt.Errorf("failed to get upload link: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		body, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("failed to get upload link (status %d): %s", resp.StatusCode, string(body))
	}

	// Parse the response to get the upload URL
	var linkResp struct {
		Href string `json:"href"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&linkResp); err != nil {
		return fmt.Errorf("failed to parse upload link response: %w", err)
	}

	// Open the local file
	file, err := os.Open(localPath)
	if err != nil {
		return fmt.Errorf("failed to open local file: %w", err)
	}
	defer file.Close()

	// Upload file to the link
	uploadReq, err := http.NewRequestWithContext(ctx, "PUT", linkResp.Href, file)
	if err != nil {
		return fmt.Errorf("failed to create upload request: %w", err)
	}

	uploadResp, err := yc.client.HTTPClient.Do(uploadReq)
	if err != nil {
		return fmt.Errorf("failed to upload file: %w", err)
	}
	defer uploadResp.Body.Close()

	if uploadResp.StatusCode < 200 || uploadResp.StatusCode >= 300 {
		return fmt.Errorf("upload failed with status: %d", uploadResp.StatusCode)
	}

	return nil
}

// DownloadFile downloads a file from Yandex.Disk to local path
func (yc *YandexClient) DownloadFile(ctx context.Context, yandexPath, localPath string) error {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()

	// Build the API URL to get download link
	apiURL := "https://cloud-api.yandex.net/v1/disk/resources/download?path=" + url.QueryEscape(yandexPath)
	
	// Make direct HTTP request to get download link
	req, err := http.NewRequestWithContext(ctx, "GET", apiURL, nil)
	if err != nil {
		return fmt.Errorf("failed to create request: %w", err)
	}
	req.Header.Set("Authorization", "OAuth "+yc.token)

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return fmt.Errorf("failed to get download link: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		body, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("failed to get download link (status %d): %s", resp.StatusCode, string(body))
	}

	// Parse the response to get the download URL
	var linkResp struct {
		Href string `json:"href"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&linkResp); err != nil {
		return fmt.Errorf("failed to parse download link response: %w", err)
	}

	// Ensure the directory exists
	dir := filepath.Dir(localPath)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return fmt.Errorf("failed to create directory: %w", err)
	}

	// Download file from the link
	downloadReq, err := http.NewRequestWithContext(ctx, "GET", linkResp.Href, nil)
	if err != nil {
		return fmt.Errorf("failed to create download request: %w", err)
	}

	downloadResp, err := yc.client.HTTPClient.Do(downloadReq)
	if err != nil {
		return fmt.Errorf("failed to download file: %w", err)
	}
	defer downloadResp.Body.Close()

	if downloadResp.StatusCode < 200 || downloadResp.StatusCode >= 300 {
		return fmt.Errorf("download failed with status: %d", downloadResp.StatusCode)
	}

	// Create local file
	file, err := os.Create(localPath)
	if err != nil {
		return fmt.Errorf("failed to create local file: %w", err)
	}
	defer file.Close()

	// Copy content to file
	_, err = io.Copy(file, downloadResp.Body)
	if err != nil {
		return fmt.Errorf("failed to write file content: %w", err)
	}

	return nil
}

// DeleteFile permanently deletes a file from Yandex.Disk
func (yc *YandexClient) DeleteFile(ctx context.Context, yandexPath string) error {
	params := &disk.QueryParams{
		"permanently": "true",
	}
	errResp := yc.client.Resources.Delete(ctx, yandexPath, true, params)
	if errResp != nil {
		return fmt.Errorf("failed to delete file: %s", errResp.Message)
	}
	return nil
}

// CreateFolder creates a folder on Yandex.Disk
func (yc *YandexClient) CreateFolder(ctx context.Context, yandexPath string) error {
	_, errResp := yc.client.Resources.CreateDir(ctx, yandexPath, nil)
	if errResp != nil {
		return fmt.Errorf("failed to create folder: %s", errResp.Message)
	}
	return nil
}

// FileExists checks if a file or folder exists on Yandex.Disk
func (yc *YandexClient) FileExists(ctx context.Context, yandexPath string) bool {
	// Make direct HTTP request to check if file exists
	apiURL := "https://cloud-api.yandex.net/v1/disk/resources?path=" + url.QueryEscape(yandexPath)
	
	req, err := http.NewRequestWithContext(ctx, "GET", apiURL, nil)
	if err != nil {
		return false
	}
	req.Header.Set("Authorization", "OAuth "+yc.token)

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()

	// File exists if we get a 200 status
	return resp.StatusCode == 200
}

// ListFiles lists all files in a Yandex.Disk folder
func (yc *YandexClient) ListFiles(ctx context.Context, yandexPath string) ([]string, error) {
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()

	// Use direct HTTP request to avoid library issues with Cyrillic paths
	// Properly URL-encode the path parameter
	apiURL := fmt.Sprintf("https://cloud-api.yandex.net/v1/disk/resources?path=%s&limit=1000", url.QueryEscape(yandexPath))
	req, err := http.NewRequestWithContext(ctx, "GET", apiURL, nil)
	if err != nil {
		return nil, fmt.Errorf("failed to create request: %w", err)
	}

	req.Header.Set("Authorization", "OAuth "+yc.token)

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return nil, fmt.Errorf("failed to list files: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode == 404 {
		return []string{}, nil // Folder doesn't exist, return empty list
	}

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		body, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("list files failed with status %d: %s", resp.StatusCode, string(body))
	}

	// Parse the JSON response
	var result struct {
		Embedded struct {
			Items []struct {
				Type string `json:"type"`
				Path string `json:"path"`
			} `json:"items"`
		} `json:"_embedded"`
	}

	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return nil, fmt.Errorf("failed to decode response: %w", err)
	}

	var files []string
	for _, item := range result.Embedded.Items {
		// Only include files, not folders
		if item.Type == "file" {
			// Remove "disk:" prefix if present
			path := item.Path
			if strings.HasPrefix(path, "disk:") {
				path = strings.TrimPrefix(path, "disk:")
			}
			files = append(files, path)
		}
	}

	return files, nil
}
