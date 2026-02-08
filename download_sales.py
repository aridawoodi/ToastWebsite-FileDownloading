"""
Command-line interface for Toast report download automation.

Usage:
    # Single day
    python download_sales.py --date 20240101

    # Date range
    python download_sales.py --start 20240101 --end 20240131

    # Headless mode
    python download_sales.py --date 20240101 --headless
    
The script will prompt you to choose which report type to download.
"""

import argparse
from datetime import datetime
from toast_automation import run_automation


def validate_date(date_str: str) -> str:
    """Validate date format YYYYMMDD."""
    try:
        datetime.strptime(date_str, "%Y%m%d")
        return date_str
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"Invalid date format: {date_str}. Expected YYYYMMDD (e.g. 20240101)"
        )


def prompt_report_type() -> str:
    """Prompt user to choose report type."""
    print("\n" + "="*60)
    print("  Which report(s) do you want to download?")
    print("="*60)
    print("  [1] Sales Summary")
    print("  [2] Labor Summary")
    print("  [3] Both (Sales + Labor)")
    print("="*60)
    
    while True:
        try:
            choice = input("\nEnter your choice (1, 2, or 3): ").strip()
            if choice == "1":
                return "sales"
            elif choice == "2":
                return "labor"
            elif choice == "3":
                return "both"
            else:
                print("  [!] Invalid choice. Please enter 1, 2, or 3.")
        except (EOFError, KeyboardInterrupt):
            print("\n\n[!] Cancelled by user")
            exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Download Toast reports (Sales Summary and/or Labor Summary)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Download for a single day (Jan 1, 2024)
  python download_sales.py --date 20240101

  # Download for a date range (Jan 1-31, 2024)
  python download_sales.py --start 20240101 --end 20240131

  # Run in headless mode (no browser window)
  python download_sales.py --date 20240101 --headless
  
The script will ask which report type to download (Sales, Labor, or Both).
        """
    )

    # Date options - either single date OR date range
    parser.add_argument(
        "--date",
        type=validate_date,
        help="Single date to download (YYYYMMDD, e.g. 20240101)"
    )
    parser.add_argument(
        "--start",
        type=validate_date,
        help="Start date for range (YYYYMMDD, requires --end)"
    )
    parser.add_argument(
        "--end",
        type=validate_date,
        help="End date for range (YYYYMMDD, requires --start)"
    )

    # Other options
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode (no window)"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed technical logs (for debugging)"
    )

    args = parser.parse_args()

    # Validate: must have either --date OR (--start AND --end)
    has_date = args.date is not None
    has_range = args.start is not None or args.end is not None
    
    if not has_date and not has_range:
        parser.error("Must provide either --date or --start/--end")
    
    if has_date and has_range:
        parser.error("Cannot use --date with --start/--end")
    
    # Validate range arguments
    if args.start and not args.end:
        parser.error("--start requires --end")
    if args.end and not args.start:
        parser.error("--end requires --start")
    
    if args.start and args.end:
        if args.start > args.end:
            parser.error("--start must be before or equal to --end")

    # Prompt for report type
    report_type = prompt_report_type()

    # Run automation
    print("\n" + "="*60)
    report_names = {"sales": "Sales Summary", "labor": "Labor Summary", "both": "Sales + Labor"}
    print(f"  Toast {report_names[report_type]} - Automated Download")
    print("="*60)

    if args.date:
        date_obj = datetime.strptime(args.date, "%Y%m%d")
        friendly_date = date_obj.strftime("%b %d, %Y")
        print(f"\n>>> Downloading: {friendly_date}\n")
        run_automation(date=args.date, headless=args.headless, verbose=args.verbose, report_type=report_type)
    else:
        start_obj = datetime.strptime(args.start, "%Y%m%d")
        end_obj = datetime.strptime(args.end, "%Y%m%d")
        total_days = (end_obj - start_obj).days + 1
        print(f"\n>>> Downloading: {start_obj.strftime('%b %d')} - {end_obj.strftime('%b %d, %Y')} ({total_days} days)\n")
        run_automation(start_date=args.start, end_date=args.end, headless=args.headless, verbose=args.verbose, report_type=report_type)


if __name__ == "__main__":
    main()
