from bs4 import BeautifulSoup
import logfire

def parse_html(file_path:str) -> str:
    """
    parses HTML content using BeautifulSoup.
    """
    with logfire.span("HTML PARSING",filename=file_path):
        try:
            with open(file_path, 'r' , encoding='utf-8', errors='ignore') as f:
                content = f.read()

            soup = BeautifulSoup(content,"html.parser")

            #1 remove junks (Scripts , Styles , MetaData)
            for script in soup(["script","style","meta","noscript"]):
                script.decompose()
            #2. Extract Text
            text = soup.get_text(separator="\n")

        #3 clean Whitespaces (collapse mulitple newlines)

            lines = (line.strip() for line in text.splitlines())

            chunks = (
                phrase.strip()
                 for line in lines
                 for phrase in line.split(" ")
            )
                
        
            text_clean = "\n".join(chunk for chunk in chunks if chunk)

            return text_clean

        except Exception:
          logfire.exception("HTML parsing Failed")
          raise

