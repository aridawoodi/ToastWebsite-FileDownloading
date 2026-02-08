# Toast Report Downloader

This project is a small script that downloads Toast restaurant reports for you so you do not have to click through the website for each day. It can get Sales Summary reports, Labor Summary reports, or both, for a single date or a range of dates.

---

## Overview

The script controls a Chrome browser behind the scenes. It opens the Toast website, uses a saved login session if you have one, or waits for you to log in once in the browser. Then it goes to the right report page for each date you asked for, clicks the download button, and saves the files into a folder called `downloads` on your computer. You run one command and choose which type of report you want; the rest is automatic.

---

## Purpose

If you often need Sales Summary or Labor Summary reports from Toast for one day or many days, doing it by hand is slow. This tool lets you pick a date or a date range and the report type (Sales, Labor, or both), run the script, and get all the files in one go. It is meant for people who already use Toast and just want to pull reports faster.

---

## How It Works (Diagram)

A simple flow of what happens when you run the script:

```
  You
   |
   |  Run: python download_sales.py --date 20240101  (or --start / --end for a range)
   v
+------------------+
|  download_sales  |  Asks you: Which report? [1] Sales  [2] Labor  [3] Both
|  (this script)   |
+--------+---------+
         |
         v
+------------------+
|  Chrome opens    |  If you have a saved session -> uses it. Otherwise -> opens Toast login.
|  (browser)       |  You log in in the browser if needed.
+--------+---------+
         |
         v
+------------------+
|  For each date   |  Goes to Sales Summary and/or Labor Summary page, clicks "Download",
|  in your range   |  waits for the file, then moves to the next date.
+--------+---------+
         |
         v
+------------------+
|  downloads/      |  All report files (ZIP, CSV, etc.) are saved here.
|  folder          |
+------------------+
         |
         v
  Browser closes. You are done.
```

So in short: you run one command and choose 1, 2, or 3; the script opens the browser, handles login (or uses your saved session), downloads the reports for the date(s) you chose, and puts them in the `downloads` folder.

---

## What You Need to Run the Script

Before you start, make sure you have:

1. **Python 3**  
   The script is written in Python. You need Python 3 installed. To check, open a terminal (Command Prompt or PowerShell on Windows, Terminal on Mac) and type:
   ```text
   python --version
   ```
   You should see something like `Python 3.10.0` or higher. If you see an error, install Python from [python.org](https://www.python.org/downloads/).

2. **Google Chrome**  
   The script uses Chrome to open the Toast website. Chrome must be installed on your computer.

3. **A Toast account**  
   You need access to Toast restaurant admin (the same account you use to log in at [toasttab.com](https://www.toasttab.com)). The script does not store your password; it either uses a saved session from a previous run or opens the login page and waits for you to log in yourself.

4. **The project folder**  
   You need the project files (including `download_sales.py`, `toast_automation.py`, `config.py`, and `requirements.txt`) on your computer.

---

## Setup (First-Time)

Do this once to prepare your computer to run the script.

1. Open a terminal (Command Prompt or PowerShell on Windows).
2. Go to the project folder. For example, if the project is on your Desktop:
   ```text
   cd Desktop\ToastWebsite-FileDownloading
   ```
   Use the real path where your project lives.
3. Install the required Python packages:
   ```text
   pip install -r requirements.txt
   ```
   Wait until it finishes without errors.

After this, you can run the script whenever you need reports.

---

## Command and Flags

You always run the same program: `download_sales.py`. You tell it *which date or range* and *how* to run using flags.

**Basic command:**
```text
python download_sales.py [options]
```

**Date (you must use one of these):**

| Flag        | Meaning                                      | Example                          |
|------------|-----------------------------------------------|----------------------------------|
| `--date`   | One single day (format YYYYMMDD)             | `--date 20240101`                |
| `--start`  | First day of a range (use with `--end`)      | `--start 20240101 --end 20240131`|
| `--end`    | Last day of a range (use with `--start`)     | same as above                    |

Dates must be in **YYYYMMDD** form. For example: `20240101` is 1 January 2024, `20241225` is 25 December 2024.

**Other flags (optional):**

| Flag         | Meaning                                                                 |
|-------------|-------------------------------------------------------------------------|
| `--headless`| Run Chrome in the background (no visible window). Slower and harder to debug; use only if you are comfortable with that. |
| `--verbose` | Print extra technical messages. Use this if something goes wrong and you need more detail. |

**Examples:**

- One day (1 Jan 2024):
  ```text
  python download_sales.py --date 20240101
  ```
- A range (all of January 2024):
  ```text
  python download_sales.py --start 20240101 --end 20240131
  ```
- One day, with extra messages for debugging:
  ```text
  python download_sales.py --date 20240101 --verbose
  ```

After you run the command, the script will ask you to choose the report type: **1** for Sales Summary, **2** for Labor Summary, **3** for both. Type the number and press Enter.

---

## Step-by-Step: Follow Along

Use these steps when you want to download reports.

1. Open a terminal and go to the project folder (see **Setup** above for the `cd` command).
2. Run the script with the date or range you need, for example:
   ```text
   python download_sales.py --date 20240201
   ```
   or for a range:
   ```text
   python download_sales.py --start 20240201 --end 20240207
   ```
3. When you see the menu, type **1**, **2**, or **3** and press Enter:
   - **1** = Sales Summary only  
   - **2** = Labor Summary only  
   - **3** = Both
4. A Chrome window will open.  
   - If it goes straight to Toast and you are already logged in, the script will continue on its own.  
   - If you see the Toast login page, log in as you normally do. The script waits for you to finish.
5. The script will then visit the report page for each date and trigger the download. You will see short messages like "Downloading ... [OK]" for each day.
6. When it is done, the browser will close. Your files are in the **downloads** folder inside the project.

If anything fails, run the same command again with `--verbose` at the end and read the messages; that often helps to understand what went wrong.

---

## Where the Files Go

All downloaded reports are saved in the **downloads** folder in your project directory. For example:

- **Sales Summary:** You may get a ZIP file and/or a folder with CSV files (e.g. payments summary, revenue summary). File names include the date.
- **Labor Summary:** You get CSV files, often named like `PayrollExport_YYYY_MM_DD.csv`.

If you do not see the files in the project’s `downloads` folder, check your user **Downloads** folder; sometimes the browser saves there first and the script may have moved them. Using `--verbose` can show where it looked for files.

---

## Troubleshooting

- **Script says "Must provide either --date or --start/--end"**  
  You did not give a date. Add `--date YYYYMMDD` or both `--start YYYYMMDD` and `--end YYYYMMDD`.

- **Script says "--start requires --end" (or the opposite)**  
  When using a range, you must provide both `--start` and `--end`.

- **Download never finishes or something fails**  
  Run again with `--verbose` and read the output. Make sure you completed login in the browser when the script opened it. Ensure you have a stable internet connection and that Toast is not showing a maintenance or error page.

- **"Could not find download button" or similar**  
  Toast’s website may have changed, or the page did not load in time. Try again; if it keeps failing, run with `--verbose` and use the extra messages to see where it stopped.

---

## Summary

You need Python 3, Chrome, and a Toast account. Install dependencies with `pip install -r requirements.txt`, then run `python download_sales.py --date YYYYMMDD` (or use `--start` and `--end` for a range). Choose 1 (Sales), 2 (Labor), or 3 (both), log in in the browser if asked, and find your reports in the **downloads** folder when the script finishes.
