import logfire
from pypdf import PdfReader

def parse_pdf(file_path:str)->str:
    """parse pdf and fallback use pyplumber if blank 
    page is there that contains image or tables"""

    with logfire.span("pdf parser",filename = file_path):
        try:
            reader = PdfReader(file_path)
            total_pages = len(reader.pages)
            logfire.info(f"PDF has total {total_pages} pages.")

            text_pages:list[str]=[]
            blank_pages:list[int] = []

            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if text.strip():
                    text_pages.append(text)
                else:
                    blank_pages.append(i+1)


            if blank_pages:
                with logfire.span(f"The PDF contains these blank pages {blank_pages} - Retrying with pdfPlumber"):
                    try:
                        import pdfplumber
                        with open(file_path) as pdf:
                            for page_num in blank_pages:
                                page = pdf.pages[page_num-1]
                                fallback_text = page.extraxct_text() or ""
                                if fallback_text.strip():
                                    text_pages.append(fallback_text)

                    except Exception as plumber_err:
                        logfire.error(f"PdfPlumber Failed:{plumber_err}")

            full_text = "\n".join(text_pages)

            if not full_text.strip():
                logfire.info(f"No Text is Extracted from {file_path}. File may be fully image-based.")

            else:
                logfire.info(f"Text is Exctracted Successfully with characters {len(file_path)} from {file_path}")

            return full_text


        except Exception as e:
            logfire.error(f"PDF Parse Failed for {file_path}: {e}")
            raise