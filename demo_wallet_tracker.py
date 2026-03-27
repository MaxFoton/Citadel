#!/usr/bin/env python3
"""
Demo script showing wallet_tracker.py functionality without actual API calls
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from wallet_tracker import WalletTracker, EtherscanAPI, RetryConfig
from unittest.mock import patch, MagicMock


def demo_with_mock_api():
    """Demo wallet tracker with mocked API responses."""
    print("🚀 Demo: Wallet Tracker with Mocked Etherscan API")
    print("=" * 50)
    
    # Initialize tracker
    tracker = WalletTracker()
    
    if not tracker.initialize():
        print("❌ Failed to initialize wallet tracker")
        return
    
    print("✅ Wallet tracker initialized successfully")
    
    # Mock API response
    mock_response = {
        'status': '1',
        'result': [
            {
                'hash': '0x1234567890123456789012345678901234567890123456789012345678901234',
                'blockNumber': '12345678',
                'timeStamp': '1640995200',
                'contractAddress': '0x1234567890123456789012345678901234567890',
                'from': '0xabcdefabcdefabcdefabcdefabcdefabcdefabcd',
                'to': '0x1234567890123456789012345678901234567890',
                'value': '1000000000000000000',
                'tokenName': 'Test Token',
                'tokenSymbol': 'TEST',
                'tokenDecimal': '18'
            }
        ]
    }
    
    # Test with mocked API
    with patch.object(tracker.etherscan_api.session, 'get') as mock_get:
        # Mock the response object
        mock_response_obj = MagicMock()
        mock_response_obj.status_code = 200
        mock_response_obj.json.return_value = mock_response
        mock_get.return_value = mock_response_obj
        
        print("\n📊 Tracking wallet transactions...")
        
        # Get address from environment or use default
        address = os.getenv('WALLET_ADDRESS', "0xeDC4aD99708E82dF0fF33562f1aa69F34703932e")
        result = tracker.track_wallet(address)
        
        if result['status'] == 'success':
            print(f"✅ Successfully tracked {result['transaction_count']} transactions")
            print(f"   Wallet: {result['address']}")
            print(f"   Message: {result['message']}")
        else:
            print(f"❌ Failed to track wallet: {result['message']}")
    
    # Test database storage
    print("\n💾 Checking database storage...")
    with tracker.db_handler.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM wallet_transactions")
        count = cursor.fetchone()[0]
        print(f"✅ {count} transactions stored in database")
        
        if count > 0:
            cursor.execute("SELECT wallet_address, token_symbol, value FROM wallet_transactions LIMIT 1")
            row = cursor.fetchone()
            print(f"   Sample record: {row[0]} - {row[1]} - {row[2]}")
    
    # Cleanup
    tracker.cleanup()
    print("\n🧹 Demo completed successfully!")


def demo_error_handling():
    """Demo error handling scenarios."""
    print("\n🛡️  Demo: Error Handling Scenarios")
    print("=" * 50)
    
    # Test retry mechanism
    print("\n🔄 Testing retry mechanism...")
    config = RetryConfig(max_attempts=3, base_delay=0.1, max_delay=1.0)
    api = EtherscanAPI("test_key", config)
    
    call_count = 0
    def mock_session_get(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 2:
            raise Exception("Network timeout")
        
        # Mock successful response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'status': '1', 'result': []}
        return mock_response
    
    with patch.object(api.session, 'get', side_effect=mock_session_get):
        try:
            result = api.get_erc20_transactions("0x1234567890123456789012345678901234567890")
            print(f"✅ Retry mechanism worked after {call_count} attempts")
        except Exception as e:
            print(f"❌ Retry failed: {e}")
    
    # Test non-retryable error
    print("\n🚫 Testing non-retryable error handling...")
    def mock_invalid_api_key(*args, **kwargs):
        # Mock response with invalid API key error
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'status': '0',
            'message': 'Invalid API Key',
            'result': []
        }
        return mock_response
    
    with patch.object(api.session, 'get', side_effect=mock_invalid_api_key):
        try:
            api.get_erc20_transactions("0x1234567890123456789012345678901234567890")
            print("❌ Should have failed on invalid API key")
        except Exception as e:
            print(f"✅ Correctly handled non-retryable error: {e}")


def demo_configuration():
    """Demo configuration validation."""
    print("\n⚙️  Demo: Configuration Validation")
    print("=" * 50)
    
    from wallet_tracker import ConfigValidator
    
    # Test with current configuration
    print("\n📋 Testing current configuration...")
    if ConfigValidator.validate():
        print("✅ Current configuration is valid")
        print(f"   API Key: {os.getenv('ETHERSCAN_API_KEY', 'Not set')}")
        print(f"   Database URL: {os.getenv('DATABASE_URL', 'Not set')}")
        print(f"   Track Interval: {os.getenv('TRACK_INTERVAL_SECONDS', '300 (default)')}")
    else:
        print("❌ Current configuration is invalid")
    
    print("\n🔧 Configuration requirements:")
    print("   - ETHERSCAN_API_KEY: Valid Etherscan API key")
    print("   - DATABASE_URL: Valid database connection string")
    print("   Optional:")
    print("   - CONTRACT_ADDRESS: Specific ERC20 contract to track")
    print("   - TRACK_INTERVAL_SECONDS: Polling interval in seconds")


def main():
    """Run all demos."""
    print("🎯 Wallet Tracker Demo Suite")
    print("This demo shows the improved wallet_tracker.py functionality")
    print("including error handling, retry mechanisms, and database operations.\n")
    
    try:
        demo_configuration()
        demo_with_mock_api()
        demo_error_handling()
        
        print("\n" + "=" * 50)
        print("🎉 All demos completed successfully!")
        print("\n📖 For more information, see WALLET_TRACKER_README.md")
        print("🚀 To run with real API calls, update your .env file with a valid Etherscan API key")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()