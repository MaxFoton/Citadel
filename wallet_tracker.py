import os
import sys
import json
import time
import signal
import logging
import re
import requests
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from contextlib import contextmanager

# Check for available database libraries
try:
    import sqlite3
    SQLITE3_AVAILABLE = True
except ImportError:
    SQLITE3_AVAILABLE = False

try:
    import psycopg2
    import psycopg2.pool
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('wallet_tracker.log')
    ]
)
logger = logging.getLogger("wallet_tracker")


@dataclass
class RetryConfig:
    """Configuration for retry strategy with exponential backoff."""
    max_attempts: int = 3
    base_delay: float = 2.0
    max_delay: float = 10.0
    exponential_base: float = 2.0


class RetryStrategy:
    """Implements exponential backoff retry mechanism."""
    
    def __init__(self, config: RetryConfig):
        self.config = config
    
    def execute_with_retry(self, func, *args, **kwargs):
        """Execute function with retry logic."""
        last_exception = None
        
        for attempt in range(self.config.max_attempts):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                # Don't retry on certain errors
                if self._should_not_retry(e):
                    logger.error(f"Non-retryable error occurred: {str(e)}")
                    raise e
                
                if attempt < self.config.max_attempts - 1:
                    delay = self._calculate_delay(attempt)
                    logger.warning(f"Attempt {attempt + 1} failed: {str(e)}. Retrying in {delay:.2f}s...")
                    time.sleep(delay)
                else:
                    logger.error(f"All {self.config.max_attempts} attempts failed. Last error: {str(e)}")
                    raise last_exception
    
    def _should_not_retry(self, exception: Exception) -> bool:
        """Determine if exception should not be retried."""
        error_msg = str(exception).lower()
        
        # Don't retry on invalid API key
        if "invalid api key" in error_msg:
            return True
        
        # Don't retry on authentication errors
        if "unauthorized" in error_msg or "authentication" in error_msg:
            return True
        
        return False
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate exponential backoff delay."""
        delay = self.config.base_delay * (self.config.exponential_base ** attempt)
        return min(delay, self.config.max_delay)


class ConfigValidator:
    """Validates configuration and environment variables."""
    
    REQUIRED_ENV_VARS = [
        'ETHERSCAN_API_KEY',
        'DATABASE_URL'
    ]
    
    @classmethod
    def validate(cls) -> bool:
        """Validate all required configuration."""
        logger.info("Validating configuration...")
        
        # Check environment variables
        missing_vars = []
        for var in cls.REQUIRED_ENV_VARS:
            if not os.getenv(var):
                missing_vars.append(var)
        
        if missing_vars:
            logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
            return False
        
        # Validate API key format
        api_key = os.getenv('ETHERSCAN_API_KEY')
        if not cls._validate_api_key(api_key):
            logger.error("Invalid ETHERSCAN_API_KEY format")
            return False
        
        # Validate database URL
        db_url = os.getenv('DATABASE_URL')
        if not cls._validate_database_url(db_url):
            logger.error("Invalid DATABASE_URL format")
            return False
        
        # Test database connectivity
        if not cls._test_database_connection(db_url):
            logger.error("Database connection test failed")
            return False
        
        logger.info("Configuration validation passed")
        return True
    
    @staticmethod
    def _validate_api_key(api_key: str) -> bool:
        """Validate API key format."""
        if not api_key or len(api_key) < 10:
            return False
        return True
    
    @staticmethod
    def _validate_database_url(db_url: str) -> bool:
        """Validate database URL format."""
        if not db_url:
            return False
        
        if db_url.startswith('sqlite://'):
            path = db_url.replace('sqlite://', '')
            if path.startswith('./'):
                path = path[2:]
            return os.path.exists(path) or os.path.exists(os.path.dirname(path))
        
        elif db_url.startswith('postgres://'):
            pattern = r'postgres://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)'
            return re.match(pattern, db_url) is not None
        
        return False
    
    @staticmethod
    def _test_database_connection(db_url: str) -> bool:
        """Test database connectivity."""
        try:
            if db_url.startswith('sqlite://'):
                if not SQLITE3_AVAILABLE:
                    return False
                path = db_url.replace('sqlite://', '')
                if path.startswith('./'):
                    path = path[2:]
                conn = sqlite3.connect(path)
                conn.close()
                return True
            
            elif db_url.startswith('postgres://'):
                if not PSYCOPG2_AVAILABLE:
                    return False
                match = re.match(r'postgres://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)', db_url)
                if not match:
                    return False
                user, password, host, port, dbname = match.groups()
                conn = psycopg2.connect(
                    host=host,
                    port=port,
                    user=user,
                    password=password,
                    dbname=dbname,
                    connect_timeout=5
                )
                conn.close()
                return True
            
        except Exception as e:
            logger.error(f"Database connection test failed: {str(e)}")
            return False
        
        return False


class DatabaseHandler:
    """Handles database operations with connection pooling."""
    
    def __init__(self, db_url: str):
        self.db_url = db_url
        self.connection_pool = None
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Initialize connection pool based on database type."""
        if self.db_url.startswith('postgres://') and PSYCOPG2_AVAILABLE:
            self._init_postgres_pool()
        elif self.db_url.startswith('sqlite://') and SQLITE3_AVAILABLE:
            self._init_sqlite_pool()
        else:
            raise ValueError(f"Unsupported database type or missing dependencies for: {self.db_url}")
    
    def _init_postgres_pool(self):
        """Initialize PostgreSQL connection pool."""
        match = re.match(r'postgres://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)', self.db_url)
        if not match:
            raise ValueError("Invalid PostgreSQL URL format")
        user, password, host, port, dbname = match.groups()
        
        try:
            self.connection_pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=2,
                maxconn=10,
                host=host,
                port=port,
                user=user,
                password=password,
                dbname=dbname
            )
            logger.info("PostgreSQL connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize PostgreSQL pool: {str(e)}")
            raise
    
    def _init_sqlite_pool(self):
        """Initialize SQLite connection (no pooling needed)."""
        path = self.db_url.replace('sqlite://', '')
        if path.startswith('./'):
            path = path[2:]
        
        if not os.path.exists(path):
            logger.warning(f"SQLite database file does not exist: {path}")
        
        logger.info("SQLite connection initialized")
    
    @contextmanager
    def get_connection(self):
        """Get database connection from pool."""
        if self.db_url.startswith('postgres://'):
            conn = self.connection_pool.getconn()
            try:
                yield conn
            finally:
                self.connection_pool.putconn(conn)
        else:
            # SQLite doesn't use pooling
            path = self.db_url.replace('sqlite://', '')
            if path.startswith('./'):
                path = path[2:]
            conn = sqlite3.connect(path)
            try:
                yield conn
            finally:
                conn.close()
    
    @contextmanager
    def work_mem_context(self, work_mem: str = "256MB"):
        """Context manager for setting work_mem in PostgreSQL."""
        if self.db_url.startswith('postgres://'):
            with self.get_connection() as conn:
                cursor = conn.cursor()
                try:
                    cursor.execute(f"SET work_mem = '{work_mem}'")
                    yield conn
                finally:
                    cursor.execute("RESET work_mem")
        else:
            # SQLite doesn't have work_mem
            with self.get_connection() as conn:
                yield conn
    
    def close_pool(self):
        """Close connection pool."""
        if self.connection_pool:
            self.connection_pool.closeall()
            logger.info("Database connection pool closed")


