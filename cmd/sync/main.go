package main

import (
	"context"
	"fmt"
	"os"
	"os/signal"
	"strings"
	"sync"
	"syscall"
	"time"

	"yandex-disk-sync/internal/client"
	"yandex-disk-sync/internal/config"
	"yandex-disk-sync/internal/coordinator"
	"yandex-disk-sync/internal/logger"
	"yandex-disk-sync/internal/monitor"
)

func main() {
	fmt.Println("Yandex Disk Sync - Starting...")

	// Load configuration
	cfg, err := config.LoadConfig("config.json")
	if err != nil {
		fmt.Fprintf(os.Stderr, "Failed to load configuration: %v\n", err)
		os.Exit(1)
	}

	// Validate configuration
	if err := config.ValidateConfig(cfg); err != nil {
		fmt.Fprintf(os.Stderr, "Invalid configuration: %v\n", err)
		os.Exit(1)
	}

	// Initialize logger
	syncLogger, err := logger.NewSyncLogger(cfg.LogFile)
	if err != nil {
		fmt.Fprintf(os.Stderr, "Failed to initialize logger: %v\n", err)
		os.Exit(1)
	}
	defer syncLogger.Close()

	syncLogger.Info("Yandex Disk Sync started")

	// Create root context with cancel
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	// Initialize Yandex client
	yandexClient := client.NewYandexClient(cfg.YandexToken)

	// Validate token
	syncLogger.Info("Validating Yandex.Disk token...")
	if err := yandexClient.CheckToken(ctx); err != nil {
		syncLogger.Error(fmt.Sprintf("Token validation failed: %v", err))
		os.Exit(1)
	}
	syncLogger.Info("Token validated successfully")

	// Validate sync pairs and create Yandex folders if needed
	syncLogger.Info("Validating sync pairs...")
	for i, pair := range cfg.SyncPairs {
		syncLogger.Info(fmt.Sprintf("Checking sync pair %d: %s <-> %s", i+1, pair.LocalFolder, pair.YandexFolder))
		
		// Check if Yandex folder exists
		if !yandexClient.FileExists(ctx, pair.YandexFolder) {
			syncLogger.Info(fmt.Sprintf("Creating Yandex folder: %s", pair.YandexFolder))
			if err := yandexClient.CreateFolder(ctx, pair.YandexFolder); err != nil {
				// Ignore conflict errors (folder already exists)
				if !strings.Contains(err.Error(), "Conflict") && !strings.Contains(err.Error(), "already exists") {
					syncLogger.Error(fmt.Sprintf("Failed to create Yandex folder: %v", err))
					os.Exit(1)
				}
				syncLogger.Info(fmt.Sprintf("Yandex folder already exists: %s", pair.YandexFolder))
			} else {
				syncLogger.Info(fmt.Sprintf("Created Yandex folder: %s", pair.YandexFolder))
			}
		} else {
			syncLogger.Info(fmt.Sprintf("Yandex folder exists: %s", pair.YandexFolder))
		}
	}
	syncLogger.Info("All sync pairs validated")

	// Create WaitGroup to track active transfer operations
	var wg sync.WaitGroup

	// Initialize SyncCoordinator
	syncCoordinator := coordinator.NewSyncCoordinator(yandexClient, syncLogger, cfg.RetryDelay)

	// Create transfer callbacks that use WaitGroup and respect file_stable_time
	localToYandexCallback := func(localPath, yandexPath string) {
		wg.Add(1)
		go func() {
			defer wg.Done()
			
			// Wait for file to stabilize before transferring
			if cfg.FileStableTime > 0 {
				syncLogger.Info(fmt.Sprintf("Waiting %d seconds for file to stabilize: %s", cfg.FileStableTime, localPath))
				time.Sleep(time.Duration(cfg.FileStableTime) * time.Second)
			}
			
			if err := syncCoordinator.TransferToYandex(ctx, localPath, yandexPath); err != nil {
				syncLogger.Error(fmt.Sprintf("Transfer to Yandex failed: %v", err))
			}
		}()
	}

	yandexToLocalCallback := func(yandexPath, localPath string) {
		wg.Add(1)
		go func() {
			defer wg.Done()
			
			// Wait for file to stabilize before transferring
			if cfg.FileStableTime > 0 {
				syncLogger.Info(fmt.Sprintf("Waiting %d seconds for file to stabilize: %s", cfg.FileStableTime, yandexPath))
				time.Sleep(time.Duration(cfg.FileStableTime) * time.Second)
			}
			
			if err := syncCoordinator.TransferToLocal(ctx, yandexPath, localPath); err != nil {
				syncLogger.Error(fmt.Sprintf("Transfer to local failed: %v", err))
			}
		}()
	}

	// Initialize and start LocalMonitor
	syncLogger.Info("Starting local folder monitoring...")
	localMonitor, err := monitor.NewLocalMonitor(cfg.SyncPairs, localToYandexCallback)
	if err != nil {
		syncLogger.Error(fmt.Sprintf("Failed to create local monitor: %v", err))
		os.Exit(1)
	}
	if err := localMonitor.Start(); err != nil {
		syncLogger.Error(fmt.Sprintf("Failed to start local monitor: %v", err))
		os.Exit(1)
	}
	syncLogger.Info("Local folder monitoring started")

	// Initialize and start YandexMonitor
	syncLogger.Info("Starting Yandex.Disk folder monitoring...")
	yandexMonitor := monitor.NewYandexMonitor(yandexClient, cfg.SyncPairs, yandexToLocalCallback, cfg.CheckInterval, syncLogger)
	yandexMonitor.Start()
	syncLogger.Info("Yandex.Disk folder monitoring started")

	// Create signal channel for graceful shutdown
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, os.Interrupt, syscall.SIGTERM)

	// Start shutdown goroutine
	go func() {
		sig := <-sigChan
		syncLogger.Info(fmt.Sprintf("Received signal: %v", sig))
		syncLogger.Info("Initiating graceful shutdown...")

		// Cancel context to stop all operations
		cancel()

		// Stop monitors
		syncLogger.Info("Stopping monitors...")
		if err := localMonitor.Stop(); err != nil {
			syncLogger.Warning(fmt.Sprintf("Error stopping local monitor: %v", err))
		}
		yandexMonitor.Stop()
		syncLogger.Info("Monitors stopped")

		// Wait for active transfers to complete with timeout
		syncLogger.Info("Waiting for active transfers to complete...")
		done := make(chan struct{})
		go func() {
			wg.Wait()
			close(done)
		}()

		select {
		case <-done:
			syncLogger.Info("All transfers completed")
		case <-time.After(30 * time.Second):
			syncLogger.Warning("Timeout waiting for transfers to complete")
		}

		// Close logger and write final message
		syncLogger.Info("Yandex Disk Sync shutdown complete")
		syncLogger.Close()

		// Exit with code 0
		os.Exit(0)
	}()

	// Block main goroutine until shutdown
	syncLogger.Info("Sync system is running. Press Ctrl+C to stop.")
	select {}
}
