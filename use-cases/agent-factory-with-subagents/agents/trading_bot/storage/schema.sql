-- Trade signals history
CREATE TABLE IF NOT EXISTS trade_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    direction TEXT NOT NULL,
    entry_price REAL NOT NULL,
    stop_loss REAL NOT NULL,
    take_profit_1 REAL NOT NULL,
    take_profit_2 REAL,
    take_profit_3 REAL,
    risk_reward_ratio REAL,
    score REAL,
    shortness_score REAL,
    confidence REAL,
    technical_summary TEXT,
    fundamental_summary TEXT,
    reasoning TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Price snapshots for tracking
CREATE TABLE IF NOT EXISTS price_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol TEXT NOT NULL,
    asset_type TEXT NOT NULL,
    price REAL NOT NULL,
    volume_24h REAL,
    market_cap REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User profiles with risk preferences
CREATE TABLE IF NOT EXISTS user_profiles (
    chat_id TEXT PRIMARY KEY,
    risk_tolerance INTEGER DEFAULT 5,
    watchlist_crypto TEXT DEFAULT 'BTC,ETH,SOL',
    watchlist_stocks TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_signals_symbol ON trade_signals(symbol);
CREATE INDEX IF NOT EXISTS idx_signals_created ON trade_signals(created_at);
CREATE INDEX IF NOT EXISTS idx_snapshots_symbol ON price_snapshots(symbol);
