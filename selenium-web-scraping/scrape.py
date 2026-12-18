"""Search a firm directory with Selenium and download Excel reports."""
import argparse
import csv
import os
from pathlib import Path
import re
import tempfile
import time
from zipfile import BadZipFile

from openpyxl import load_workbook
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

ROOT = Path(__file__).resolve().parent


def read_firms(path):
    # You can paste your entire list of names into the CSV.
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "firm_name" not in reader.fieldnames:
            raise ValueError("The input CSV must have a firm_name column.")
        firms = [row["firm_name"].strip() for row in reader if row["firm_name"] and row["firm_name"].strip()]
    if not firms:
        raise ValueError("The input list is empty.")
    return firms


def create_driver(download_dir, show_browser):
    options = webdriver.ChromeOptions()
    prefs = {
        "download.default_directory": str(download_dir),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
    }
    options.add_experimental_option("prefs", prefs)
    if not show_browser:
        options.add_argument("--headless=new")
    return webdriver.Chrome(options=options)


def wait_for_download(download_dir, before, timeout):
    """Find a newly added complete workbook, allowing for browser download timing."""
    deadline = time.monotonic() + timeout
    previous = None
    while time.monotonic() < deadline:
        new = [p for p in download_dir.iterdir() if p not in before and p.is_file()]
        partial = [p for p in new if p.suffix.lower() in (".crdownload", ".tmp")]
        completed = [p for p in new if p.suffix.lower() == ".xlsx"]
        if len(completed) > 1:
            raise ValueError("More than one new Excel file was downloaded.")
        if len(completed) == 1 and not partial:
            candidate = completed[0]
            try:
                current = (candidate, candidate.stat().st_size)
            except FileNotFoundError:
                continue
            if current == previous and current[1] > 0:
                return candidate
            previous = current
        else:
            previous = None
        time.sleep(0.1)
    raise TimeoutException("No complete new Excel file appeared.")


def check_workbook(path):
    # Verify that the downloaded file can actually be opened as an Excel workbook.
    workbook = load_workbook(path, read_only=True)
    try:
        if not workbook.sheetnames:
            raise ValueError("The workbook has no sheets.")
    finally:
        workbook.close()


def scrape_firms(driver, all_firms, base_url, download_dir, output_dir, timeout):
    wait = WebDriverWait(driver, timeout, poll_frequency=0.2)
    for idx, firm_name in enumerate(all_firms, start=1):
        print(f"\n=== Processing {idx}/{len(all_firms)}: {firm_name} ===")
        row = dict(firm_name=firm_name, status="", file="", message="")
        stage = "search"
        try:
            # 1) Go to the list page
            driver.get(base_url)

            # 2) Wait for search box, input the firm name, and click "Search"
            search_box = wait.until(EC.element_to_be_clickable((By.NAME, "search")))
            search_box.clear()
            search_box.send_keys(firm_name)
            search_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//button[@class='btn_search']")))
            driver.execute_script("arguments[0].click();", search_button)

            # 3) Wait for the results, click on the firm link if it exists
            #    Use an exact match to avoid selecting a similarly named firm.
            result = wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "#results[data-state='ready'], #results[data-state='error']")))
            if result.get_attribute("data-state") == "error":
                raise ValueError("Search request failed.")
            firm_links = result.find_elements(By.LINK_TEXT, firm_name)
            if len(firm_links) != 1:
                row.update(status="not_found" if not firm_links else "ambiguous",
                           message="No unique exact firm-name match.")
                print(f"  [!] No unique clickable link for '{firm_name}'. Skipping.")
                yield row
                continue
            firm_link = wait.until(EC.element_to_be_clickable(firm_links[0]))
            firm_link.click()

            # 4) Click on the "Reports" tab (if it exists).
            stage = "reports"
            tab = wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "#report-tab, #no-reports")))
            if tab.get_attribute("id") == "no-reports":
                row.update(status="no_reports", message="Reports tab unavailable.")
                print(f"  [!] 'Reports' not available for '{firm_name}'. Skipping.")
                yield row
                continue
            tab_button = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Reports")))
            tab_button.click()

            # 5) Click on "Download Excel" if present
            stage = "download"
            panel = wait.until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "#reports[data-state='ready'], #reports[data-state='error']")))
            if panel.get_attribute("data-state") == "error":
                raise ValueError("Report request failed.")
            if panel.find_elements(By.ID, "no-download"):
                row.update(status="no_download", message="Excel export unavailable.")
                print(f"  [!] 'Download Excel' not available for '{firm_name}'. Skipping.")
                yield row
                continue
            excel_button = wait.until(EC.element_to_be_clickable((By.LINK_TEXT, "Download Excel")))
            before = set(download_dir.iterdir())
            excel_button.click()
            src_path = wait_for_download(download_dir, before, timeout)
            check_workbook(src_path)

            # 6) Rename or move the downloaded file
            #    The default filename might be "report.xlsx".
            #    Rename the file to incorporate the firm name.
            safe_firm_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", firm_name).strip(" .")[:100]
            safe_firm_name = safe_firm_name or "firm"
            new_filename = f"{idx:03d}_{safe_firm_name}_report.xlsx"
            dst_path = output_dir / new_filename
            os.replace(src_path, dst_path)
            row.update(status="downloaded", file=new_filename)
            print(f"  [*] Downloaded and renamed to: {dst_path}")

        except (TimeoutException, WebDriverException, ValueError, OSError, BadZipFile) as e:
            row.update(status=f"{stage}_failed", message=str(e).split("\n")[0] or type(e).__name__)
            print(f"  [!] Could not complete {stage} for '{firm_name}'. Error: {row['message']}")
            # Do not continue with an unfinished download, which could appear during the next firm.
            yield row
            if stage == "download":
                raise RuntimeError("Download interrupted; stopped to avoid assigning a late file to another firm.") from e
            continue
        yield row


def run(base_url, firms_path, output_dir, show_browser=False, timeout=10):
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    all_firms = read_firms(firms_path)
    # Use an absolute, isolated directory so downloads do not depend on the working directory
    # and generic filenames from previous runs cannot be mistaken for new downloads.
    with tempfile.TemporaryDirectory(prefix=".incoming-", dir=output_dir) as temp:
        download_dir = Path(temp)
        driver = create_driver(download_dir, show_browser)
        try:
            with (output_dir / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=["firm_name", "status", "file", "message"])
                writer.writeheader()
                for row in scrape_firms(driver, all_firms, base_url, download_dir, output_dir, timeout):
                    writer.writerow(row)
                    handle.flush()
        finally:
            print("\n[*] Finished. Closing browser.")
            driver.quit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--firms", type=Path, default=ROOT / "example" / "firm_names.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs")
    parser.add_argument("--base-url", help="Directory URL with the example page structure. Defaults to the local demo.")
    parser.add_argument("--show-browser", action="store_true")
    parser.add_argument("--timeout", type=float, default=10)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    if args.base_url:
        run(args.base_url, args.firms, args.output, args.show_browser, args.timeout)
    else:
        from demo_site import example_server
        with example_server() as base_url:
            run(base_url, args.firms, args.output, args.show_browser, args.timeout)


if __name__ == "__main__":
    main()
