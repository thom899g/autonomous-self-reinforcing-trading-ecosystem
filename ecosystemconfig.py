"""
Centralized configuration management for the trading ecosystem.
Uses environment variables with Firebase as primary state store.
"""
import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from dotenv import load_dotenv
import firebase_admin
from firebase_admin import credentials, firestore

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


@dataclass
class FirebaseConfig:
    """Firebase configuration with validation"""
    project_id: str = os.getenv("FIREBASE_PROJECT_ID", "")
    private_key: str = os.getenv("FIREBASE_PRIVATE_KEY", "").replace("\\n", "\n")
    client_email: str = os.getenv("FIREBASE_CLIENT_EMAIL", "")
    
    def validate(self) -> bool:
        """Validate Firebase configuration"""
        if not all([self.project_id, self.private_key, self.client_email]):
            logger.error("Missing Firebase configuration parameters")
            return False
        return True


@dataclass
class ExchangeConfig:
    """Exchange API configuration with error handling"""
    name: str = os.getenv("EXCHANGE_NAME", "binance")
    api_key: str = os.getenv("EXCHANGE_API_KEY", "")
    api_secret: str = os.getenv("EXCHANGE_API_SECRET", "")
    testnet: bool = os.getenv("EXCHANGE_TESTNET", "False").lower() == "true"
    
    def is_valid(self) -> bool:
        """Check if exchange credentials are valid"""
        if not self.api_key or not self.api_secret:
            logger.warning(f"Invalid exchange credentials for {self.name}")
            return False
        return True


@dataclass
class RiskConfig:
    """Risk management configuration"""
    max_position_size: float = float(os.getenv("MAX_POSITION_SIZE", "0.1"))
    max_portfolio_risk: float = float(os.getenv("MAX_PORTFOLIO_RISK", "0.25"))
    stop_loss_pct: float = float(os.getenv("STOP_LOSS_PCT", "0.02"))
    take_profit_pct: float = float(os.getenv("TAKE_PROFIT_PCT", "0.04"))
    daily_loss_limit: float = float(os.getenv("DAILY_LOSS_LIMIT", "0.05"))
    
    def validate(self) -> bool:
        """Validate risk parameters"""
        if any(val <= 0 for val in [self.max_position_size, self.max_portfolio_risk, 
                                     self.stop_loss_pct, self.take_profit_pct]):
            logger.error("Risk parameters must be positive")
            return False
        return True


class ConfigManager:
    """
    Central configuration manager with Firebase integration.
    Implements singleton pattern for global access.
    """
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.firebase_config = FirebaseConfig()
            self.exchange_config = ExchangeConfig()
            self.risk_config = RiskConfig()
            self.firebase_client = None
            self._initialize_firebase()
            self._initialized = True
    
    def _initialize_firebase(self) -> None:
        """Initialize Firebase with error handling"""
        try:
            if not self.firebase_config.validate():
                raise ValueError("Invalid Firebase configuration")
            
            cred = credentials.Certificate({
                "project_id": self.firebase_config.project_id,
                "private_key": self.firebase_config.private_key,
                "client_email": self.firebase_config.client_email
            })
            
            firebase_admin.initialize_app(cred)
            self.firebase_client = firestore.client()
            logger.info("Firebase initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {str(e)}")
            self.firebase_client = None
    
    def get_firestore_collection(self, collection_name: str):
        """Get Firestore collection with validation"""
        if not self.firebase_client:
            logger.error("Firebase client not initialized")
            return None
        return self.firebase_client.collection(collection_name)
    
    def update_config_from_firebase(self) -> bool:
        """Update configuration from Firebase"""
        try:
            config_ref = self.get_firestore_collection("ecosystem_config")
            if not config_ref:
                return False
            
            docs = config_ref.stream()
            for doc in docs:
                config_data = doc.to_dict()
                # Update risk config from Firebase
                for key, value in config_data.items():
                    if hasattr(self.risk_config, key):
                        setattr(self.risk_config, key, float(value))
            
            logger.info("Configuration updated from Firebase")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update config from Firebase: {str(e)}")
            return False


# Global configuration instance
config = ConfigManager()