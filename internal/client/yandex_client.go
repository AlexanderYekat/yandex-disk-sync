package client

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"github.com/ilyabrin/disk"
)

// YandexClient wraps the Yandex.Disk API client
type YandexClient struct {
	client *disk.Client
}

// NewYandexClient creates a new YandexClient with the provided OAuth token
func NewYandexClient(token string) *YandexClient {
	client := disk.New(token)
	return &YandexClient{
		client: client,
	}
}

// CheckToken validates the OAuth token by checking disk info
func (yc *YandexClient) CheckToken(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()

	_, errResp := yc.client.Disk.Info(ctx, nil)
	if errResp != nil {
		return fmt.Errorf("token validation failed: %s", errResp.Message)
	}
	return nil
}

// UploadFile uploads a file from local path to Yandex.Disk with overwrite option
func (yc *YandexClient) UploadFile(ctx context.Context, localPath, yandexPath string) error {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()

	// Get upload link - we'll add overwrite as query parameter to the path
	pathWithOverwrite := yandexPath + "?overwrite=true"
	link, errResp := yc.client.Resources.GetUploadLink(ctx, pathWithOverwrite)
	if errResp != nil {
		return fmt.Errorf("failed to get upload link: %s", errResp.Message)
	}

	// Open the local file
	file, err := os.Open(localPath)
	if err != nil {
		return fmt.Errorf("failed to open local file: %w", err)
	}
	defer file.Close()

	// Upload file to the link
	req, err := http.NewRequestWithContext(ctx, "PUT", link.Href, file)
	if err != nil {
		return fmt.Errorf("failed to create upload request: %w", err)
	}

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return fmt.Errorf("failed to upload file: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return fmt.Errorf("upload failed with status: %d", resp.StatusCode)
	}

	return nil
}

// DownloadFile downloads a file from Yandex.Disk to local path
func (yc *YandexClient) DownloadFile(ctx context.Context, yandexPath, localPath string) error {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()

	// Get download link
	link, errResp := yc.client.Resources.DownloadURL(ctx, yandexPath, nil)
	if errResp != nil {
		return fmt.Errorf("failed to get download link: %s", errResp.Message)
	}

	// Ensure the directory exists
	dir := filepath.Dir(localPath)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return fmt.Errorf("failed to create directory: %w", err)
	}

	// Download file from the link
	req, err := http.NewRequestWithContext(ctx, "GET", link.Href, nil)
	if err != nil {
		return fmt.Errorf("failed to create download request: %w", err)
	}

	resp, err := yc.client.HTTPClient.Do(req)
	if err != nil {
		return fmt.Errorf("failed to download file: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return fmt.Errorf("download failed with status: %d", resp.StatusCode)
	}

	// Create local file
	file, err := os.Create(localPath)
	if err != nil {
		return fmt.Errorf("failed to create local file: %w", err)
	}
	defer file.Close()

	// Copy content to file
	_, err = io.Copy(file, resp.Body)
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
	_, errResp := yc.client.Resources.Meta(ctx, yandexPath, nil)
	return errResp == nil
}

// ListFiles lists all files in a Yandex.Disk folder
func (yc *YandexClient) ListFiles(ctx context.Context, yandexPath string) ([]string, error) {
	resource, errResp := yc.client.Resources.Meta(ctx, yandexPath, nil)
	if errResp != nil {
		return nil, fmt.Errorf("failed to get folder resource: %s", errResp.Message)
	}

	var files []string
	if resource.Embedded != nil && resource.Embedded.Items != nil {
		for _, item := range resource.Embedded.Items {
			// Only include files, not folders
			if item.Type == "file" {
				files = append(files, item.Path)
			}
		}
	}

	return files, nil
}
