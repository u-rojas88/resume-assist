from typing import Tuple


def render_pdf(html: str) -> Tuple[bytes, str]:
    try:
        from weasyprint import HTML
    except Exception:
        # Fallback placeholder if WeasyPrint not available
        return b"%PDF-1.4 placeholder", "application/pdf"
    pdf_bytes = HTML(string=html).write_pdf()
    return pdf_bytes, "application/pdf"
