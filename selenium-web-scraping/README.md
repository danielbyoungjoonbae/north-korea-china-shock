# Selenium Web Scraping

A Python workflow for searching a dynamically loaded firm directory, opening individual records, navigating to report tabs, and downloading Excel files with Selenium. The included website and firm records are fictional, so the example can be run independently of an external data provider.

## Run the example

Use Python 3.10 or newer and Google Chrome.

```sh
python3 -m pip install -r requirements.txt
python3 scrape.py
```

Selenium Manager locates a compatible ChromeDriver automatically. The first run may require an internet connection to obtain the driver. The demo itself uses a local HTTP server on the loopback interface and can be run offline once the browser, driver, and Python dependencies are available.

To follow the browser interactions on screen, run:

```sh
python3 scrape.py --show-browser
```

To browse the example directory yourself:

```sh
python3 demo_site.py
```

Open `http://127.0.0.1:8000/` and search for a fictional firm, for example Aster Tools. The search results and report tab are populated asynchronously.

## Workflow

1. Go to the list page.
2. Wait for the search box, input the firm name, and click **Search**.
3. Wait for the results and click on the firm link if it exists. Use an exact name match to distinguish similar firms.
4. Click on the **Reports** tab, if it exists.
5. Click **Download Excel** if present. Wait for a newly completed download and check that the workbook opens successfully.
6. Rename or move the downloaded file to incorporate the firm name.

The script uses browser download preferences, explicit waits, XPath and link-text locators, and a fresh incoming directory for each run. It records the outcome of each firm in a CSV manifest, skips unavailable records or exports, and closes the browser when finished.

## Example input and output

The example uses [firm_names.csv](example/firm_names.csv) for the search list and [records.json](example/records.json) for the fictional website data. The search list intentionally includes similar firm names and one name with an apostrophe.

| Firm | Expected outcome |
| --- | --- |
| Aster Tools | Excel file downloaded |
| Aster Tools East | Excel file downloaded |
| O'Neil Design | Excel file downloaded |
| Maple Studio | No matching firm |
| Juniper Works | Reports tab unavailable |
| Pine Workshop | Excel export unavailable |

Outputs are written under `outputs/`. Each successfully downloaded workbook contains three invented annual observations. The `manifest.csv` records the firm name, status, saved file, and any error or skip reason for the current run. Successful reruns replace their corresponding files. Choose a new output directory for independent runs with a different search list.

## Adapting the workflow

You can supply a different list of names, an output directory, and a URL for a compatible site.

```sh
python3 scrape.py --firms YOUR_FIRM_NAMES.csv --output YOUR_DOWNLOAD_DIRECTORY \
  --base-url YOUR_DIRECTORY_URL
```

The search box, search button, firm link, report tab, and export link locators correspond to the included example. Adjust the locators and readiness conditions to the markup and behavior of your chosen website. The workflow assumes the site provides Excel workbooks in XLSX format. Only use it with a website and data you have permission to access and download.

## Sources

- The example's firm names, records, and website are synthetic and bundled in this folder.
- [Selenium WebDriver documentation](https://www.selenium.dev/documentation/webdriver/)
- [Selenium explicit waits](https://www.selenium.dev/documentation/webdriver/waits/)
- [Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/)
- [Chrome-specific WebDriver functionality](https://www.selenium.dev/documentation/webdriver/browsers/chrome/)
