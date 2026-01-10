# Shopify PDF Exporter

A Python script that exports entire Shopify websites to PDF files using sitemap-based crawling. Each page is saved as a **single-page PDF** and automatically organized by content type (products, collections, pages, etc.).

## Features

- **Single-page PDFs**: Each page exported as a single PDF (no pagination) using full-page screenshots
- **Automatic organization**: PDFs organized into folders by type (products, collections, pages, etc.)
- **Sitemap-based crawling**: Uses Shopify's sitemap.xml for complete site coverage
- **Resume capability**: Skip already exported pages to resume interrupted exports
- **Progress tracking**: Real-time progress display with detailed statistics
- **Lazy content loading**: Automatically scrolls to load lazy-loaded content before export

## Requirements

- Python 3.7+
- Playwright
- Pillow (PIL)
- ReportLab
- httpx

## Setup

1. Clone this repository:
   ```bash
   git clone <your-repo-url>
   cd pdf-export
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

3. Configure the site URL in `export_site.py` (line 14):
   ```python
   SITE_URL = 'https://your-shopify-store.com'
   ```

## Usage

Run the export script:
```bash
python export_site.py
```

The script will:
1. Fetch all URLs from your Shopify sitemap
2. Display a summary of found URLs by category
3. Export pages in two phases:
   - Phase 1: Collections, pages, and other content
   - Phase 2: Product pages
4. Save PDFs to the `exported-pdfs` directory

## Output Structure

The script will create an `exported-pdfs` folder with the following structure:

```
exported-pdfs/
├── home/
│   └── index.pdf
├── products/
│   ├── product-1.pdf
│   ├── product-2.pdf
│   └── ...
├── collections/
│   ├── all.pdf
│   ├── collection-1.pdf
│   └── ...
├── pages/
│   ├── about.pdf
│   ├── contact.pdf
│   └── ...
└── other/
    └── ...
```

## Configuration

You can customize the script by editing `export_site.py`:

### Change output directory

Modify line 15:
```python
OUTPUT_DIR = Path('./exported-pdfs')  # Change to your preferred location
```

### Adjust timeouts

Increase the timeout for slow-loading pages (line 238 and 269):
```python
await page.goto(url, wait_until='networkidle', timeout=120000)  # Increase from 60000ms
```

### Modify viewport size

Change the browser viewport size (line 212):
```python
page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
```

### Filter URLs

Modify the `get_category()` function (line 18-32) to customize how URLs are categorized and organized.

## How It Works

1. **Sitemap Fetching**: The script fetches your Shopify sitemap.xml to discover all pages
2. **URL Categorization**: URLs are automatically categorized (home, products, collections, pages, other)
3. **Browser Automation**: Playwright launches a headless Chromium browser
4. **Page Processing**: For each page:
   - Removes fixed position elements (headers, sticky navs)
   - Removes viewport-based min-heights
   - Scrolls to trigger lazy-loaded content
   - Takes a full-page screenshot
   - Converts screenshot to PDF
5. **Organization**: PDFs are saved in categorized folders

## Performance Notes

- **Export time**: Depends on site size (typically 2-5 seconds per page)
- **Resume support**: Already exported pages are automatically skipped
- **Memory usage**: Moderate (one page in memory at a time)
- **Network usage**: Downloads full page content for each URL

## Troubleshooting

### "No module named 'playwright'"
Install all dependencies:
```bash
pip install -r requirements.txt
playwright install chromium
```

### Pages not loading correctly
Increase the timeout in the script (lines 238 and 269):
```python
await page.goto(url, wait_until='networkidle', timeout=120000)  # Increase from 60000ms
```

### Content is cut off or missing
The script automatically scrolls to load lazy content. If content is still missing, increase the sleep time (line 241 and 272):
```python
await asyncio.sleep(5)  # Increase from 2 seconds
```

### Sitemap not found
If your site doesn't have a sitemap, the script will fall back to just the homepage. You'll need to modify the script to manually specify URLs.

### PDFs are too large
The script uses full-page screenshots, which can create large files. To reduce size, you can:
- Reduce the viewport width (line 212)
- Compress images before PDF conversion
- Use a different PDF generation method

## License

MIT License - feel free to use and modify as needed.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
