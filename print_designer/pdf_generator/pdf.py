import frappe
from frappe.utils.data import cint

from print_designer.pdf import measure_time
from print_designer.pdf_generator.browser import Browser
from print_designer.pdf_generator.generator import FrappePDFGenerator
from print_designer.pdf_generator.pdf_merge import PDFTransformer


def before_request():
	if frappe.request.path == "/api/method/frappe.utils.print_format.download_pdf" or frappe.request.path == "/printview":
		frappe.local.form_dict.pdf_generator = (
			frappe.request.args.get(
				"pdf_generator",
				frappe.get_cached_value("Print Format", frappe.request.args.get("format"), "pdf_generator"),
			)
			or "wkhtmltopdf"
		)
	# Initialize browser for chrome (CDP) mode only, puppeteer uses Playwright which manages its own browser
	if frappe.request.path == "/api/method/frappe.utils.print_format.download_pdf" and frappe.local.form_dict.pdf_generator == "chrome":
		# Initialize the browser
		FrappePDFGenerator()
		return


def after_request():
	if (
		frappe.request.path == "/api/method/frappe.utils.print_format.download_pdf"
		and FrappePDFGenerator._instance
	):
		# Not Heavy operation as if proccess is not available it returns
		if not FrappePDFGenerator().USE_PERSISTENT_CHROMIUM:
			FrappePDFGenerator()._close_browser()


@measure_time
def get_pdf(print_format, html, options, output, pdf_generator=None):
	if pdf_generator != "chrome":
		# Use the default pdf generator
		return

	# Use Playwright (Puppeteer-like) for better CSS rendering
	# Falls back to CDP chrome if Playwright fails
	return get_pdf_with_playwright(print_format, html, options, output)


def get_pdf_with_playwright(print_format, html, options, output):
	"""Generate PDF using Playwright (Puppeteer-like) for better CSS rendering"""
	try:
		from print_designer.pdf_generator.playwright_generator import get_playwright_generator

		frappe.logger().info(f"Generating PDF with Playwright for format: {print_format}")

		generator = get_playwright_generator()
		pdf_data = generator.generate_pdf(html, options)

		if output:
			with open(output, "wb") as f:
				f.write(pdf_data)
			return output

		return pdf_data

	except Exception as e:
		frappe.log_error(f"Playwright PDF generation failed for {print_format}: {e}")
		frappe.logger().error(f"Falling back to CDP chrome: {e}")
		# Fallback to CDP chrome
		generator = FrappePDFGenerator()
		browser = Browser(generator, print_format, html, options)
		transformer = PDFTransformer(browser)
		return transformer.transform_pdf(output=output)
