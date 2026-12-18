# Selenium Web Scraping

A Python workflow for searching a dynamically loaded firm directory, opening individual records, navigating to report tabs, and downloading Excel files with Selenium. The included website is fictional and uses publicly documented North Korean factory names with synthetic report values and availability statuses, so the example can be run independently of an external data provider.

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

Open `http://127.0.0.1:8000/` and search for a factory name, for example 김책제철련합기업소. The search results and report tab are populated asynchronously.

## Workflow

1. Go to the list page.
2. Wait for the search box, input the firm name, and click **Search**.
3. Wait for the results and click on the firm link if it exists. Use an exact name match to distinguish similar firms.
4. Click on the **Reports** tab, if it exists.
5. Click **Download Excel** if present. Wait for a newly completed download and check that the workbook opens successfully.
6. Rename or move the downloaded file to incorporate the firm name.

The script uses browser download preferences, explicit waits, XPath and link-text locators, and a fresh incoming directory for each run. It records the outcome of each firm in a CSV manifest, skips unavailable records or exports, and closes the browser when finished.

## Example input and output

The example uses [firm_names.csv](example/firm_names.csv) for the search list and [records.json](example/records.json) for the synthetic website data. The search list showcases Korean-language search input, exact name matching and Unicode filenames, and includes one invented unmatched query.

| Firm | Expected outcome |
| --- | --- |
| 김책제철련합기업소 | Excel file downloaded |
| 순천세멘트련합기업소 | Excel file downloaded |
| 상원세멘트련합기업소 | Excel file downloaded |
| 예시 미등록 기업 (invented query) | No matching firm |
| 남흥청년화학련합기업소 | Reports tab unavailable |
| 봉화화학공장 | Excel export unavailable |

Outputs are written under `outputs/`. Each successfully downloaded workbook contains three invented annual observations. The `manifest.csv` records the firm name, status, saved file, and any error or skip reason for the current run. Successful reruns replace their corresponding files. Choose a new output directory for independent runs with a different search list.

## Adapting the workflow

You can supply a different list of names, an output directory, and a URL for a compatible site.

```sh
python3 scrape.py --firms YOUR_FIRM_NAMES.csv --output YOUR_DOWNLOAD_DIRECTORY \
  --base-url YOUR_DIRECTORY_URL
```

The search box, search button, firm link, report tab, and export link locators correspond to the included example. Adjust the locators and readiness conditions to the markup and behavior of your chosen website. The workflow assumes the site provides Excel workbooks in XLSX format. Only use it with a website and data you have permission to access and download.

## Sources

- Factory names are publicly documented by the South Korean Ministry of Unification in its North Korea Information Portal. See [Kim Chaek Iron and Steel Complex](https://nkinfo.unikorea.go.kr/nkp/search/search.do?query=%EA%B9%80%EC%B1%85%EC%A0%9C%EC%B2%A0%EC%97%B0%ED%95%A9%EA%B8%B0%EC%97%85%EC%86%8C), [the cement industry](https://nkinfo.unikorea.go.kr/nkp/pge/view.do?menuId=MENU_43), and [the chemical industry and factory listings](https://nkinfo.unikorea.go.kr/nkp/search/search.do?query=%EB%B4%89%ED%99%94%ED%99%94%ED%95%99%EA%B3%B5%EC%9E%A5).
- All example counts, report availability, and download availability are invented for demonstration and do not describe the actual factories.
- [Selenium WebDriver documentation](https://www.selenium.dev/documentation/webdriver/)
- [Selenium explicit waits](https://www.selenium.dev/documentation/webdriver/waits/)
- [Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/)
- [Chrome-specific WebDriver functionality](https://www.selenium.dev/documentation/webdriver/browsers/chrome/)
