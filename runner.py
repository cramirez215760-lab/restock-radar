import asyncio
import json
import sys
import os
from pathlib import Path
from datetime import datetime

# Add parent directory to path for utils
sys.path.insert(0, str(Path(__file__).parent))

from utils.log_failures import log_failure
from utils.sync_velocity_to_sheet import sync_velocity_to_sheet

# Import checkers
from walmart_checker import check_walmart
from target_checker import check_target
from bestbuy_checker import check_bestbuy

# ==================== CONFIG ====================

# Load configurations
SKU_LIST = json.load(open("sku_register.json", "r"))
STORE_LIST = json.load(open("stores.json", "r"))

# Sort SKUs by priority (highest first)
SKU_LIST.sort(key=lambda x: x.get("priority", 0), reverse=True)

VELOCITY_PATH = "restock_velocity.json"

# Map retailer names to checker functions
CHECKER_MAP = {
    "walmart": check_walmart,
    "target": check_target,
    "bestbuy": check_bestbuy
}

# ==================== VELOCITY TRACKER ====================

def update_velocity(item_id, product_name):
    """
    Track restock frequency. Returns True if this is a NEW restock
    (not already logged recently).
    """
    try:
        with open(VELOCITY_PATH, "r") as f:
            velocity = json.load(f)
    except FileNotFoundError:
        velocity = {}

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if item_id not in velocity:
        velocity[item_id] = {
            "product_name": product_name,
            "count": 1,
            "last_restocked": now
        }
        is_new = True
    else:
        # Check if this is a duplicate within last 5 minutes
        last_time = velocity[item_id].get("last_restocked", "")
        try:
            last_dt = datetime.strptime(last_time, "%Y-%m-%d %H:%M:%S")
            now_dt = datetime.strptime(now, "%Y-%m-%d %H:%M:%S")
            minutes_since = (now_dt - last_dt).total_seconds() / 60
            is_new = minutes_since > 5  # Only count if 5+ minutes since last
        except:
            is_new = True
        
        if is_new:
            velocity[item_id]["count"] += 1
            velocity[item_id]["last_restocked"] = now

    with open(VELOCITY_PATH, "w") as f:
        json.dump(velocity, f, indent=2)

    return is_new

# ==================== MAIN RUNNER ====================

async def main():
    """
    Main radar loop with RETAILER-AWARE matching:
    1. For each Store
    2. For each SKU that matches that store's retailer
    3. Call appropriate checker
    4. Checkers handle their own alerts internally
    5. After all checks complete, sync velocity to sheets
    """
    
    print("🎯 Starting Restock Radar...")
    print(f"📦 Monitoring {len(SKU_LIST)} SKUs across {len(STORE_LIST)} stores")
    
    tasks = []
    skipped_count = 0
    
    for store in STORE_LIST:
        store_id = store["store_id"]
        store_name = store["store_name"]
        retailer = store.get("retailer", "walmart").lower()
        
        # Get the appropriate checker function
        checker_func = CHECKER_MAP.get(retailer)
        
        if not checker_func:
            print(f"⚠️  Unknown retailer '{retailer}' for store {store_id}")
            continue
        
        # RETAILER-AWARE: Only check SKUs for this retailer
        for sku in SKU_LIST:
            item_id = sku["item_id"]
            product_name = sku["product_name"]
            tags = sku.get("tags", [])
            priority = sku.get("priority", 0)
            sku_retailer = sku.get("retailer", "").lower()
            
            # CRITICAL: Skip if SKU doesn't match store's retailer
            # If SKU has no retailer specified, allow it (backward compatibility)
            if sku_retailer and sku_retailer != retailer:
                skipped_count += 1
                continue
            
            # Create async task for this check
            # The checker will handle alerts internally if stock is found
            try:
                task = asyncio.create_task(
                    checker_func(store_id, item_id, product_name, tags)
                )
                tasks.append(task)
            except Exception as e:
                log_failure(store_id, item_id, product_name, f"Task creation failed: {str(e)}")
                print(f"❌ Failed to create task: {e}")
    
    # Wait for all checks to complete
    print(f"🔄 Running {len(tasks)} inventory checks...")
    if skipped_count > 0:
        print(f"⏭️  Skipped {skipped_count} retailer mismatches (working as designed)")
    
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Log any exceptions that occurred
    errors = [r for r in results if isinstance(r, Exception)]
    if errors:
        print(f"⚠️  {len(errors)} checks encountered errors")
        for err in errors[:5]:  # Show first 5
            print(f"   • {err}")
    
    successes = len(results) - len(errors)
    print(f"✅ Completed {successes}/{len(results)} checks successfully")
    
    # Sync velocity data to Google Sheets
    try:
        print("📊 Syncing velocity data to sheets...")
        sync_velocity_to_sheet()
        print("✅ Sheet sync complete")
    except Exception as e:
        print(f"⚠️  Sheet sync failed: {e}")
    
    print("🎯 Radar scan complete")

# ==================== ENTRY POINT ====================

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⏹️  Radar stopped by user")
    except Exception as e:
        print(f"❌ Fatal error: {e}")
        raise