class EtherscanAPI:
    """Handles Etherscan API requests with proper error handling and retries."""
    
    def __init__(self, api_key: str, retry_config: RetryConfig = None):
        self.api_key = api_key
        self.base_url = "https://api.etherscan.io/api"
        self.retry_strategy = RetryStrategy(retry_config or RetryConfig())
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WalletTracker/1.0'
        })
    
    def get_erc20_transactions(self, address: str, contract_address: str = None) -> Dict[str, Any]:
        """Get ERC20 token transactions for an address."""
        if not self._validate_address(address):
            raise ValueError(f"Invalid Ethereum address: {address}")
        
        params = {
            'module': 'account',
            'action': 'tokentx',
            'address': address,
            'sort': 'desc',
            'apikey': self.api_key
        }
        
        if contract_address:
            params['contractaddress'] = contract_address
        
        def _make_request():
            start_time = time.time()
            try:
                response = self.session.get(self.base_url, params=params, timeout=30)
                duration = time.time() - start_time
                
                logger.debug(f"Etherscan API request took {duration:.2f}s for address {address}")
                
                if response.status_code != 200:
                    raise Exception(f"HTTP {response.status_code}: {response.text}")
                
                data = response.json()
                
                # Handle Etherscan API response format
                if 'status' not in data:
                    raise Exception(f"Invalid API response format: {data}")
                
                status = data['status']
                message = data.get('message', '')
                result = data.get('result', [])
                
                if status == '1':
                    logger.debug(f"Successfully retrieved {len(result)} transactions for {address}")
                    return {
                        'status': 'success',
                        'transactions': result,
                        'count': len(result)
                    }
                elif status == '0':
                    # Handle different error cases
                    if message.lower() == 'no transactions found':
                        logger.info(f"No transactions found for address {address}")
                        return {
                            'status': 'success',
                            'transactions': [],
                            'count': 0,
                            'message': 'No transactions found'
                        }
                    elif 'max rate limit reached' in message.lower():
                        raise Exception(f"Rate limit exceeded: {message}")
                    elif 'invalid api key' in message.lower():
                        raise Exception(f"Invalid API Key: {message}")
                    else:
                        # Log the full response for debugging
                        logger.error(f"API returned error status 0: {message}")
                        logger.error(f"Full response: {data}")
                        raise Exception(f"API error: {message}")
                else:
                    logger.error(f"Unknown API status: {status}")
                    logger.error(f"Full response: {data}")
                    raise Exception(f"Unknown API status: {status}")
                    
            except requests.exceptions.RequestException as e:
                raise Exception(f"Request failed: {str(e)}")
            except json.JSONDecodeError as e:
                raise Exception(f"Invalid JSON response: {str(e)}")
        
        return self.retry_strategy.execute_with_retry(_make_request)
    
    @staticmethod
    def _validate_address(address: str) -> bool:
        """Validate Ethereum address format."""
        if not address:
            return False
        
        # Basic validation for Ethereum addresses
        if not address.startswith('0x'):
            return False
        
        # Remove '0x' and check if it's 40 hex characters
        hex_part = address[2:]
        if len(hex_part) != 40:
            return False
        
        try:
            int(hex_part, 16)
            return True
        except ValueError:
            return False


