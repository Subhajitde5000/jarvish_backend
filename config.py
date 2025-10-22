from dotenv import load_dotenv
from os import getenv
import os

load_dotenv()

class weather:
    api_key = getenv('OPENWEATHER_API_KEY', 'YOUR_API_KEY_HERE')
    base_url = "http://api.openweathermap.org/data/2.5"
    geo_url = "http://api.openweathermap.org/geo/1.0"


# Memory Configuration
MEMORY_CONFIG = {
    "data_directory": os.path.join(os.path.dirname(__file__), 'data'),
    "session_timeout": 3600,  # 1 hour in seconds
    "max_session_entries": 1000,
    "auto_migrate_threshold": 100,  # Migrate to SQLite after N session entries
    "cache_expiry_weather": 1,  # hours
    "cache_expiry_news": 30,  # minutes
    "backup_interval": 24,  # hours
    "cleanup_interval": 7,  # days
    "data_retention_days": 365,  # Keep data for 1 year
}

# Database Configuration
DATABASE_CONFIG = {
    "sqlite_db_name": "jarvish_memory.db",
    "enable_wal_mode": True,  # Write-Ahead Logging for better performance
    "enable_foreign_keys": True,
    "connection_timeout": 20,  # seconds
    "max_connections": 10,
}

# API Configuration
API_CONFIG = {
    "default_user_id": "default_user",
    "enable_memory_apis": True,
    "enable_analytics": True,
    "enable_export": True,
    "max_search_results": 100,
    "max_export_records": 10000,
}

# Weather API Configuration
WEATHER_CONFIG = {
    "default_location": "kolkata",
    "cache_duration": 3600,  # 1 hour
}

# Application Configuration
APP_CONFIG = {
    "debug_mode": True,
    "enable_logging": True,
    "log_level": "INFO",
    "host": "127.0.0.1",
    "port": 5000,
}

# Feature Flags
FEATURES = {
    "memory_system": True,
    "emotion_tracking": True,
    "learning_patterns": True,
    "cache_system": True,
    "analytics": True,
    "user_profiles": True,
    "session_management": True,
    "data_export": True,
}


class gemini:
    pass