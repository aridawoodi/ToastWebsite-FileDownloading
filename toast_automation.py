"""
Toast Sales Summary Download Automation
Uses Selenium to log in, navigate to Sales Summary, and download daily reports.
"""

import time
from pathlib import Path
import zipfile
import shutil
import pickle
import random
import os
import undetected_chromedriver as uc

# Suppress harmless OSError when Chrome.__del__ runs at GC time (WinError 6)
_original_chrome_del = uc.Chrome.__del__
def _quiet_chrome_del(self):
    try:
        _original_chrome_del(self)
    except OSError:
        pass
uc.Chrome.__del__ = _quiet_chrome_del

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from config import build_sales_summary_url


def _format_duration(seconds: float) -> str:
    """Format seconds as 'Xm Ys' or 'Xs' if under 60."""
    s = int(round(seconds))
    if s < 60:
        return f"{s}s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m}m {s}s"
    h, m = divmod(m, 60)
    return f"{h}h {m}m {s}s"


class ToastAutomation:
    """Handles Toast Web automation for downloading Sales Summary reports."""

    def __init__(self, download_dir: str = "downloads", headless: bool = False, verbose: bool = False):
        """
        Initialize the automation.
        
        Args:
            download_dir: Directory to save downloaded files (default: "downloads")
            headless: Run browser in headless mode (default: False for visibility)
            verbose: Show detailed technical logs (default: False for clean output)
        """
        self.download_dir = Path(download_dir).resolve()
        self.verbose = verbose
        self.download_dir.mkdir(exist_ok=True)
        self.headless = headless
        self.driver = None
        self.session_file = Path("toast_session.pkl")  # File to save cookies
    
    def _log(self, message: str):
        """Print message only if verbose mode is enabled."""
        if self.verbose:
            print(f"  {message}")

    # Sales Summary ZIP: keep only these CSVs in the extracted folder (case-insensitive match on name)
    SALES_SUMMARY_KEEP_CSVS = {
        "payments summary",
        "revenue summary",
        "sales category summary",
        "service daypart summary",
    }

    def _keep_only_sales_summary_csvs(self, extract_dir: Path) -> None:
        """Remove any CSV in extract_dir whose name is not in SALES_SUMMARY_KEEP_CSVS."""
        if not extract_dir.is_dir():
            return
        kept = 0
        removed = 0
        for f in extract_dir.glob("*.csv"):
            if f.stem.lower() in self.SALES_SUMMARY_KEEP_CSVS:
                kept += 1
            else:
                try:
                    f.unlink()
                    removed += 1
                    self._log(f"Removed: {f.name}")
                except Exception as e:
                    self._log(f"Could not remove {f.name}: {e}")
        if removed:
            self._log(f"Kept {kept} CSVs, removed {removed} other CSV(s).")

    def start_browser(self):
        """Start Chrome browser with Cloudflare bypass."""
        self._log("Starting browser with Cloudflare bypass...")
        
        # Use undetected-chromedriver to bypass Cloudflare
        chrome_options = uc.ChromeOptions()
        if self.headless:
            chrome_options.add_argument("--headless=new")
        
        # Set download directory
        prefs = {
            "download.default_directory": str(self.download_dir),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True
        }
        chrome_options.add_experimental_option("prefs", prefs)
        
        # Additional human-like options
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--start-maximized")
        
        # Initialize undetected Chrome driver (specify Chrome version 144)
        self.driver = uc.Chrome(options=chrome_options, version_main=144)
        
        # Set timeouts
        self.driver.set_page_load_timeout(180)
        self.driver.implicitly_wait(10)
        
        self._log("Browser started with Cloudflare bypass.")

    def close_browser(self):
        """Close the browser."""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
        self._log("Browser closed.")

    def save_session(self):
        """Save cookies to file for session persistence."""
        try:
            cookies = self.driver.get_cookies()
            with open(self.session_file, 'wb') as f:
                pickle.dump(cookies, f)
            self._log(f"Session saved to {self.session_file}")
        except Exception as e:
            self._log(f"Could not save session: {e}")

    def _is_logged_in(self) -> bool:
        """Return True if the current page shows we're logged into Toast (app context)."""
        try:
            url = self.driver.current_url or ""
            # Must be in the restaurant admin app, not login or marketing page
            if "/login" in url or "login" in url.lower().split("?")[0]:
                return False
            if "/restaurants/admin" not in url:
                return False
            # Page content: look for report/app indicators (not login form)
            page_text = self.driver.page_source
            if "Sales trends" in page_text or "Reports" in page_text or "Download report" in page_text:
                return True
            if "Log in" in page_text and "Sign in" in page_text and "Sales" not in page_text:
                return False
            # If we're on admin URL and not obviously on login, treat as logged in
            return "/restaurants/admin" in url
        except Exception:
            return False

    def load_session(self) -> bool:
        """Load cookies from file and validate on app page. Returns True if session is valid."""
        if not self.session_file.exists():
            return False

        try:
            # Navigate to Toast domain first (cookies need domain)
            self.driver.get("https://www.toasttab.com")
            time.sleep(2)

            with open(self.session_file, 'rb') as f:
                cookies = pickle.load(f)

            for cookie in cookies:
                try:
                    self.driver.add_cookie(cookie)
                except Exception:
                    pass  # Some cookies might not be valid (e.g. wrong domain/path)

            self._log("Loaded saved session")

            # Apply cookies by refreshing, then go to app (where "Reports" / "Sales" exist)
            self.driver.refresh()
            time.sleep(2)

            # Validate session on a post-login URL (sales summary or admin); homepage doesn't show "Reports"
            from datetime import datetime
            today = datetime.now().strftime("%Y%m%d")
            app_url = build_sales_summary_url(today)
            self.driver.get(app_url)
            WebDriverWait(self.driver, 15).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            time.sleep(2)

            if self._is_logged_in():
                print("Using saved session (already logged in)\n")
                return True
            self._log("Session expired or invalid - need to log in again")
            return False

        except Exception as e:
            self._log(f"Could not load session: {e}")
            return False

    def login(self, manual: bool = True, wait_seconds: int = 60):
        """
        Navigate to Toast login page or load saved session.
        
        Args:
            manual: If True, wait for user to log in manually.
                   If False, attempt to use saved session only.
            wait_seconds: How long to wait for manual login (default: 60 seconds)
        """
        # Try to load saved session first
        if self.load_session():
            print("[OK] Using saved session - no login needed!")
            return
        
        # If session not available or invalid, do manual login
        login_url = "https://www.toasttab.com/login"
        self._log(f"Navigating to login page: {login_url}")
        self.driver.get(login_url)

        if manual:
            print("\n" + "="*60)
            print(">>> Please log in to Toast in the browser window")
            print(f"    (Auto-detecting login, max wait: {wait_seconds}s)")
            print("="*60 + "\n")
            
            # Smart wait - check every 2 seconds if user is logged in
            logged_in = False
            elapsed = 0
            check_interval = 2  # Check every 2 seconds
            
            while elapsed < wait_seconds and not logged_in:
                time.sleep(check_interval)
                elapsed += check_interval
                
                # Check if user is logged in by looking for indicators
                try:
                    # Look for user name or common post-login elements
                    page_text = self.driver.page_source
                    
                    # Check for post-login app indicators (not a username)
                    if ('Reports' in page_text or
                        'Sales trends' in page_text or
                        '/restaurants/admin' in self.driver.current_url or
                        'logout' in page_text.lower()):
                        logged_in = True
                        print(f"✓ Login successful ({elapsed}s)\n")
                        break
                    else:
                        if elapsed % 10 == 0:  # Print progress every 10 seconds
                            print(f"  Waiting... ({wait_seconds - elapsed}s remaining)")
                except:
                    pass
            
            if not logged_in:
                print(f"  Timeout reached. Continuing anyway...\n")
            
            # Wait for page to fully load after login
            time.sleep(3)
            WebDriverWait(self.driver, 30).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            
            # Save the session for next time
            self.save_session()

    def download_sales_summary(self, date_yyyymmdd: str) -> Path:
        """
        Download Sales Summary for a specific date.
        
        Args:
            date_yyyymmdd: Date in YYYYMMDD format (e.g. "20240101" for Jan 1, 2024)
        
        Returns:
            Path to the downloaded file
        """
        # Build the URL with the date
        url = build_sales_summary_url(date_yyyymmdd)
        
        # Format date for display
        from datetime import datetime
        date_obj = datetime.strptime(date_yyyymmdd, "%Y%m%d")
        friendly_date = date_obj.strftime("%b %d, %Y")  # e.g., "Jan 01, 2024"
        
        self._log(f"URL: {url}")

        # Navigate to the report page
        self.driver.get(url)

        # Wait for the page to load and chart to appear
        self._log("Waiting for report to load...")
        wait = WebDriverWait(self.driver, 20)
        try:
            # Wait for "Sales trends" heading to appear (indicates data is loaded)
            wait.until(EC.presence_of_element_located((By.XPATH, "//*[contains(text(), 'Sales trends')]")))
            self._log("Report loaded.")
        except Exception as e:
            self._log(f"Warning: Could not detect 'Sales trends'. Proceeding anyway.")

        time.sleep(0.5)
        self.driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(0.3)

        # Click the Download button (downward arrow icon, top right)
        try:
            # Get initial file count in download directory (all files, not just zip)
            existing_files = set(self.download_dir.glob("*"))
            self._log(f"Existing files before download: {len(existing_files)}")
            
            # Wait for page JavaScript to be ready (smarter than fixed delay)
            self._log("Waiting for page to be interactive...")
            WebDriverWait(self.driver, 30).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            
            time.sleep(random.uniform(1, 1.5))
            
            # Scroll to top to ensure button is in view
            try:
                self.driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(0.5)
            except:
                pass
            
            # Find the download button using the data-testid attribute (most reliable!)
            download_button = None
            
            try:
                self._log("Looking for download button by data-testid...")
                # Wait until button is clickable, not just present
                download_button = WebDriverWait(self.driver, 20).until(  # Increased to 20s
                    EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[data-testid="download-report"]'))
                )
                # Scroll to button to ensure it's visible
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", download_button)
                time.sleep(0.3)
                self._log("Found download button by data-testid!")
            except Exception as e:
                self._log(f"Could not find button by data-testid: {e}")
                
                # Fallback: try aria-label
                try:
                    self._log("Trying fallback: aria-label='Download report'...")
                    download_button = WebDriverWait(self.driver, 15).until(
                        EC.element_to_be_clickable((By.XPATH, "//button[.//i[@aria-label='Download report']]"))
                    )
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", download_button)
                    time.sleep(0.3)
                    self._log("Found download button by aria-label!")
                except Exception as e2:
                    if self.verbose:
                        print(f"Fallback also failed: {e2}")

            if not download_button:
                # Take a screenshot for debugging
                screenshot_path = self.download_dir / f"error_no_button_{date_yyyymmdd}.png"
                self.driver.save_screenshot(str(screenshot_path))
                self._log(f"Screenshot saved to: {screenshot_path}")
                raise Exception(f"Could not find download button for {friendly_date}")

            # Click the button (with JavaScript backup)
            try:
                download_button.click()
            except:
                self.driver.execute_script("arguments[0].click();", download_button)
            self._log("Download button clicked.")
            
            # Wait for CSV button in popup (popup appears quickly after clicking download)
            self._log("Waiting for CSV download option...")
            csv_button = None
            max_modal_attempts = 3
            
            for modal_attempt in range(max_modal_attempts):
                try:
                    # Single wait for CSV button (popup is fast, no need for separate modal wait)
                    # Try exact text first, then partial match as fallback
                    try:
                        csv_button = WebDriverWait(self.driver, 8).until(
                            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Download CSV file')]"))
                        )
                        self._log("Found 'Download CSV file' button")
                    except:
                        # Fallback: any button with "CSV" in modal/dialog context
                        csv_button = WebDriverWait(self.driver, 3).until(
                            EC.element_to_be_clickable((By.XPATH, 
                                "//div[contains(@class, 'modal') or contains(@role, 'dialog')]//button[contains(., 'CSV')]"))
                        )
                        self._log("Found CSV button in modal")
                    
                    if csv_button:
                        # Click immediately (no need to scroll, popup is centered)
                        try:
                            csv_button.click()
                        except:
                            self.driver.execute_script("arguments[0].click();", csv_button)
                        
                        self._log(f"Clicked CSV download (attempt {modal_attempt + 1})")
                        time.sleep(0.3)
                        break
                    
                except Exception as e:
                    if modal_attempt < max_modal_attempts - 1:
                        self._log(f"Attempt {modal_attempt + 1} failed, retrying...")
                        time.sleep(0.5)
                    else:
                        self._log(f"Could not find CSV button after {max_modal_attempts} attempts: {e}")
                        raise

            # Wait for download to complete (check for new file)
            self._log("Waiting for CSV download to complete...")
            filename = f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:]}_sales_summary.csv"
            expected_path = self.download_dir / filename
            
            # Wait up to 60 seconds for ANY new file (not just .zip)
            self._log(f"Checking for new files in: {self.download_dir}")
            for i in range(60):
                time.sleep(1)
                
                # Check for any new files (zip, csv, xlsx, etc.)
                all_files = set(self.download_dir.glob("*"))
                new_files = all_files - existing_files
                
                # Filter out temporary files
                new_files = {f for f in new_files if not f.name.endswith(('.crdownload', '.tmp', '.part'))}
                
                if new_files:
                    downloaded_file = list(new_files)[0]
                    original_filename = downloaded_file.stem  # e.g. "SalesSummary_2024-01-01_2024-01-01"
                    self._log(f"Detected new file: {downloaded_file.name}")
                    
                    # Extract if it's a ZIP file
                    if downloaded_file.suffix.lower() == '.zip':
                        # Create extraction folder with original filename
                        extract_dir = self.download_dir / original_filename
                        self._log(f"Extracting ZIP to: {extract_dir}")
                        
                        try:
                            # Extract all files
                            with zipfile.ZipFile(downloaded_file, 'r') as zip_ref:
                                zip_ref.extractall(extract_dir)
                            
                            self._keep_only_sales_summary_csvs(extract_dir)
                            csv_count = len(list(extract_dir.glob("*.csv")))
                            self._log(f"Extracted {csv_count} CSV files (Payments, Revenue, Sales category, Service Daypart)")
                            
                            # Optionally keep the ZIP file (rename it to our standard name)
                            final_zip_path = self.download_dir / f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:]}_sales_summary.zip"
                            if downloaded_file != final_zip_path:
                                downloaded_file.rename(final_zip_path)
                            
                            return extract_dir
                        except Exception as e:
                            print(f"  [!] Failed to extract ZIP: {e}")
                            # Return the ZIP file path if extraction fails
                            return downloaded_file
                    else:
                        # Not a ZIP, just rename/keep the file
                        ext = downloaded_file.suffix.lower()
                        final_path = self.download_dir / f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:]}_sales_summary{ext}"
                        
                        if downloaded_file != final_path:
                            downloaded_file.rename(final_path)
                        
                        self._log(f"Downloaded: {final_path}")
                        return final_path
                
                if (i + 1) % 10 == 0:
                    self._log(f"Still waiting for download... ({i + 1}s)")
            
            # Last check: any files in our download dir?
            all_files = list(self.download_dir.glob("*"))
            print(f"Files in download directory: {[f.name for f in all_files]}")
            
            # Also check the default Downloads folder (Chrome might have ignored our prefs)
            import os
            default_downloads = Path(os.path.expanduser("~")) / "Downloads"
            if default_downloads.exists():
                print(f"\nChecking default Downloads folder: {default_downloads}")
                # Look for recent files (last 2 minutes)
                import time as time_module
                cutoff_time = time_module.time() - 120  # 2 minutes ago
                recent_files = [f for f in default_downloads.glob("*") 
                               if f.is_file() and f.stat().st_mtime > cutoff_time 
                               and not f.name.endswith(('.crdownload', '.tmp', '.part'))]
                
                if recent_files:
                    print(f"Found {len(recent_files)} recent file(s) in default Downloads:")
                    for f in recent_files:
                        print(f"  - {f.name}")
                    
                    # Move the most recent one to our download folder
                    latest = max(recent_files, key=lambda p: p.stat().st_mtime)
                    original_filename = latest.stem
                    temp_path = self.download_dir / latest.name
                    
                    print(f"Moving {latest.name} from default Downloads to our folder...")
                    shutil.move(str(latest), str(temp_path))
                    
                    # Extract if it's a ZIP
                    if temp_path.suffix.lower() == '.zip':
                        extract_dir = self.download_dir / original_filename
                        print(f"Extracting ZIP to: {extract_dir}")
                        
                        try:
                            with zipfile.ZipFile(temp_path, 'r') as zip_ref:
                                zip_ref.extractall(extract_dir)
                            
                            self._keep_only_sales_summary_csvs(extract_dir)
                            csv_count = len(list(extract_dir.glob("*.csv")))
                            print(f"[OK] Extracted {csv_count} CSV files to: {extract_dir}")
                            
                            # Rename ZIP to standard name
                            final_zip_path = self.download_dir / f"{date_yyyymmdd[:4]}-{date_yyyymmdd[4:6]}-{date_yyyymmdd[6:]}_sales_summary.zip"
                            if temp_path != final_zip_path:
                                temp_path.rename(final_zip_path)
                                print(f"[OK] Kept ZIP as: {final_zip_path}")
                            
                            return extract_dir
                        except Exception as e:
                            print(f"[ERROR] Failed to extract: {e}")
                            return temp_path
                    else:
                        print(f"[OK] Downloaded: {temp_path}")
                        return temp_path
            
            raise Exception("Download timeout (60s)")

        except Exception as e:
            self._log(f"Error details: {e}")
            raise

    def download_labor_summary(self, date_yyyymmdd: str) -> Path:
        """
        Download Labor Summary for a specific date.
        Uses date input fields and calendar picker, clicks Update, then downloads Excel.
        
        Args:
            date_yyyymmdd: Date in YYYYMMDD format (e.g. "20240101" for Jan 1, 2024)
        
        Returns:
            Path to the downloaded CSV file
        """
        from datetime import datetime
        from config import TOAST_LABOR_SUMMARY_BASE
        
        # Format date for display and input
        date_obj = datetime.strptime(date_yyyymmdd, "%Y%m%d")
        friendly_date = date_obj.strftime("%b %d, %Y")
        input_date = date_obj.strftime("%m-%d-%Y")  # mm-dd-yyyy format
        
        # Open Labor Summary URL
        self._log(f"Opening Labor Summary: {TOAST_LABOR_SUMMARY_BASE}")
        self.driver.get(TOAST_LABOR_SUMMARY_BASE)
        
        WebDriverWait(self.driver, 20).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        time.sleep(1)
        
        # Labor summary is under collapsed "Employee performance" - we must expand it, then click Labor summary
        step = "open Labor Summary view"
        # 1) Expand "Employee performance" (click to uncollapse the menu)
        try:
            emp_el = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.PARTIAL_LINK_TEXT, "Employee performance"))
            )
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", emp_el)
            time.sleep(0.5)
            try:
                emp_el.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", emp_el)
            time.sleep(1)
        except Exception:
            for xpath in [
                "//a[contains(., 'Employee performance')]",
                "//button[contains(., 'Employee performance')]",
                "//*[@role='button' and contains(., 'Employee performance')]",
                "//*[normalize-space(text())='Employee performance']",
            ]:
                try:
                    el = self.driver.find_element(By.XPATH, xpath)
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                    time.sleep(0.5)
                    try:
                        el.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", el)
                    time.sleep(2)
                    break
                except Exception:
                    continue
        
        # 2) Click "Labor summary" (now visible under expanded Employee performance)
        labor_clicked = False
        for xpath in [
            "//a[contains(., 'Labor summary')]",
            "//*[contains(text(), 'Labor summary') and (self::a or self::span or self::div)]",
            "//a[contains(@href, 'labor-summary')]",
        ]:
            try:
                labor_el = WebDriverWait(self.driver, 8).until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", labor_el)
                time.sleep(0.5)
                try:
                    labor_el.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", labor_el)
                labor_clicked = True
                break
            except Exception:
                continue
        
        if not labor_clicked:
            self.driver.execute_script("window.location.hash = 'labor-summary';")
        
        # 3) Wait for Labor Summary view to load (date inputs appear)
        WebDriverWait(self.driver, 15).until(
            EC.presence_of_element_located((By.NAME, "reportDateStart"))
        )
        time.sleep(1)
        
        step = "init"
        try:
            # Get initial file count
            existing_files = set(self.download_dir.glob("*"))
            self._log(f"Existing files before download: {len(existing_files)}")
            
            # Step: find date inputs (Labor-specific; confirms we're on Labor view)
            step = "find date inputs"
            start_date_input = WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.NAME, "reportDateStart"))
            )
            end_date_input = self.driver.find_element(By.NAME, "reportDateEnd")
            
            # Step: open the DATE dropdown only (the one that shows "Today" / "Custom Date"), not the Labor/View dropdown
            step = "select Custom Date"
            # 1) Click the date dropdown trigger (near date inputs; shows "Today" or "through" - not "Labor")
            date_trigger = None
            for trigger_xpath in [
                "//input[@name='reportDateStart']/parent::*/preceding-sibling::*[contains(., 'Today') or contains(., 'through')]",
                "//input[@name='reportDateStart']/preceding-sibling::*[contains(., 'Today') or contains(., 'through')]",
                "//*[contains(., 'Today') and contains(., 'through')]",
                "//*[normalize-space(.)='Today']",
                "//button[normalize-space(.)='Today']",
                "//*[contains(., 'Yesterday') and contains(., 'This Week')]/parent::*//*[contains(., 'Today')]",
                "//input[@name='reportDateStart']/ancestor::*[position()<=5]//button[contains(., 'Today')]",
                "//input[@name='reportDateStart']/ancestor::*[position()<=5]//*[contains(., 'through')]",
            ]:
                try:
                    date_trigger = self.driver.find_element(By.XPATH, trigger_xpath)
                    break
                except Exception:
                    continue
            if date_trigger:
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", date_trigger)
                time.sleep(0.3)
                try:
                    date_trigger.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", date_trigger)
                time.sleep(1)
            else:
                self._log("Could not find date dropdown trigger (Today); will try Custom Date option only.")
            # 2) Click "Custom Date" option in the open dropdown
            for xpath in [
                "//a[contains(., 'Custom Date')]",
                "//li[contains(., 'Custom Date')]//a",
                "//*[@role='option' and contains(., 'Custom Date')]",
                "//*[normalize-space(text())='Custom Date']",
                "//*[contains(text(), 'Custom Date')]",
            ]:
                try:
                    custom_date_el = self.driver.find_element(By.XPATH, xpath)
                    self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", custom_date_el)
                    time.sleep(0.3)
                    try:
                        custom_date_el.click()
                    except Exception:
                        self.driver.execute_script("arguments[0].click();", custom_date_el)
                    time.sleep(1)
                    break
                except Exception:
                    continue
            else:
                self._log("Could not find 'Custom Date' option; continuing with date fields.")
            
            # Re-find date inputs after Custom Date selection (DOM may have updated)
            time.sleep(0.5)
            start_date_input = self.driver.find_element(By.NAME, "reportDateStart")
            end_date_input = self.driver.find_element(By.NAME, "reportDateEnd")
            
            # Step: set dates — CLEAR first then set (avoid appending; start was staying 01-30, end became 01-30...01-10)
            step = "set dates"
            set_date_js = (
                "var e = arguments[0], v = arguments[1]; "
                "e.focus(); "
                "e.value = ''; "
                "e.setAttribute('value', ''); "
                "e.value = v; "
                "e.setAttribute('value', v); "
                "e.dispatchEvent(new Event('input', { bubbles: true })); "
                "e.dispatchEvent(new Event('change', { bubbles: true })); "
                "e.dispatchEvent(new Event('blur', { bubbles: true })); "
                "e.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true }));"
            )
            self._log(f"Setting date to: {input_date}")
            self._log(f"Entering start date: {input_date}")
            self.driver.execute_script(set_date_js, start_date_input, input_date)
            time.sleep(0.5)
            self._log(f"Entering end date: {input_date}")
            self.driver.execute_script(set_date_js, end_date_input, input_date)
            time.sleep(1)
            
            # Try typing: select-all then type so we REPLACE existing value (was appending before)
            try:
                start_date_input.click()
                start_date_input.send_keys(Keys.CONTROL + "a")
                start_date_input.send_keys(input_date)
                time.sleep(0.3)
                end_date_input.click()
                end_date_input.send_keys(Keys.CONTROL + "a")
                end_date_input.send_keys(input_date)
                time.sleep(0.5)
            except Exception:
                pass
            
            # Verify values before Update (read back from DOM)
            start_val = self.driver.execute_script("return arguments[0].value;", start_date_input) or ""
            end_val = self.driver.execute_script("return arguments[0].value;", end_date_input) or ""
            self._log(f"Before Update - start: {start_val!r}, end: {end_val!r}")
            if input_date not in start_val or input_date not in end_val:
                self._log(f"Date inputs may not have stuck (start={start_val!r}, end={end_val!r}); forcing again.")
                self.driver.execute_script(set_date_js, start_date_input, input_date)
                self.driver.execute_script(set_date_js, end_date_input, input_date)
                time.sleep(1)
            
            time.sleep(1)
            
            # Step: click Update button
            step = "click Update button"
            try:
                update_button = self.driver.find_element(By.ID, "update-btn")
            except Exception:
                update_button = self.driver.find_element(By.XPATH, "//button[contains(., 'Update')]")
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", update_button)
            time.sleep(0.3)
            self._log("Clicking Update button...")
            try:
                update_button.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", update_button)
            
            # Step: wait for refresh (report must reload with new date before we export)
            step = "wait for report refresh"
            WebDriverWait(self.driver, 30).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            time.sleep(1.5)
            self._log("Waiting for report to load with new date...")
            time.sleep(2)
            
            # Debug: read date inputs again after Update (see if page kept our date or reverted)
            start_date_input = self.driver.find_element(By.NAME, "reportDateStart")
            end_date_input = self.driver.find_element(By.NAME, "reportDateEnd")
            start_after = self.driver.execute_script("return arguments[0].value;", start_date_input) or ""
            end_after = self.driver.execute_script("return arguments[0].value;", end_date_input) or ""
            self._log(f"After Update - start: {start_after!r}, end: {end_after!r}")
            if input_date not in start_after or input_date not in end_after:
                self._log(f"Form reverted to different date. Expected {input_date!r}. Re-setting and clicking Update again.")
                self.driver.execute_script(set_date_js, start_date_input, input_date)
                self.driver.execute_script(set_date_js, end_date_input, input_date)
                time.sleep(1)
                try:
                    update_button = self.driver.find_element(By.ID, "update-btn")
                except Exception:
                    update_button = self.driver.find_element(By.XPATH, "//button[contains(., 'Update')]")
                update_button.click()
                time.sleep(5)
            
            self._log("Clicking Excel export...")
            
            # Step: find and click Excel export button (Payroll Export)
            step = "click Excel export button"
            excel_button = None
            selectors = [
                (By.XPATH, "//img[contains(@src, 'excel-icon')]/parent::*"),
                (By.XPATH, "//img[contains(@src, 'excel-icon')]"),
                (By.XPATH, "//a[.//img[contains(@src, 'excel')]]"),
                (By.XPATH, "//*[contains(., 'Payroll Export')]//img[contains(@src, 'excel')]/parent::*"),
                (By.XPATH, "//a[contains(@href, 'export') or contains(@title, 'Export')][.//img]"),
            ]
            for by, selector in selectors:
                try:
                    excel_button = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((by, selector))
                    )
                    if excel_button:
                        break
                except Exception:
                    continue
            if not excel_button:
                raise RuntimeError("Excel/Payroll Export button not found. Ensure you are on Labor Summary and the report has loaded.")
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", excel_button)
            time.sleep(0.5)
            try:
                excel_button.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", excel_button)
            
            self._log("Excel export button clicked")
            
            time.sleep(1.5)
            
            # Wait for CSV file to download (filename: PayrollExport_YYYY_MM_DD.csv)
            self._log("Waiting for CSV download to complete...")
            max_wait = 60
            for i in range(max_wait):
                time.sleep(1)
                
                # Check for new files
                current_files = set(self.download_dir.glob("*"))
                new_files = current_files - existing_files
                
                # Filter out partial downloads
                complete_files = [f for f in new_files 
                                 if f.is_file() and not f.name.endswith(('.crdownload', '.tmp', '.part'))]
                
                if complete_files:
                    downloaded_file = complete_files[0]
                    self._log(f"Detected new file: {downloaded_file.name}")
                    # Keep original name: PayrollExport_YYYY_MM_DD.csv
                    return downloaded_file
                
                if (i + 1) % 10 == 0:
                    self._log(f"Still waiting for download... ({i + 1}s)")
            
            # Check default Downloads folder as fallback
            default_downloads = Path(os.path.expanduser("~")) / "Downloads"
            if default_downloads.exists():
                self._log(f"Checking default Downloads folder: {default_downloads}")
                
                import time as time_module
                cutoff_time = time_module.time() - 120
                recent_files = [f for f in default_downloads.glob("PayrollExport_*.csv") 
                               if f.is_file() and f.stat().st_mtime > cutoff_time]
                
                if recent_files:
                    latest = max(recent_files, key=lambda p: p.stat().st_mtime)
                    final_path = self.download_dir / latest.name
                    self._log(f"Moving {latest.name} from default Downloads...")
                    shutil.move(str(latest), str(final_path))
                    print(f"[OK] Downloaded: {final_path}")
                    return final_path
            
            raise Exception("Download timeout (60s)")
            
        except Exception as e:
            self._log(f"Error details: {e}")
            err_msg = getattr(e, "msg", None) or str(e)
            raise RuntimeError(f"Labor download failed at step '{step}': {err_msg}") from e

    def download_multiple_days(self, start_date: str, end_date: str, report_type: str = "sales"):
        """
        Download reports for a range of dates (each day separately).
        
        Args:
            start_date: Start date in YYYYMMDD format
            end_date: End date in YYYYMMDD format (inclusive)
            report_type: "sales", "labor", or "both"
        """
        from datetime import datetime, timedelta

        # Parse dates
        start = datetime.strptime(start_date, "%Y%m%d")
        end = datetime.strptime(end_date, "%Y%m%d")
        total_days = (end - start).days + 1
        
        report_name = {"sales": "Sales Summary", "labor": "Labor Summary", "both": "Sales + Labor"}
        print(f"\n>>> Downloading {report_name.get(report_type, report_type)} for {total_days} day(s): {start.strftime('%b %d, %Y')} to {end.strftime('%b %d, %Y')}\n")

        current = start
        success_count = 0
        failed_dates = []
        day_num = 0
        time_sales = 0.0
        time_labor = 0.0

        while current <= end:
            day_num += 1
            date_str = current.strftime("%Y%m%d")
            friendly_date = current.strftime("%b %d, %Y")
            
            print(f"[{day_num}/{total_days}] {friendly_date}...", end=" ", flush=True)
            
            # Try up to 3 times per date
            max_retries = 3
            success = False
            
            for retry in range(max_retries):
                try:
                    if retry > 0:
                        print(f"\n  ↻ Retry {retry + 1}/{max_retries}...", end=" ", flush=True)
                        self.driver.refresh()
                        WebDriverWait(self.driver, 30).until(
                            lambda d: d.execute_script("return document.readyState") == "complete"
                        )
                        time.sleep(1.5)
                    
                    # Download based on report type
                    if report_type == "both":
                        t0 = time.perf_counter()
                        self.download_sales_summary(date_str)
                        time_sales += time.perf_counter() - t0
                        print("[Sales OK]", end=" ", flush=True)
                        time.sleep(2)
                        t0 = time.perf_counter()
                        self.download_labor_summary(date_str)
                        time_labor += time.perf_counter() - t0
                        print("[Labor OK]")
                    elif report_type == "labor":
                        t0 = time.perf_counter()
                        self.download_labor_summary(date_str)
                        time_labor += time.perf_counter() - t0
                        print("[OK]")
                    else:  # sales
                        t0 = time.perf_counter()
                        self.download_sales_summary(date_str)
                        time_sales += time.perf_counter() - t0
                        print("[OK]")
                    
                    success_count += 1
                    success = True
                    
                    if current < end:
                        time.sleep(random.uniform(1.5, 2.5))
                    break
                    
                except Exception as e:
                    if retry < max_retries - 1:
                        time.sleep(1.5)
                    else:
                        print(f"[FAILED] after {max_retries} attempts")
                        self._log(f"Error: {e}")
                        failed_dates.append((date_str, friendly_date))
            
            # Recovery attempt if all retries failed
            if not success:
                self._log("Attempting to recover for next date...")
                try:
                    self.driver.refresh()
                    WebDriverWait(self.driver, 30).until(
                        lambda d: d.execute_script("return document.readyState") == "complete"
                    )
                    time.sleep(2)
                except Exception as e:
                    self._log(f"Recovery failed: {e}")
                    pass

            current += timedelta(days=1)

        # Summary
        print("\n" + "="*60)
        print(f"[COMPLETE]")
        print(f"  Success: {success_count}/{total_days}")
        if report_type == "both":
            if time_sales > 0:
                print(f"  Sales Summary:  {_format_duration(time_sales)}")
            if time_labor > 0:
                print(f"  Labor Summary:  {_format_duration(time_labor)}")
            if time_sales > 0 or time_labor > 0:
                print(f"  Total:          {_format_duration(time_sales + time_labor)}")
        elif report_type == "sales" and time_sales > 0:
            print(f"  Duration:       {_format_duration(time_sales)}")
        elif report_type == "labor" and time_labor > 0:
            print(f"  Duration:       {_format_duration(time_labor)}")
        if failed_dates:
            print(f"  Failed:  {len(failed_dates)}/{total_days}")
            print(f"\n  Failed dates:")
            for date_str, friendly_date in failed_dates:
                print(f"    - {friendly_date}")
        print("="*60)


