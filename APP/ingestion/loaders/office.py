from unstructured.partition.auto import partition
import logfire

# The partition() function processes a document and breaks it into different document elements.

# For example, suppose your document contains:
# Introduction to Python
# Python is a programming language.
# Features of Python
# Easy to learn
# Open source
# Object oriented

# The partition() function might return a list of objects conceptually like this:

# elements = [
#     Title("Introduction to Python"),
#     NarrativeText("Python is a programming language."),
#     Title("Features of Python"),
#     ListItem("Easy to learn"),
#     ListItem("Open source"),
#     ListItem("Object oriented")
# ]


def parse_office(file_path:str)-> str:
    """parse function for docx and ppt"""

    with logfire.span("Document Parsing",filename=file_path):
        try:
            element = partition(filename=file_path)
            full_text =  "\n".join([str(el) for el in element])


            if not full_text.strip():
                logfire.warning(f"Unstructured Return empty text for{file_path}")

            else:
                logfire.info(f"Successfully parse {len(full_text)} characters")

            return full_text


        except Exception as e:
            logfire.error(f"office parse failed for: {e}")
            raise e