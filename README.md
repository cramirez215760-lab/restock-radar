# 🎯 Restock Radar

**Multi-retailer inventory monitoring system with real-time Discord alerts for in-person pickup**

A Python-based automated monitoring system that tracks product availability across Target, Walmart, and Best Buy stores, sending instant Discord notifications when high-demand items come back in stock.

![Python](https://img.shields.io/badge/python-3.8+-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Status](https://img.shields.io/badge/status-active-success.svg)

---

## 🌟 Features

- **Multi-Retailer Support**: Monitor Target, Walmart, and Best Buy simultaneously
- **Real-Time Alerts**: Instant Discord notifications when products restock
- **Store-Specific Monitoring**: Only track stores you can actually visit for in-person pickup
- **Smart Rate Limiting**: Built-in delays and retry logic to prevent API blocking
- **Velocity Tracking**: Historical restock data with Google Sheets integration
- **Priority-Based Checking**: Check high-demand items more frequently
- **Automated Scheduling**: Time-based intervals (peak hours vs overnight)
- **Duplicate Prevention**: State tracking ensures no spam alerts
- **Comprehensive Logging**: CSV logs for analysis and debugging

---

## 🎮 Use Cases

Perfect for monitoring:
- 🎴 Trading card game restocks (Pokemon, One Piece TCG)
- 🎮 Gaming console availability (PS5, Xbox Series X)
- 🏀 Sports card releases (Topps, Panini)
- 📦 Limited edition collectibles
- 🎁 High-demand retail items

---

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- Discord webhook URL
- Retailer API keys (Target Redsky key for Target monitoring)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/restock-radar.git
cd restock-radar

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your credentials

# Configure products and stores
cp sku_register.example.json sku_register.json
cp stores.example.json stores.json
# Edit with your products and local stores

# Run a test scan
python runner.py

# Run continuous monitoring
python auto_radar.py
```

---

## ⚙️ Configuration

### Environment Variables (`.env`)

```bash
DISCORD_WEBHOOK=https://discord.com/api/webhooks/YOUR_WEBHOOK
DISCORD_ROLE_ID=your_role_id  # Optional
REDSKY_KEY=your_target_api_key  # For Target monitoring
```

### Products (`sku_register.json`)

```json
[
  {
    "item_id": "12345678",
    "product_name": "Product Name",
    "tags": ["category", "brand"],
    "priority": 10,
    "retailer": "target",
    "notes": "Optional description"
  }
]
```

**Fields:**
- `item_id`: Retailer-specific product ID (TCIN for Target, Item ID for Walmart, SKU for Best Buy)
- `product_name`: Display name for alerts
- `tags`: Keywords for filtering/organization
- `priority`: 1-10, higher = check more frequently
- `retailer`: `target`, `walmart`, or `bestbuy`
- `notes`: Optional metadata

### Stores (`stores.json`)

```json
[
  {
    "store_id": "1234",
    "store_name": "Store Location Name",
    "retailer": "target",
    "zip": "12345",
    "address": "123 Main St",
    "city": "Your City",
    "state": "ST"
  }
]
```

---

## 📊 How It Works

```
┌─────────────────┐
│  auto_radar.py  │  Scheduler (runs every X minutes)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    runner.py    │  Orchestrator (loads configs, creates tasks)
└────────┬────────┘
         │
         ├──────────────┬──────────────┬──────────────┐
         ▼              ▼              ▼              
┌─────────────┐  ┌──────────────┐  ┌──────────────┐
│   Target    │  │   Walmart    │  │  Best Buy    │
│  Checker    │  │   Checker    │  │   Checker    │
└─────┬───────┘  └──────┬───────┘  └──────┬───────┘
      │                 │                  │
      └─────────────────┴──────────────────┘
                        │
                        ▼
              ┌──────────────────┐
              │  In Stock?       │
              └─────────┬────────┘
                        │
                ┌───────┴───────┐
                │ Yes           │ No
                ▼               ▼
        ┌──────────────┐  ┌──────────┐
        │ Send Discord │  │   Log    │
        │    Alert     │  │  Result  │
        └──────────────┘  └──────────┘
```

---

## 📂 Project Structure

```
restock-radar/
├── README.md                    # This file
├── LICENSE                      # MIT License
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment template
├── .gitignore                   # Git exclusions
│
├── runner.py                    # Main orchestrator
├── auto_radar.py               # Continuous monitoring scheduler
├── retry_request.py            # HTTP retry helper
│
├── walmart_checker.py          # Walmart API integration
├── target_checker.py           # Target Redsky API integration
├── bestbuy_checker.py          # Best Buy API integration
│
├── sku_register.example.json  # Example product configuration
├── stores.example.json         # Example store configuration
│
└── utils/                      # Utility modules
    ├── log_failures.py        # Error logging
    └── sync_velocity_to_sheet.py  # Google Sheets integration
```

---

## 📜 License

MIT License - see [LICENSE](LICENSE) file for details

---

## ⚠️ Disclaimer

This project is for personal use and educational purposes only. Users are responsible for:
- Complying with retailer Terms of Service
- Respecting API rate limits
- Not reselling monitored products
- Using for legitimate in-person purchases only

---

**⭐ If this helped you catch a restock, consider starring the repo!**
