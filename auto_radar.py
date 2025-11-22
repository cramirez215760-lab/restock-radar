import asyncio
import time
from datetime import datetime
from runner import main

# Configuration
SCAN_INTERVAL_MINUTES = 10  # Run every 10 minutes
TOTAL_RUNTIME_HOURS = 24    # Run for 24 hours (set to None for infinite)

async def automated_radar():
    """
    Runs the radar scanner on a loop with delays between scans.
    """
    scan_count = 0
    start_time = time.time()
    
    print("🎯 Automated Restock Radar Starting...")
    print(f"📅 Scan interval: {SCAN_INTERVAL_MINUTES} minutes")
    if TOTAL_RUNTIME_HOURS:
        print(f"⏰ Total runtime: {TOTAL_RUNTIME_HOURS} hours")
    else:
        print(f"⏰ Running indefinitely (Ctrl+C to stop)")
    print("=" * 60)
    
    try:
        while True:
            scan_count += 1
            elapsed_hours = (time.time() - start_time) / 3600
            
            # Check if we should stop
            if TOTAL_RUNTIME_HOURS and elapsed_hours >= TOTAL_RUNTIME_HOURS:
                print(f"\n⏰ Runtime limit reached ({TOTAL_RUNTIME_HOURS} hours)")
                break
            
            # Run the scan
            print(f"\n🔄 Scan #{scan_count} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("-" * 60)
            
            try:
                await main()  # Run the radar
            except Exception as e:
                print(f"❌ Scan error: {e}")
                print("⚠️  Continuing to next scan...")
            
            # Wait before next scan
            print(f"\n💤 Waiting {SCAN_INTERVAL_MINUTES} minutes until next scan...")
            print(f"📊 Total scans completed: {scan_count}")
            print(f"⏱️  Total runtime: {elapsed_hours:.1f} hours")
            print("=" * 60)
            
            await asyncio.sleep(SCAN_INTERVAL_MINUTES * 60)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Radar stopped by user")
        print(f"📊 Total scans completed: {scan_count}")
        print(f"⏱️  Total runtime: {elapsed_hours:.1f} hours")

if __name__ == "__main__":
    asyncio.run(automated_radar())