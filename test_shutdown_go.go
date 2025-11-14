package main

import (
	"context"
	"fmt"
	"os"
	"os/signal"
	"sync"
	"syscall"
	"time"
)

// Simple test to verify graceful shutdown pattern
func main() {
	fmt.Println("Testing graceful shutdown pattern...")

	// Create root context with cancel
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	// Create WaitGroup to track active operations
	var wg sync.WaitGroup

	// Simulate some background work
	for i := 0; i < 3; i++ {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			fmt.Printf("Worker %d started\n", id)
			
			select {
			case <-time.After(10 * time.Second):
				fmt.Printf("Worker %d completed normally\n", id)
			case <-ctx.Done():
				fmt.Printf("Worker %d cancelled\n", id)
			}
		}(i)
	}

	// Create signal channel for graceful shutdown
	sigChan := make(chan os.Signal, 1)
	signal.Notify(sigChan, os.Interrupt, syscall.SIGTERM)

	// Start shutdown goroutine
	go func() {
		sig := <-sigChan
		fmt.Printf("\nReceived signal: %v\n", sig)
		fmt.Println("Initiating graceful shutdown...")

		// Cancel context to stop all operations
		cancel()

		// Wait for active operations to complete with timeout
		fmt.Println("Waiting for workers to complete...")
		done := make(chan struct{})
		go func() {
			wg.Wait()
			close(done)
		}()

		select {
		case <-done:
			fmt.Println("All workers completed")
		case <-time.After(5 * time.Second):
			fmt.Println("Timeout waiting for workers to complete")
		}

		fmt.Println("Shutdown complete")
		os.Exit(0)
	}()

	// Block main goroutine until shutdown
	fmt.Println("System is running. Press Ctrl+C to stop.")
	select {}
}
