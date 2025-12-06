#!/usr/bin/env python3
"""
Simple test to verify wallet_tracker can be imported and basic functionality works
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Test import
try:
    from wallet_tracker import WalletTracker, ConfigValidator
    print("✅ Successfully imported wallet_tracker modules")
except ImportError as e:
    print(f"❌ Failed to import: {e}")
    exit(1)

# Test basic functionality
if __name__ == "__main__":
    print("🧪 Testing basic wallet_tracker functionality...")
    
    # Test configuration validation
    print("Testing configuration validation...")
    if ConfigValidator.validate():
        print("✅ Configuration validation passed")
    else:
        print("❌ Configuration validation failed")
        print("Make sure your .env file contains:")
        print("- ETHERSCAN_API_KEY")
        print("- DATABASE_URL")
        exit(1)
    
    # Test wallet tracker initialization
    print("Testing wallet tracker initialization...")
    tracker = WalletTracker()
    if tracker.initialize():
        print("✅ Wallet tracker initialized successfully")
        tracker.cleanup()
    else:
        print("❌ Wallet tracker initialization failed")
        exit(1)
    
    print("🎉 All basic tests passed!")