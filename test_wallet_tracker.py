#!/usr/bin/env python3
"""
Test script for wallet_tracker.py functionality
"""

import os
import sys
import tempfile
import sqlite3
from unittest.mock import patch, MagicMock

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wallet_tracker import (
    ConfigValidator, 
    DatabaseHandler, 
    EtherscanAPI, 
    RetryStrategy,
    RetryConfig,
    WalletTracker
)


def test_config_validator():
    """Test configuration validation."""
    print("Testing ConfigValidator...")
    
    # Test with missing environment variables
    with patch.dict(os.environ, {}, clear=True):
        assert not ConfigValidator.validate(), "Should fail with missing vars"
    
    # Test with invalid API key
    with patch.dict(os.environ, {
        'ETHERSCAN_API_KEY': 'short',
        'DATABASE_URL': 'sqlite:///test.db'
    }, clear=True):
        assert not ConfigValidator.validate(), "Should fail with short API key"
    
    # Test with invalid database URL
    with patch.dict(os.environ, {
        'ETHERSCAN_API_KEY': 'valid_api_key_123456789',
        'DATABASE_URL': 'invalid://url'
    }, clear=True):
        assert not ConfigValidator.validate(), "Should fail with invalid DB URL"
    
    print("✅ ConfigValidator tests passed")


def test_retry_strategy():
    """Test retry strategy functionality."""
    print("Testing RetryStrategy...")
    
    config = RetryConfig(max_attempts=3, base_delay=0.1, max_delay=1.0)
    strategy = RetryStrategy(config)
    
    # Test successful function
    def success_func():
        return "success"
    
    result = strategy.execute_with_retry(success_func)
    assert result == "success", "Should return success on first attempt"
    
    # Test function that fails then succeeds
    call_count = 0
    def fail_then_succeed():
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise Exception("Temporary failure")
        return "success"
    
    call_count = 0
    result = strategy.execute_with_retry(fail_then_succeed)
    assert result == "success", "Should retry and succeed"
    assert call_count == 2, "Should have been called twice"
    
    # Test non-retryable error
    def non_retryable_error():
        raise Exception("Invalid API Key")
    
    try:
        strategy.execute_with_retry(non_retryable_error)
        assert False, "Should have raised exception"
    except Exception as e:
        assert "Invalid API Key" in str(e), "Should raise non-retryable error"
    
    print("✅ RetryStrategy tests passed")


def test_database_handler():
    """Test database handler functionality."""
    print("Testing DatabaseHandler...")
    
    # Create temporary SQLite database
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp_file:
        db_path = tmp_file.name
    
    try:
        db_url = f"sqlite:///{db_path}"
        handler = DatabaseHandler(db_url)
        
        # Test connection
        with handler.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            assert result[0] == 1, "Should be able to execute query"
        
        # Test work_mem context (should work without error for SQLite)
        with handler.work_mem_context() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            result = cursor.fetchone()
            assert result[0] == 1, "Work_mem context should work"
        
        handler.close_pool()
        
    finally:
        # Clean up
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    print("✅ DatabaseHandler tests passed")


def test_etherscan_api_validation():
    """Test Etherscan API address validation."""
    print("Testing EtherscanAPI address validation...")
    
    api = EtherscanAPI("test_key")
    
    # Test valid addresses
    valid_addresses = [
        "0x1234567890123456789012345678901234567890",
        "0xabcdefabcdefabcdefabcdefabcdefabcdefabcd"
    ]
    
    for addr in valid_addresses:
        assert api._validate_address(addr), f"Should validate {addr} as valid"
    
    # Test invalid addresses
    invalid_addresses = [
        "",  # Empty
        "0x",  # Too short
        "1234567890123456789012345678901234567890",  # Missing 0x
        "0x123456789012345678901234567890123456789",  # Too short
        "0x12345678901234567890123456789012345678900",  # Too long
        "0xg123456789012345678901234567890123456789",  # Invalid hex
    ]
    
    for addr in invalid_addresses:
        assert not api._validate_address(addr), f"Should validate {addr} as invalid"
    
    print("✅ EtherscanAPI validation tests passed")


def test_wallet_tracker_initialization():
    """Test wallet tracker initialization."""
    print("Testing WalletTracker initialization...")
    
    # Create temporary SQLite database
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp_file:
        db_path = tmp_file.name
    
    try:
        # Mock environment variables
        with patch.dict(os.environ, {
            'ETHERSCAN_API_KEY': 'test_api_key_123456789',
            'DATABASE_URL': f'sqlite:///{db_path}'
        }, clear=True):
            
            tracker = WalletTracker()
            
            # Test initialization
            result = tracker.initialize()
            assert result, "Should initialize successfully"
            
            # Test cleanup
            tracker.cleanup()
    
    finally:
        # Clean up
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    print("✅ WalletTracker initialization tests passed")


def main():
    """Run all tests."""
    print("🧪 Running wallet_tracker.py tests...\n")
    
    try:
        test_config_validator()
        test_retry_strategy()
        test_database_handler()
        test_etherscan_api_validation()
        test_wallet_tracker_initialization()
        
        print("\n🎉 All tests passed! wallet_tracker.py is working correctly.")
        return 0
        
    except Exception as e:
        print(f"\n❌ Test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())