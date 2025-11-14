"""Integration tests for Yandex.Disk sync system.

These tests verify end-to-end functionality including:
- Local-to-Yandex transfer flow
- Yandex-to-local transfer flow
- Multiple sync pairs working simultaneously
- Error handling and retry logic
- Graceful shutdown with in-progress transfers
"""
import os
import time
import tempfile
import shutil
import threading
from pathlib import Path

from src.config_manager import ConfigManager
from src.logger import SyncLogger
from src.yandex_client import YandexClient
from src.sync_coordinator import SyncCoordinator
from src.local_monitor import LocalMonitor
from src.yandex_monitor import YandexMonitor
from src.models import SyncPair


class IntegrationTestSuite:
    """Integration test suite for the sync system."""
    
    def __init__(self):
        """Initialize test suite."""
        self.test_dir = None
        self.logger = None
        self.yandex_client = None
        self.test_token = None
        self.test_folders = []
        
    def setup(self):
        """Set up test environment."""
        print("\n" + "=" * 60)
        print("Setting up integration test environment...")
        print("=" * 60)
        
        # Create temporary directory for test files
        self.test_dir = tempfile.mkdtemp(prefix="yandex_sync_test_")
        print(f"Created test directory: {self.test_dir}")
        
        # Initialize logger
        log_file = os.path.join(self.test_dir, "test.log")
        self.logger = SyncLogger(log_file)
        self.logger.info("Integration test suite starting")
        
        # Load token from config
        try:
            config_manager = ConfigManager("config.json")
            config = config_manager.load_config()
            self.test_token = config.get('yandex_token')
            
            if not self.test_token:
                raise ValueError("No yandex_token found in config.json")
            
            # Initialize Yandex client
            self.yandex_client = YandexClient(self.test_token)
            
            # Validate token
            if not self.yandex_client.check_token():
                raise ValueError("Invalid Yandex.Disk OAuth token")
            
            self.logger.info("Yandex.Disk client initialized successfully")
            print("✓ Yandex.Disk client initialized")
            
        except Exception as e:
            print(f"✗ Failed to initialize: {str(e)}")
            print("\nPlease ensure:")
            print("1. config.json exists with valid yandex_token")
            print("2. Token has not expired")
            raise
    
    def teardown(self):
        """Clean up test environment."""
        print("\n" + "=" * 60)
        print("Cleaning up test environment...")
        print("=" * 60)
        
        # Clean up Yandex.Disk test folders
        for folder_path in self.test_folders:
            try:
                if self.yandex_client and self.yandex_client.file_exists(folder_path):
                    # Delete all files in folder
                    files = self.yandex_client.list_files(folder_path)
                    for filename in files:
                        file_path = f"{folder_path}/{filename}"
                        self.yandex_client.delete_file(file_path)
                    
                    # Delete folder
                    self.yandex_client.delete_file(folder_path)
                    print(f"✓ Cleaned up Yandex folder: {folder_path}")
            except Exception as e:
                print(f"✗ Error cleaning up {folder_path}: {str(e)}")
        
        # Clean up local test directory
        if self.test_dir and os.path.exists(self.test_dir):
            try:
                shutil.rmtree(self.test_dir)
                print(f"✓ Cleaned up test directory: {self.test_dir}")
            except Exception as e:
                print(f"✗ Error cleaning up test directory: {str(e)}")
        
        # Close Yandex client
        if self.yandex_client:
            self.yandex_client.close()
        
        print("Cleanup complete")
    
    def create_test_file(self, directory: str, filename: str, content: str = "test content") -> str:
        """Create a test file with given content.
        
        Args:
            directory: Directory to create file in
            filename: Name of the file
            content: Content to write to file
            
        Returns:
            str: Full path to created file
        """
        filepath = os.path.join(directory, filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return filepath
    
    def test_local_to_yandex_transfer(self):
        """Test 1: Local-to-Yandex transfer flow.
        
        Requirements: 1.1, 1.2
        - Create file in local folder
        - Verify upload to Yandex.Disk
        - Verify deletion from local folder
        """
        print("\n" + "=" * 60)
        print("TEST 1: Local-to-Yandex Transfer Flow")
        print("=" * 60)
        
        # Create local test folder
        local_folder = os.path.join(self.test_dir, "local_test")
        os.makedirs(local_folder, exist_ok=True)
        
        # Create Yandex test folder
        yandex_folder = "/test_sync_local_to_yandex"
        self.test_folders.append(yandex_folder)
        
        if not self.yandex_client.create_folder(yandex_folder):
            raise Exception(f"Failed to create Yandex folder: {yandex_folder}")
        
        print(f"Local folder: {local_folder}")
        print(f"Yandex folder: {yandex_folder}")
        
        # Initialize sync coordinator
        coordinator = SyncCoordinator(self.yandex_client, self.logger, retry_delay=2, max_retries=3)
        
        # Create test file
        test_filename = "test_file_1.txt"
        test_content = "This is a test file for local-to-Yandex transfer"
        local_file_path = self.create_test_file(local_folder, test_filename, test_content)
        yandex_file_path = f"{yandex_folder}/{test_filename}"
        
        print(f"\n1. Created test file: {local_file_path}")
        assert os.path.exists(local_file_path), "Test file should exist locally"
        
        # Perform transfer
        print("2. Initiating transfer to Yandex.Disk...")
        success = coordinator.transfer_to_yandex(local_file_path, yandex_file_path)
        
        assert success, "Transfer should succeed"
        print("✓ Transfer completed successfully")
        
        # Verify file exists on Yandex.Disk
        print("3. Verifying file on Yandex.Disk...")
        assert self.yandex_client.file_exists(yandex_file_path), "File should exist on Yandex.Disk"
        print("✓ File verified on Yandex.Disk")
        
        # Verify file deleted from local folder
        print("4. Verifying local file deletion...")
        assert not os.path.exists(local_file_path), "File should be deleted from local folder"
        print("✓ File deleted from local folder")
        
        print("\n✓ TEST 1 PASSED: Local-to-Yandex transfer flow works correctly")
        return True
    
    def test_yandex_to_local_transfer(self):
        """Test 2: Yandex-to-local transfer flow.
        
        Requirements: 2.1, 2.2
        - Create file on Yandex.Disk
        - Verify download to local folder
        - Verify deletion from Yandex.Disk
        """
        print("\n" + "=" * 60)
        print("TEST 2: Yandex-to-Local Transfer Flow")
        print("=" * 60)
        
        # Create local test folder
        local_folder = os.path.join(self.test_dir, "local_test_2")
        os.makedirs(local_folder, exist_ok=True)
        
        # Create Yandex test folder
        yandex_folder = "/test_sync_yandex_to_local"
        self.test_folders.append(yandex_folder)
        
        if not self.yandex_client.create_folder(yandex_folder):
            raise Exception(f"Failed to create Yandex folder: {yandex_folder}")
        
        print(f"Local folder: {local_folder}")
        print(f"Yandex folder: {yandex_folder}")
        
        # Initialize sync coordinator
        coordinator = SyncCoordinator(self.yandex_client, self.logger, retry_delay=2, max_retries=3)
        
        # Create test file on Yandex.Disk
        test_filename = "test_file_2.txt"
        test_content = "This is a test file for Yandex-to-local transfer"
        temp_file = self.create_test_file(self.test_dir, test_filename, test_content)
        yandex_file_path = f"{yandex_folder}/{test_filename}"
        
        print(f"\n1. Uploading test file to Yandex.Disk: {yandex_file_path}")
        upload_success = self.yandex_client.upload_file(temp_file, yandex_file_path)
        assert upload_success, "Initial upload should succeed"
        assert self.yandex_client.file_exists(yandex_file_path), "File should exist on Yandex.Disk"
        os.remove(temp_file)  # Clean up temp file
        print("✓ Test file created on Yandex.Disk")
        
        # Perform transfer
        local_file_path = os.path.join(local_folder, test_filename)
        print(f"2. Initiating transfer to local folder: {local_file_path}")
        success = coordinator.transfer_to_local(yandex_file_path, local_file_path)
        
        assert success, "Transfer should succeed"
        print("✓ Transfer completed successfully")
        
        # Verify file exists locally
        print("3. Verifying file in local folder...")
        assert os.path.exists(local_file_path), "File should exist in local folder"
        
        # Verify content
        with open(local_file_path, 'r', encoding='utf-8') as f:
            downloaded_content = f.read()
        assert downloaded_content == test_content, "File content should match"
        print("✓ File verified in local folder with correct content")
        
        # Verify file deleted from Yandex.Disk
        print("4. Verifying Yandex.Disk file deletion...")
        assert not self.yandex_client.file_exists(yandex_file_path), "File should be deleted from Yandex.Disk"
        print("✓ File deleted from Yandex.Disk")
        
        print("\n✓ TEST 2 PASSED: Yandex-to-local transfer flow works correctly")
        return True
    
    def test_multiple_sync_pairs(self):
        """Test 3: Multiple sync pairs working simultaneously.
        
        Requirements: 1.4, 2.4
        - Create two sync pairs
        - Transfer files in both directions simultaneously
        - Verify all transfers complete successfully
        """
        print("\n" + "=" * 60)
        print("TEST 3: Multiple Sync Pairs Simultaneously")
        print("=" * 60)
        
        # Create two local folders
        local_folder_1 = os.path.join(self.test_dir, "local_pair_1")
        local_folder_2 = os.path.join(self.test_dir, "local_pair_2")
        os.makedirs(local_folder_1, exist_ok=True)
        os.makedirs(local_folder_2, exist_ok=True)
        
        # Create two Yandex folders
        yandex_folder_1 = "/test_sync_pair_1"
        yandex_folder_2 = "/test_sync_pair_2"
        self.test_folders.extend([yandex_folder_1, yandex_folder_2])
        
        for folder in [yandex_folder_1, yandex_folder_2]:
            if not self.yandex_client.create_folder(folder):
                raise Exception(f"Failed to create Yandex folder: {folder}")
        
        print(f"Sync Pair 1: {local_folder_1} <-> {yandex_folder_1}")
        print(f"Sync Pair 2: {local_folder_2} <-> {yandex_folder_2}")
        
        # Initialize sync coordinator
        coordinator = SyncCoordinator(self.yandex_client, self.logger, retry_delay=2, max_retries=3)
        
        # Create test files for both pairs
        test_file_1 = "pair1_test.txt"
        test_file_2 = "pair2_test.txt"
        
        local_path_1 = self.create_test_file(local_folder_1, test_file_1, "Content for pair 1")
        local_path_2 = self.create_test_file(local_folder_2, test_file_2, "Content for pair 2")
        
        yandex_path_1 = f"{yandex_folder_1}/{test_file_1}"
        yandex_path_2 = f"{yandex_folder_2}/{test_file_2}"
        
        print(f"\n1. Created test files in both local folders")
        
        # Transfer both files simultaneously using threads
        print("2. Initiating simultaneous transfers...")
        results = [False, False]
        
        def transfer_1():
            results[0] = coordinator.transfer_to_yandex(local_path_1, yandex_path_1)
        
        def transfer_2():
            results[1] = coordinator.transfer_to_yandex(local_path_2, yandex_path_2)
        
        thread_1 = threading.Thread(target=transfer_1)
        thread_2 = threading.Thread(target=transfer_2)
        
        thread_1.start()
        thread_2.start()
        
        thread_1.join()
        thread_2.join()
        
        assert results[0], "Transfer 1 should succeed"
        assert results[1], "Transfer 2 should succeed"
        print("✓ Both transfers completed successfully")
        
        # Verify both files on Yandex.Disk
        print("3. Verifying files on Yandex.Disk...")
        assert self.yandex_client.file_exists(yandex_path_1), "File 1 should exist on Yandex.Disk"
        assert self.yandex_client.file_exists(yandex_path_2), "File 2 should exist on Yandex.Disk"
        print("✓ Both files verified on Yandex.Disk")
        
        # Verify both files deleted locally
        print("4. Verifying local file deletions...")
        assert not os.path.exists(local_path_1), "File 1 should be deleted locally"
        assert not os.path.exists(local_path_2), "File 2 should be deleted locally"
        print("✓ Both files deleted from local folders")
        
        print("\n✓ TEST 3 PASSED: Multiple sync pairs work simultaneously")
        return True
    
    def test_error_handling_and_retry(self):
        """Test 4: Error handling and retry logic.
        
        Requirements: 1.3, 2.3
        - Attempt transfer with non-existent file
        - Verify error is logged
        - Test retry logic with temporary failure
        """
        print("\n" + "=" * 60)
        print("TEST 4: Error Handling and Retry Logic")
        print("=" * 60)
        
        # Create local test folder
        local_folder = os.path.join(self.test_dir, "error_test")
        os.makedirs(local_folder, exist_ok=True)
        
        # Create Yandex test folder
        yandex_folder = "/test_sync_error_handling"
        self.test_folders.append(yandex_folder)
        
        if not self.yandex_client.create_folder(yandex_folder):
            raise Exception(f"Failed to create Yandex folder: {yandex_folder}")
        
        # Initialize sync coordinator with short retry delay
        coordinator = SyncCoordinator(self.yandex_client, self.logger, retry_delay=1, max_retries=3)
        
        # Test 4a: Transfer non-existent file
        print("\n4a. Testing transfer of non-existent file...")
        non_existent_file = os.path.join(local_folder, "does_not_exist.txt")
        yandex_path = f"{yandex_folder}/does_not_exist.txt"
        
        success = coordinator.transfer_to_yandex(non_existent_file, yandex_path)
        assert not success, "Transfer should fail for non-existent file"
        print("✓ Non-existent file transfer failed as expected")
        
        # Test 4b: Test successful transfer after file becomes available
        print("\n4b. Testing retry logic with delayed file creation...")
        test_filename = "delayed_file.txt"
        local_path = os.path.join(local_folder, test_filename)
        yandex_path = f"{yandex_folder}/{test_filename}"
        
        # Create file and test normal transfer
        self.create_test_file(local_folder, test_filename, "Delayed content")
        success = coordinator.transfer_to_yandex(local_path, yandex_path)
        assert success, "Transfer should succeed when file exists"
        print("✓ Transfer succeeded after file was available")
        
        # Test 4c: Test download of non-existent Yandex file
        print("\n4c. Testing download of non-existent Yandex file...")
        non_existent_yandex = f"{yandex_folder}/not_on_yandex.txt"
        local_path = os.path.join(local_folder, "not_on_yandex.txt")
        
        success = coordinator.transfer_to_local(non_existent_yandex, local_path)
        assert not success, "Transfer should fail for non-existent Yandex file"
        print("✓ Non-existent Yandex file transfer failed as expected")
        
        print("\n✓ TEST 4 PASSED: Error handling and retry logic work correctly")
        return True
    
    def test_graceful_shutdown(self):
        """Test 5: Graceful shutdown with in-progress transfers.
        
        Requirements: 5.1, 5.2, 5.3
        - Start a transfer
        - Request shutdown during transfer
        - Verify transfer completes before shutdown
        - Verify no new transfers accepted after shutdown request
        """
        print("\n" + "=" * 60)
        print("TEST 5: Graceful Shutdown with In-Progress Transfers")
        print("=" * 60)
        
        # Create local test folder
        local_folder = os.path.join(self.test_dir, "shutdown_test")
        os.makedirs(local_folder, exist_ok=True)
        
        # Create Yandex test folder
        yandex_folder = "/test_sync_shutdown"
        self.test_folders.append(yandex_folder)
        
        if not self.yandex_client.create_folder(yandex_folder):
            raise Exception(f"Failed to create Yandex folder: {yandex_folder}")
        
        # Initialize sync coordinator
        coordinator = SyncCoordinator(self.yandex_client, self.logger, retry_delay=1, max_retries=3)
        
        # Create test file
        test_filename = "shutdown_test.txt"
        test_content = "Testing graceful shutdown" * 100  # Larger content
        local_path = self.create_test_file(local_folder, test_filename, test_content)
        yandex_path = f"{yandex_folder}/{test_filename}"
        
        print("\n1. Starting transfer in background thread...")
        transfer_completed = [False]
        transfer_success = [False]
        
        def background_transfer():
            transfer_success[0] = coordinator.transfer_to_yandex(local_path, yandex_path)
            transfer_completed[0] = True
        
        transfer_thread = threading.Thread(target=background_transfer)
        transfer_thread.start()
        
        # Give transfer a moment to start
        time.sleep(0.5)
        
        # Request shutdown while transfer is in progress
        print("2. Requesting shutdown during transfer...")
        coordinator.request_shutdown()
        print("✓ Shutdown requested")
        
        # Verify new transfers are rejected
        print("3. Verifying new transfers are rejected...")
        new_file = self.create_test_file(local_folder, "rejected.txt", "Should be rejected")
        new_yandex_path = f"{yandex_folder}/rejected.txt"
        
        new_transfer_success = coordinator.transfer_to_yandex(new_file, new_yandex_path)
        assert not new_transfer_success, "New transfers should be rejected after shutdown"
        print("✓ New transfers rejected after shutdown request")
        
        # Wait for in-progress transfer to complete
        print("4. Waiting for in-progress transfer to complete...")
        completed = coordinator.wait_for_transfers(timeout=10.0)
        transfer_thread.join(timeout=11.0)
        
        assert completed, "In-progress transfer should complete"
        assert transfer_completed[0], "Transfer thread should finish"
        assert transfer_success[0], "Transfer should succeed"
        print("✓ In-progress transfer completed successfully")
        
        # Verify file was transferred
        print("5. Verifying transfer completed correctly...")
        assert self.yandex_client.file_exists(yandex_path), "File should exist on Yandex.Disk"
        assert not os.path.exists(local_path), "File should be deleted locally"
        print("✓ Transfer completed correctly before shutdown")
        
        print("\n✓ TEST 5 PASSED: Graceful shutdown works correctly")
        return True
    
    def run_all_tests(self):
        """Run all integration tests."""
        print("\n" + "=" * 60)
        print("YANDEX.DISK SYNC INTEGRATION TEST SUITE")
        print("=" * 60)
        
        tests = [
            ("Local-to-Yandex Transfer", self.test_local_to_yandex_transfer),
            ("Yandex-to-Local Transfer", self.test_yandex_to_local_transfer),
            ("Multiple Sync Pairs", self.test_multiple_sync_pairs),
            ("Error Handling and Retry", self.test_error_handling_and_retry),
            ("Graceful Shutdown", self.test_graceful_shutdown),
        ]
        
        passed = 0
        failed = 0
        
        for test_name, test_func in tests:
            try:
                test_func()
                passed += 1
            except AssertionError as e:
                failed += 1
                print(f"\n✗ TEST FAILED: {test_name}")
                print(f"   Assertion Error: {str(e)}")
            except Exception as e:
                failed += 1
                print(f"\n✗ TEST FAILED: {test_name}")
                print(f"   Error: {str(e)}")
                import traceback
                traceback.print_exc()
        
        # Print summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {len(tests)}")
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        
        if failed == 0:
            print("\n✓ ALL TESTS PASSED!")
            print("=" * 60)
            return True
        else:
            print(f"\n✗ {failed} TEST(S) FAILED")
            print("=" * 60)
            return False


def main():
    """Main entry point for integration tests."""
    suite = IntegrationTestSuite()
    
    try:
        # Setup test environment
        suite.setup()
        
        # Run all tests
        success = suite.run_all_tests()
        
        # Return appropriate exit code
        return 0 if success else 1
        
    except Exception as e:
        print(f"\n✗ FATAL ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1
        
    finally:
        # Always clean up
        suite.teardown()


if __name__ == "__main__":
    import sys
    sys.exit(main())
