"""
Toast report URLs and config.
Sales Summary uses URL parameters; Labor Summary uses the same base URL.
"""

# Sales Summary base URL
TOAST_SALES_SUMMARY_BASE = (
    "https://www.toasttab.com/restaurants/admin/reports/sales/sales-summary"
)

# Labor Summary base URL (no date params in URL)
TOAST_LABOR_SUMMARY_BASE = (
    "https://www.toasttab.com/restaurants/admin/reports/home#labor-summary"
)

# Location ID from your URL (URL-encoded). Keep as-is for your account.
TOAST_LOCATIONS_PARAM = "jRYbEkGiQq%2BxFLNpZrMDXA%3D%3D"

def build_sales_summary_url(start_date_yyyymmdd: str, end_date_yyyymmdd: str | None = None) -> str:
    """
    Build Sales Summary URL for a given date (or range).
    Dates must be YYYYMMDD, e.g. '20240101' for Jan 1, 2024.
    
    Example: build_sales_summary_url("20240101") 
    → ...?startDate=20240101&endDate=20240101&locations=...
    """
    end = end_date_yyyymmdd or start_date_yyyymmdd
    return (
        f"{TOAST_SALES_SUMMARY_BASE}"
        f"?startDate={start_date_yyyymmdd}"
        f"&endDate={end}"
        f"&locations={TOAST_LOCATIONS_PARAM}"
    )


# Example: Jan 1, 2024 (test day)
EXAMPLE_URL_2024_01_01 = build_sales_summary_url("20240101")
# Your example: Jan 30, 2026
EXAMPLE_URL_TODAY = build_sales_summary_url("20260130")