class WalletTracker:
    """Main wallet tracker class with improved error handling and graceful shutdown."""
    
    def __init__(self):
        self.running = False
        self.db_handler = None
        self.etherscan_api = None
        self.setup_signal_handlers()
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}. Initiating graceful shutdown...")
        self.running = False
    
    def initialize(self) -> bool:
        """Initialize the wallet tracker."""
        logger.info("Initializing Wallet Tracker...")
        
        # Validate configuration
        if not ConfigValidator.validate():
            return False
        
        # Initialize database handler
        try:
            db_url = os.getenv('DATABASE_URL')
            self.db_handler = DatabaseHandler(db_url)
        except Exception as e:
            logger.error(f"Failed to initialize database handler: {str(e)}")
            return False
        
        # Initialize Etherscan API
        try:
            api_key = os.getenv('ETHERSCAN_API_KEY')
            retry_config = RetryConfig(
                max_attempts=3,
                base_delay=2.0,
                max_delay=10.0
            )
            self.etherscan_api = EtherscanAPI(api_key, retry_config)
        except Exception as e:
            logger.error(f"Failed to initialize Etherscan API: {str(e)}")
            return False
        
        logger.info("Wallet Tracker initialized successfully")
        return True
    
    def track_wallet(self, address: str, contract_address: str = None) -> Dict[str, Any]:
        """Track a single wallet's ERC20 transactions."""
        try:
            logger.info(f"Tracking wallet: {address}")
            
            # Get transactions from Etherscan
            result = self.etherscan_api.get_erc20_transactions(address, contract_address)
            
            if result['status'] == 'success':
                # Store results in database
                self._store_transactions(address, result['transactions'])
                
                return {
                    'address': address,
                    'status': 'success',
                    'transaction_count': result['count'],
                    'message': result.get('message', 'Success')
                }
            else:
                return {
                    'address': address,
                    'status': 'error',
                    'message': result.get('message', 'Unknown error')
                }
                
        except Exception as e:
            logger.error(f"Failed to track wallet {address}: {str(e)}")
            return {
                'address': address,
                'status': 'error',
                'message': str(e)
            }
    
    def _store_transactions(self, address: str, transactions: List[Dict]):
        """Store transactions in database."""
        if not transactions:
            return
        
        try:
            with self.db_handler.get_connection() as conn:
                cursor = conn.cursor()
                
                # Create table if it doesn't exist
                self._ensure_transactions_table(cursor)
                
                # Insert transactions
                for tx in transactions:
                    self._insert_transaction(cursor, address, tx)
                
                conn.commit()
                logger.info(f"Stored {len(transactions)} transactions for {address}")
                
        except Exception as e:
            logger.error(f"Failed to store transactions: {str(e)}")
            raise
    
    def _ensure_transactions_table(self, cursor):
        """Ensure transactions table exists."""
        if self.db_handler.db_url.startswith('postgres://'):
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS wallet_transactions (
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
                )
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_wallet_address ON wallet_transactions(wallet_address)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hash ON wallet_transactions(hash)")
        else:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS wallet_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wallet_address TEXT NOT NULL,
                    hash TEXT NOT NULL UNIQUE,
                    block_number INTEGER,
                    timestamp TEXT,
                    contract_address TEXT,
                    from_address TEXT,
                    to_address TEXT,
                    value TEXT,
                    token_name TEXT,
                    token_symbol TEXT,
                    token_decimal INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_wallet_address ON wallet_transactions(wallet_address)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_hash ON wallet_transactions(hash)")
    
    def _insert_transaction(self, cursor, address: str, tx: Dict):
        """Insert a single transaction."""
        if self.db_handler.db_url.startswith('postgres://'):
            cursor.execute("""
                INSERT INTO wallet_transactions 
                (wallet_address, hash, block_number, timestamp, contract_address, 
                 from_address, to_address, value, token_name, token_symbol, token_decimal)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (hash) DO NOTHING
            """, (
                address,
                tx.get('hash'),
                tx.get('blockNumber'),
                tx.get('timeStamp'),
                tx.get('contractAddress'),
                tx.get('from'),
                tx.get('to'),
                tx.get('value'),
                tx.get('tokenName'),
                tx.get('tokenSymbol'),
                tx.get('tokenDecimal')
            ))
        else:
            cursor.execute("""
                INSERT OR IGNORE INTO wallet_transactions 
                (wallet_address, hash, block_number, timestamp, contract_address, 
                 from_address, to_address, value, token_name, token_symbol, token_decimal)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                address,
                tx.get('hash'),
                tx.get('blockNumber'),
                tx.get('timeStamp'),
                tx.get('contractAddress'),
                tx.get('from'),
                tx.get('to'),
                tx.get('value'),
                tx.get('tokenName'),
                tx.get('tokenSymbol'),
                tx.get('tokenDecimal')
            ))
    
    def run(self, addresses: List[str], contract_address: str = None):
        """Run the wallet tracker for multiple addresses."""
        if not self.initialize():
            logger.error("Failed to initialize Wallet Tracker")
            return False
        
        self.running = True
        logger.info(f"Starting to track {len(addresses)} wallets")
        
        try:
            while self.running:
                for address in addresses:
                    if not self.running:
                        break
                    
                    result = self.track_wallet(address, contract_address)
                    
                    if result['status'] == 'success':
                        logger.info(f"{address}: {result['transaction_count']} transactions")
                    else:
                        logger.error(f"{address}: {result['message']}")
                
                # Sleep between iterations (configurable)
                sleep_interval = int(os.getenv('TRACK_INTERVAL_SECONDS', '300'))  # Default 5 minutes
                logger.info(f"Sleeping for {sleep_interval} seconds...")
                
                # Sleep in smaller intervals to allow graceful shutdown
                for _ in range(sleep_interval):
                    if not self.running:
                        break
                    time.sleep(1)
        
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        except Exception as e:
            logger.error(f"Unexpected error: {str(e)}")
        finally:
            self.cleanup()
        
        return True
    
    def cleanup(self):
        """Cleanup resources."""
        logger.info("Cleaning up resources...")
        
        if self.db_handler:
            self.db_handler.close_pool()
        
        if self.etherscan_api and self.etherscan_api.session:
            self.etherscan_api.session.close()
        
        logger.info("Cleanup completed")


def get_wallet_addresses() -> List[str]:
    """Get wallet addresses from environment variables or config."""
    addresses = []
    
    # Method 1: From WALLET_ADDRESSES environment variable (comma-separated)
    if os.getenv('WALLET_ADDRESSES'):
        addresses = [addr.strip() for addr in os.getenv('WALLET_ADDRESSES').split(',') if addr.strip()]
    
    # Method 2: From WALLET_ADDRESS environment variable (single address)
    elif os.getenv('WALLET_ADDRESS'):
        addresses = [os.getenv('WALLET_ADDRESS').strip()]
    
    # Method 3: Fallback to example address if nothing configured
    else:
        logger.warning("No wallet addresses configured in environment variables. Using example address.")
        logger.warning("Set WALLET_ADDRESSES or WALLET_ADDRESS environment variable.")
        addresses = ["0xeDC4aD99708E82dF0fF33562f1aa69F34703932e"]  # Example from fizzup3.sh
    
    # Validate all addresses
    valid_addresses = []
    for addr in addresses:
        if EtherscanAPI._validate_address(addr):
            valid_addresses.append(addr)
        else:
            logger.error(f"Invalid wallet address format: {addr}")
    
    if not valid_addresses:
        logger.error("No valid wallet addresses found. Exiting.")
        sys.exit(1)
    
    logger.info(f"Tracking {len(valid_addresses)} wallet address(es): {valid_addresses}")
    return valid_addresses


def main():
    """Main entry point."""
    # Get wallet addresses from environment
    addresses = get_wallet_addresses()
    
    # Optional: specific contract address to track
    contract_address = os.getenv('CONTRACT_ADDRESS', None)
    
    tracker = WalletTracker()
    tracker.run(addresses, contract_address)


if __name__ == "__main__":
    main()