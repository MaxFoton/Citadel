# Wallet Tracker

A robust Python script for tracking ERC20 token transactions from Ethereum wallets using the Etherscan API with improved error handling, retry mechanisms, and database connection pooling.

## Features

### ✅ Fixed Issues
- **NOTOK Etherscan API Error Handling**: Proper handling of different API response statuses
- **Connection Pooling**: Uses PostgreSQL connection pooling for efficient database operations
- **Retry Mechanism**: Exponential backoff retry strategy for API failures
- **Configuration Validation**: Validates all required environment variables at startup
- **Graceful Shutdown**: Handles SIGTERM/SIGINT signals for clean shutdown

### 🚀 Improvements
- **Enhanced Error Handling**: Comprehensive error handling with detailed logging
- **Performance Optimized**: Connection pooling and efficient database operations
- **Configurable**: Customizable retry settings and tracking intervals
- **Production Ready**: Signal handlers, logging, and resource cleanup
- **Database Support**: Works with both SQLite and PostgreSQL

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Copy and configure environment variables:
```bash
cp .env.example .env
# Edit .env with your actual values
```

## Configuration

Set the following environment variables in your `.env` file:

### Required
- `ETHERSCAN_API_KEY`: Your Etherscan API key (get from [etherscan.io/apis](https://etherscan.io/apis))
- `DATABASE_URL`: Database connection string
- **Wallet Addresses**: Choose one method below

### Wallet Address Configuration

Choose **one** of the following methods to specify wallet addresses:

#### Method 1: Multiple Addresses (Recommended)
```bash
WALLET_ADDRESSES=0x1234567890123456789012345678901234567890,0xabcdefabcdefabcdefabcdefabcdefabcdefabcd
```

#### Method 2: Single Address
```bash
WALLET_ADDRESS=0x1234567890123456789012345678901234567890
```

#### Method 3: Fallback
If neither is set, the script will use an example address and show a warning.

### Optional
- `CONTRACT_ADDRESS`: Specific ERC20 contract address to track
- `TRACK_INTERVAL_SECONDS`: Tracking interval in seconds (default: 300)

### Database URL Formats

**SQLite:**
```
DATABASE_URL=sqlite:///path/to/database.sqlite3
```

**PostgreSQL:**
```
DATABASE_URL=postgres://username:password@hostname:port/database_name
```

## Usage

### Basic Usage
```bash
python wallet_tracker.py
```

The script will track the default wallet address and store ERC20 transactions in the configured database.

### Custom Addresses
Modify the `addresses` list in the `main()` function to track specific wallets:

```python
addresses = [
    "0xeDC4aD99708E82dF0fF33562f1aa69F34703932e",
    "0xYourOtherWalletAddress...",
    # Add more addresses as needed
]
```

### Environment Variables
```bash
export ETHERSCAN_API_KEY="your_api_key_here"
export DATABASE_URL="postgres://user:pass@localhost:5432/wallets"
export CONTRACT_ADDRESS="0x1234567890123456789012345678901234567890"
export TRACK_INTERVAL_SECONDS=300

python wallet_tracker.py
```

## Database Schema

The script creates a `wallet_transactions` table with the following structure:

```sql
CREATE TABLE wallet_transactions (
    id SERIAL PRIMARY KEY,
    wallet_address VARCHAR(42) NOT NULL,
    hash VARCHAR(66) NOT NULL UNIQUE,
    block_number BIGINT,
    timestamp TIMESTAMP,
    contract_address VARCHAR(42),
    from_address VARCHAR(42),
    to_address VARCHAR(42),
    value NUMERIC,
    token_name VARCHAR(255),
    token_symbol VARCHAR(50),
    token_decimal INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Error Handling

The script handles various error scenarios:

### API Errors
- **Rate Limiting**: Automatic retry with exponential backoff
- **Invalid API Key**: Immediate termination with clear error message
- **No Transactions**: Graceful handling of empty results
- **Network Issues**: Retry mechanism for temporary failures

### Database Errors
- **Connection Failures**: Proper error reporting and retry logic
- **Connection Pooling**: Efficient connection management
- **Schema Validation**: Automatic table creation if needed

### Configuration Errors
- **Missing Variables**: Clear error messages for missing required variables
- **Invalid Formats**: Validation of API keys and database URLs
- **Connection Testing**: Database connectivity test at startup

## Logging

The script provides comprehensive logging:
- Console output for real-time monitoring
- File logging to `wallet_tracker.log`
- Different log levels (INFO, WARNING, ERROR, DEBUG)
- Request timing and performance metrics

## Production Deployment

For production use:

1. **Use PostgreSQL**: SQLite is for development/testing only
2. **Environment Variables**: Set all required environment variables
3. **Process Management**: Use systemd, supervisor, or similar
4. **Monitoring**: Monitor log files for errors
5. **Database Backups**: Regular database backups

### systemd Service Example

```ini
[Unit]
Description=Wallet Tracker Service
After=network.target

[Service]
Type=simple
User=wallet-tracker
WorkingDirectory=/opt/wallet-tracker
Environment=ETHERSCAN_API_KEY=your_key
Environment=DATABASE_URL=postgres://user:pass@localhost/db
ExecStart=/usr/bin/python3 /opt/wallet-tracker/wallet_tracker.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

## Troubleshooting

### Common Issues

1. **"Invalid API Key"**: Check your Etherscan API key is correct and active
2. **"Rate limit exceeded"**: The script will retry automatically; consider upgrading API plan
3. **"Database connection failed"**: Verify database URL and credentials
4. **"Missing environment variables"**: Ensure all required variables are set

### Debug Mode

Set logging level to DEBUG for detailed troubleshooting:
```python
logging.basicConfig(level=logging.DEBUG)
```

## License

This project is part of the Fizz ecosystem and follows the same licensing terms.