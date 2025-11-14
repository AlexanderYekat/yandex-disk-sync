"""Simple test script to verify graceful shutdown functionality."""
import threading
import time
from src.sync_coordinator import SyncCoordinator
from src.logger import SyncLogger
from src.yandex_client import YandexClient


def test_shutdown_mechanism():
    """Test that shutdown mechanism works correctly."""
    print("Testing graceful shutdown mechanism...")
    
    # Create a mock logger
    logger = SyncLogger("test_shutdown.log")
    
    # Create a mock YandexClient (won't actually connect)
    # This is just for testing the shutdown mechanism
    client = YandexClient("dummy_token_for_testing")
    
    # Create coordinator
    coordinator = SyncCoordinator(client, logger, retry_delay=1, max_retries=1)
    
    # Test 1: Verify transfers can be tracked
    print("\n[Test 1] Testing transfer tracking...")
    assert coordinator._active_transfers == 0, "Should start with 0 transfers"
    
    can_proceed = coordinator._increment_transfers()
    assert can_proceed == True, "Should allow transfer before shutdown"
    assert coordinator._active_transfers == 1, "Should have 1 active transfer"
    
    coordinator._decrement_transfers()
    assert coordinator._active_transfers == 0, "Should return to 0 transfers"
    print("✓ Transfer tracking works correctly")
    
    # Test 2: Verify shutdown flag prevents new transfers
    print("\n[Test 2] Testing shutdown flag...")
    coordinator.request_shutdown()
    
    can_proceed = coordinator._increment_transfers()
    assert can_proceed == False, "Should reject transfers after shutdown requested"
    assert coordinator._active_transfers == 0, "Should not increment transfer count"
    print("✓ Shutdown flag prevents new transfers")
    
    # Test 3: Verify wait_for_transfers with no active transfers
    print("\n[Test 3] Testing wait_for_transfers with no active transfers...")
    completed = coordinator.wait_for_transfers(timeout=2.0)
    assert completed == True, "Should complete immediately with no transfers"
    print("✓ wait_for_transfers completes immediately when no transfers active")
    
    # Test 4: Verify wait_for_transfers with active transfers
    print("\n[Test 4] Testing wait_for_transfers with active transfers...")
    coordinator2 = SyncCoordinator(client, logger, retry_delay=1, max_retries=1)
    
    # Simulate an active transfer
    coordinator2._increment_transfers()
    
    def complete_transfer_after_delay():
        time.sleep(1)
        coordinator2._decrement_transfers()
    
    thread = threading.Thread(target=complete_transfer_after_delay)
    thread.start()
    
    start_time = time.time()
    completed = coordinator2.wait_for_transfers(timeout=5.0)
    elapsed = time.time() - start_time
    
    thread.join()
    
    assert completed == True, "Should complete after transfer finishes"
    assert 0.8 < elapsed < 2.0, f"Should take ~1 second, took {elapsed:.2f}s"
    print(f"✓ wait_for_transfers waited correctly ({elapsed:.2f}s)")
    
    # Test 5: Verify timeout works
    print("\n[Test 5] Testing wait_for_transfers timeout...")
    coordinator3 = SyncCoordinator(client, logger, retry_delay=1, max_retries=1)
    coordinator3._increment_transfers()  # Simulate stuck transfer
    
    start_time = time.time()
    completed = coordinator3.wait_for_transfers(timeout=1.0)
    elapsed = time.time() - start_time
    
    assert completed == False, "Should timeout with stuck transfer"
    assert 0.8 < elapsed < 1.5, f"Should timeout after ~1 second, took {elapsed:.2f}s"
    print(f"✓ wait_for_transfers timeout works correctly ({elapsed:.2f}s)")
    
    print("\n" + "=" * 60)
    print("All shutdown mechanism tests passed! ✓")
    print("=" * 60)


if __name__ == "__main__":
    test_shutdown_mechanism()
