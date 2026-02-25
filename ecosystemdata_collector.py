"""
Real-time market data collector with multiple exchange support.
Implements failover and data validation.
"""
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import ccxt
from ccxt import NetworkError, ExchangeError
import requests
from .config import config

logger = logging.getLogger(__name__)


class MarketDataCollector:
    """
    Robust market data collector with:
    1. Multi-exchange support with failover
    2. Real-time and historical data
    3. Data validation and cleaning
    4. Firebase state persistence
    """
    
    def __init__(self, symbols: List[str] = None):
        self.symbols = symbols or ["BTC/USDT", "ETH/USDT", "SOL/USDT"]
        self.exchanges = self._initialize_exchanges()
        self.active_exchange = None
        self.data_cache = {}
        self.last_update = {}
        
    def _initialize_exchanges(self) -> Dict:
        """Initialize exchange connections with error handling"""
        exchanges = {}
        exchange_list = ["binance", "kraken", "coinbase"]
        
        for exchange_name in exchange_list:
            try:
                exchange_class = getattr(ccxt, exchange_name)
                exchange = exchange_class({
                    'apiKey': config.exchange_config.api_key if exchange_name == config.exchange_config.name else '',
                    'secret': config.exchange_config.api_secret if exchange_name == config.exchange_config.name else '',
                    'enableRateLimit': True,
                    'options': {
                        'defaultType': 'spot'
                    }
                })
                
                if config.exchange_config.testnet:
                    exchange.set_sandbox_mode(True)
                
                # Test connectivity
                exchange.fetch_status()
                exchanges[exchange_name] = exchange
                logger.info(f"Successfully connected to {exchange_name}")
                
            except Exception as e:
                logger.w