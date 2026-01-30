"""
Playwright-based PDF generator for Print Designer.
Uses Playwright (Puppeteer-like) for better CSS rendering compared to raw CDP.
"""
import frappe
from playwright.sync_api import sync_playwright


class PlaywrightPDFGenerator:
    """Playwright PDF generator - uses Playwright's bundled Chromium"""

    def generate_pdf(self, html, options=None):
        """Generate PDF using Playwright"""
        if options is None:
            options = {}

        with sync_playwright() as p:
            # Use Playwright's bundled Chromium (not the headless_shell from print_designer)
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ]
            )

            try:
                page = browser.new_page()

                # Get base URL for resolving relative paths
                base_url = frappe.utils.get_url()

                # Set cookies for authenticated resources
                if frappe.session and frappe.session.sid:
                    domain = frappe.utils.get_host_name().split(":", 1)[0]
                    page.context.add_cookies([{
                        "name": "sid",
                        "value": frappe.session.sid,
                        "domain": domain,
                        "path": "/",
                    }])

                # Inject base tag for relative URLs if not present
                if "<base" not in html.lower():
                    html = html.replace("<head>", f'<head><base href="{base_url}/">', 1)
                    if "<head>" not in html.lower():
                        html = f'<base href="{base_url}/">' + html

                # Set content and wait for network idle
                page.set_content(html, wait_until="networkidle")

                # Emulate print media for @media print styles
                page.emulate_media(media="print")

                # Hide print toolbar elements that shouldn't appear in PDF
                page.evaluate("""
                    () => {
                        // Hide print toolbar
                        const toolbar = document.querySelector('.print-toolbar');
                        if (toolbar) toolbar.style.display = 'none';

                        // Hide any elements with print-hide class
                        document.querySelectorAll('.print-hide, .no-print').forEach(el => {
                            el.style.display = 'none';
                        });

                        // Hide page-break elements that might show
                        document.querySelectorAll('.page-break').forEach(el => {
                            el.style.visibility = 'hidden';
                        });
                    }
                """)

                # Map options to Playwright format
                pdf_options = self._map_options(options)

                # Generate PDF
                pdf_data = page.pdf(**pdf_options)

                page.close()
                return pdf_data

            finally:
                browser.close()
    
    def _map_options(self, options):
        """Map Frappe/print_designer options to Playwright options"""
        playwright_opts = {
            "print_background": True,
            "scale": 1,
        }

        # Handle print_designer's options format (paperWidth/paperHeight in inches)
        if options.get("paperWidth") and options.get("paperHeight"):
            playwright_opts["width"] = f"{options['paperWidth']}in"
            playwright_opts["height"] = f"{options['paperHeight']}in"
        else:
            # Fallback to page-size
            page_size = options.get("page-size", "A4")
            if page_size and page_size != "Custom":
                playwright_opts["format"] = page_size

        # Orientation
        if options.get("orientation") == "Landscape":
            playwright_opts["landscape"] = True

        # Margins - print_designer uses marginTop/marginBottom etc in inches
        margin = {}
        if options.get("marginTop") is not None:
            margin["top"] = f"{options['marginTop']}in"
        elif options.get("margin-top"):
            margin["top"] = options["margin-top"]

        if options.get("marginBottom") is not None:
            margin["bottom"] = f"{options['marginBottom']}in"
        elif options.get("margin-bottom"):
            margin["bottom"] = options["margin-bottom"]

        if options.get("marginLeft") is not None:
            margin["left"] = f"{options['marginLeft']}in"
        elif options.get("margin-left"):
            margin["left"] = options["margin-left"]

        if options.get("marginRight") is not None:
            margin["right"] = f"{options['marginRight']}in"
        elif options.get("margin-right"):
            margin["right"] = options["margin-right"]

        if margin:
            playwright_opts["margin"] = margin

        return playwright_opts


def get_playwright_generator():
    """Get Playwright generator instance"""
    return PlaywrightPDFGenerator()

