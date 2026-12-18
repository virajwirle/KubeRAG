import logfire


def text_parse(file_path:str)-> str:
    """Text Parser"""

    with logfire.span("Text Parse",filename = file_path):
        try:
            with open(file_path,'r',encoding='utf-8',errors="ignore") as f:
                return f.read()

        except Exception as e:
            logfire.error(f"Error While parsind text from this{file_path} file")
            raise

                
