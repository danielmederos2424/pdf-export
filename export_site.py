#!/usr/bin/env python3
import asyncio
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse, urljoin
from playwright.async_api import async_playwright
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import httpx

# Configuration
SITE_URL = 'https://www.farmacentral.mx'
OUTPUT_DIR = Path('./exported-pdfs')


def get_category(url):
    """Determine category from URL path"""
    path_parts = urlparse(url).path.strip('/').split('/')
    if not path_parts or not path_parts[0]:
        return 'home'

    first_part = path_parts[0]
    if first_part == 'products':
        return 'products'
    elif first_part == 'collections':
        return 'collections'
    elif first_part == 'pages':
        return 'pages'
    else:
        return 'other'


def sanitize_filename(url):
    """Convert URL to safe filename"""
    # Remove protocol and www
    cleaned = re.sub(r'^https?://', '', url)
    cleaned = re.sub(r'^www\.', '', cleaned)

    # Remove base domain
    site_base = re.sub(r'^https?://', '', SITE_URL)
    site_base = re.sub(r'^www\.', '', site_base)
    cleaned = cleaned.replace(site_base, '')

    # Sanitize to safe filename
    cleaned = re.sub(r'[^a-z0-9]', '_', cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip('_')

    return cleaned or 'index'


async def fetch_sitemap_urls():
    """Fetch all URLs from Shopify sitemap"""
    print('📍 Fetching sitemap...\n')

    all_urls = {'home': [], 'products': [], 'collections': [], 'pages': [], 'other': []}

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Fetch main sitemap index
        sitemap_url = f'{SITE_URL}/sitemap.xml'
        try:
            response = await client.get(sitemap_url)
            response.raise_for_status()

            # Parse sitemap index
            root = ET.fromstring(response.content)
            namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

            # Get all sitemap URLs from index
            sitemap_locs = root.findall('.//ns:loc', namespace)

            if not sitemap_locs:
                # Not a sitemap index, might be a single sitemap
                sitemap_locs = [sitemap_url]
            else:
                sitemap_locs = [loc.text for loc in sitemap_locs]

            # Fetch each sitemap
            for sitemap_loc in sitemap_locs:
                print(f'  Fetching: {sitemap_loc}')
                try:
                    if isinstance(sitemap_loc, str):
                        sitemap_response = await client.get(sitemap_loc)
                    else:
                        sitemap_response = response  # Use main response

                    sitemap_root = ET.fromstring(sitemap_response.content)
                    urls = sitemap_root.findall('.//ns:loc', namespace)

                    for url_elem in urls:
                        url = url_elem.text
                        category = get_category(url)
                        all_urls[category].append(url)

                    print(f'    Found {len(urls)} URLs')

                except Exception as e:
                    print(f'    Error: {e}')

        except Exception as e:
            print(f'  Error fetching sitemap: {e}')
            print(f'  Falling back to homepage only')
            all_urls['home'] = [SITE_URL]

    total = sum(len(urls) for urls in all_urls.values())
    print(f'\n📊 Sitemap Summary:')
    print(f'  Home: {len(all_urls["home"])}')
    print(f'  Products: {len(all_urls["products"])}')
    print(f'  Collections: {len(all_urls["collections"])}')
    print(f'  Pages: {len(all_urls["pages"])}')
    print(f'  Other: {len(all_urls["other"])}')
    print(f'  Total: {total} URLs\n')

    return all_urls


async def generate_pdf(page, url):
    """Generate single-page PDF for a URL using screenshot approach"""
    category = get_category(url)
    output_dir = OUTPUT_DIR / category
    output_dir.mkdir(parents=True, exist_ok=True)

    filename = sanitize_filename(url) + '.pdf'
    filepath = output_dir / filename
    screenshot_path = output_dir / (sanitize_filename(url) + '_temp.png')

    # Check if PDF already exists
    if filepath.exists():
        print(f"  ✓ Already exists, skipping: {filepath}")
        return filepath

    print(f"  Saving: {filepath}")

    # Hide fixed positioned elements
    await page.evaluate('''() => {
        document.querySelectorAll('*').forEach(el => {
            const style = window.getComputedStyle(el);
            if (style.position === 'fixed') {
                el.style.display = 'none';
            }
        });
    }''')

    # Remove min-height constraints
    await page.evaluate('''() => {
        document.querySelectorAll('*').forEach(el => {
            const style = window.getComputedStyle(el);
            if (style.minHeight && style.minHeight.includes('vh')) {
                el.style.minHeight = 'auto';
            }
        });
    }''')

    # Remove body/html margins and padding
    await page.evaluate('''() => {
        document.body.style.margin = '0';
        document.body.style.padding = '0';
        document.documentElement.style.margin = '0';
        document.documentElement.style.padding = '0';
    }''')

    # Scroll to load lazy content
    await page.evaluate('''async () => {
        for (let i = 0; i < 3; i++) {
            window.scrollTo(0, document.body.scrollHeight);
            await new Promise(r => setTimeout(r, 500));
        }
        window.scrollTo(0, 0);
    }''')

    # Wait longer for page to fully settle after all manipulations
    await asyncio.sleep(2)

    # Take full-page screenshot
    await page.screenshot(path=str(screenshot_path), full_page=True)
    print(f"  Screenshot captured")

    # Open screenshot and get dimensions
    img = Image.open(screenshot_path)
    img_width, img_height = img.size
    print(f"  Image size: {img_width}x{img_height}px")

    # Create PDF with exact image dimensions (no pagination possible)
    pdf = canvas.Canvas(str(filepath), pagesize=(img_width, img_height))
    pdf.drawImage(ImageReader(img), 0, 0, width=img_width, height=img_height)
    pdf.save()

    # Clean up screenshot
    screenshot_path.unlink()

    print(f"  ✓ PDF saved as single page")
    return filepath


async def export_site():
    """Main export function - using sitemap"""
    print('🚀 Starting PDF Export\n')
    print(f'Site: {SITE_URL}')
    print(f'Output: {OUTPUT_DIR}\n')

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Fetch all URLs from sitemap
    sitemap_urls = await fetch_sitemap_urls()

    # Track stats
    stats = {'home': 0, 'products': 0, 'collections': 0, 'pages': 0, 'other': 0}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})

        # Use screen media type
        await page.emulate_media(media='screen')

        # PHASE 1: Export non-product pages
        print('📋 PHASE 1: Exporting collections, pages, and other content...\n')

        for category in ['home', 'collections', 'pages', 'other']:
            urls = sitemap_urls[category]
            for url in urls:
                stats[category] += 1
                print(f'\n📄 [{category.upper()}] {url}')

                # Check if PDF already exists
                output_dir = OUTPUT_DIR / category
                output_dir.mkdir(parents=True, exist_ok=True)
                filename = sanitize_filename(url) + '.pdf'
                filepath = output_dir / filename

                if filepath.exists():
                    print(f'  ✓ Already exists, skipping')
                    continue

                try:
                    # Navigate and wait for network idle
                    await page.goto(url, wait_until='networkidle', timeout=60000)

                    # Wait for page to fully settle
                    await asyncio.sleep(2)

                    # Generate PDF
                    await generate_pdf(page, url)

                except Exception as error:
                    print(f"  ✗ Error: {error}")

        # PHASE 2: Export all products
        product_urls = sitemap_urls['products']
        print(f'\n\n📦 PHASE 2: Exporting {len(product_urls)} product pages...\n')

        for idx, product_url in enumerate(product_urls, 1):
            stats['products'] += 1
            print(f'\n📄 [PRODUCT {idx}/{len(product_urls)}] {product_url}')

            # Check if PDF already exists
            output_dir = OUTPUT_DIR / 'products'
            output_dir.mkdir(parents=True, exist_ok=True)
            filename = sanitize_filename(product_url) + '.pdf'
            filepath = output_dir / filename

            if filepath.exists():
                print(f'  ✓ Already exists, skipping')
                continue

            try:
                # Navigate and wait for network idle
                await page.goto(product_url, wait_until='networkidle', timeout=60000)

                # Wait for page to fully settle
                await asyncio.sleep(2)

                # Generate PDF
                await generate_pdf(page, product_url)

            except Exception as error:
                print(f"  ✗ Error: {error}")

        await browser.close()

    total = sum(stats.values())
    print(f'\n\n✅ Complete! {total} pages exported to {OUTPUT_DIR.resolve()}')
    print(f'\n📊 Export Summary:')
    print(f'  Home: {stats["home"]} page(s)')
    print(f'  Products: {stats["products"]} page(s)')
    print(f'  Collections: {stats["collections"]} page(s)')
    print(f'  Pages: {stats["pages"]} page(s)')
    print(f'  Other: {stats["other"]} page(s)')
    print(f'  Total: {total} page(s)')


if __name__ == '__main__':
    asyncio.run(export_site())