def run_automation(date: str | None = None, start_date: str | None = None, 
                   end_date: str | None = None, headless: bool = False, 
                   login_wait_seconds: int = 60, verbose: bool = False,
                   report_type: str = "sales"):
    """
    Main entry point for the automation.
    
    Args:
        date: Single date to download (YYYYMMDD)
        start_date: Start of date range (YYYYMMDD)
        end_date: End of date range (YYYYMMDD)
        headless: Run browser in headless mode
        login_wait_seconds: How long to wait for manual login (default: 60)
        verbose: Show detailed technical logs (default: False)
        report_type: "sales", "labor", or "both"
    """
    automation = ToastAutomation(headless=headless, verbose=verbose)
    
    try:
        automation.start_browser()
        automation.login(manual=True, wait_seconds=login_wait_seconds)

        if date:
            # Single date
            from datetime import datetime
            date_obj = datetime.strptime(date, "%Y%m%d")
            friendly_date = date_obj.strftime("%b %d, %Y")
            
            if report_type == "both":
                print(f">>> Downloading {friendly_date}...", end=" ", flush=True)
                t0 = time.perf_counter()
                automation.download_sales_summary(date)
                time_sales = time.perf_counter() - t0
                print("[Sales OK]", end=" ", flush=True)
                t0 = time.perf_counter()
                automation.download_labor_summary(date)
                time_labor = time.perf_counter() - t0
                print("[Labor OK]\n")
                print("="*60)
                print(f"  Sales Summary:  {_format_duration(time_sales)}")
                print(f"  Labor Summary:  {_format_duration(time_labor)}")
                print(f"  Total:          {_format_duration(time_sales + time_labor)}")
                print("="*60)
            elif report_type == "labor":
                print(f">>> Downloading {friendly_date}...", end=" ", flush=True)
                t0 = time.perf_counter()
                automation.download_labor_summary(date)
                print("[OK]\n")
                print("="*60)
                print(f"  Duration:       {_format_duration(time.perf_counter() - t0)}")
                print("="*60)
            else:  # sales
                print(f">>> Downloading {friendly_date}...", end=" ", flush=True)
                t0 = time.perf_counter()
                automation.download_sales_summary(date)
                print("[OK]\n")
                print("="*60)
                print(f"  Duration:       {_format_duration(time.perf_counter() - t0)}")
                print("="*60)
        elif start_date and end_date:
            # Date range
            automation.download_multiple_days(start_date, end_date, report_type=report_type)
        else:
            print("Error: Provide either 'date' or both 'start_date' and 'end_date'")
            return

    except KeyboardInterrupt:
        print("\n\n[!] Automation interrupted by user.")
    except Exception as e:
        err_msg = getattr(e, "msg", None) or str(e)
        err_type = type(e).__name__
        print(f"\n\n[ERROR] {err_type}: {err_msg}" if err_msg else f"\n\n[ERROR] {err_type}")
        if verbose:
            import traceback
            traceback.print_exc()
        elif not err_msg:
            import traceback
            print("Run with --verbose for full traceback.")
    finally:
        automation.close_browser()
        if verbose:
            print()


if __name__ == "__main__":
    # Example: Download for Jan 1, 2024
    run_automation(date="20240101")
