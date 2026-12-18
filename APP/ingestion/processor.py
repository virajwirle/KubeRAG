import os
import sys
import uuid
import json
import time
import logfire

from APP.config import Settings

# Configure Logfire before importing application modules
logfire.configure(
    service_name="enterprise-ingestion-service"
)

from pinecone import Pinecone

from APP.services.retrieval.embeddings import (
    embed_texts,
    get_embedding_dim,
)

from APP.ingestion.loaders.pdf import parse_pdf
from APP.ingestion.loaders.html import parse_html
from APP.ingestion.loaders.office import parse_office
from APP.ingestion.loaders.text import text_parse
from APP.ingestion.chunking.splitter import chunk_text


# Local folder for storing processed JSON files
PROCESSED_DATA_DIR = "processed_data"

# Number of vectors to upload per batch
BATCH_SIZE = 20


# Initialize Pinecone client
client = Pinecone(
    api_key=Settings.PINECONE_API_KEY
)


def initialize_pinecone(wipe: bool = False):

    index_name = Settings.PINECONE_INDEX_NAME

    # Get embedding dimension dynamically
    dim = get_embedding_dim()

    logfire.info(f"Embedding dimension: {dim}")

    # Check whether index exists
    index_exists = client.indexes.exists(
        name=index_name
    )

    # Delete index if wipe is explicitly requested
    if wipe and index_exists:

        client.indexes.delete(
            name=index_name,
            timeout=180
        )

        logfire.info(
            f"Deleted Pinecone index '{index_name}'."
        )

        index_exists = False

    # Create index with a dense vector field
    if not index_exists:

        client.indexes.create(
            name=index_name,

            schema={
                "fields": {
                    "embedding": {
                        "type": "dense_vector",
                        "dimension": dim,
                        "metric": "cosine",
                    }
                }
            },

            deployment={
                "deployment_type": "managed",
                "cloud": "aws",
                "region": "us-east-1",
            },

            timeout=180,
        )

        logfire.info(
            f"Created Pinecone index '{index_name}' "
            f"({dim}-dim, Cosine)."
        )

    # Retrieve index information
    index_info = client.indexes.describe(
        name=index_name
    )

    # Check index readiness
    if not index_info.status.ready:
        raise RuntimeError(
            "Pinecone index is not ready."
        )

    # Get schema fields
    fields = index_info.schema.fields

    # Validate embedding field
    if "embedding" not in fields:

        raise ValueError(
            f"Embedding field missing. "
            f"Available fields: {list(fields.keys())}"
        )

    # Get vector dimension from schema
    index_dimension = fields["embedding"].dimension

    # Validate dimensions
    if index_dimension != dim:

        raise ValueError(
            f"Embedding dimension mismatch. "
            f"Pinecone: {index_dimension}, "
            f"Gemini: {dim}"
        )

    # Connect to index
    index = client.index(
        host=index_info.host
    )

    logfire.info(
        f"Connected to Pinecone index '{index_name}'."
    )

    return index

def save_processed_locally(
    data: dict,
    source_type: str,
    filename: str
) -> str:
    """
    Save parsed chunks and metadata as JSON
    in processed_data/<source_type>/.
    """

    folder = os.path.join(
        PROCESSED_DATA_DIR,
        source_type
    )

    os.makedirs(folder, exist_ok=True)

    dest = os.path.join(
        folder,
        f"{filename}.json"
    )

    with open(dest, "w", encoding="utf-8") as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2
        )

    return dest


def process_file(
    file_path: str,
    filename: str,
    source_type: str,
    index
):
    """
    Parse -> Chunk -> Save locally ->
    Generate embeddings -> Store in Pinecone.
    """

    with logfire.span(
        "Processing File",
        file=filename,
        source=source_type
    ):

        try:

            # 1. Extract text based on file extension
            ext = filename.lower().rsplit(".", 1)[-1]

            if ext == "pdf":

                full_text = parse_pdf(file_path)

            elif ext in ("html", "htm"):

                full_text = parse_html(file_path)

            elif ext == "txt":

                full_text = text_parse(file_path)

            elif ext in ("docx", "pptx"):

                full_text = parse_office(file_path)

            else:

                logfire.warning(
                    f"Skipping unsupported file type: {filename}"
                )

                return

            # 2. Validate extracted text
            if not full_text or not full_text.strip():

                logfire.warning(
                    f"No text extracted from {filename}. Skipping."
                )

                return

            # 3. Chunk the extracted text
            chunks = chunk_text(full_text)

            if not chunks:

                logfire.warning(
                    f"No chunks generated for {filename}."
                )

                return

            logfire.info(
                f"Generated {len(chunks)} chunks from {filename}."
            )

            # 4. Save processed metadata locally
            processed_data = {
                "filename": filename,
                "source_type": source_type,
                "total_chunks": len(chunks),
                "chunks": chunks,
            }

            local_path = save_processed_locally(
                processed_data,
                source_type,
                filename
            )

            logfire.info(
                f"Saved processed data locally: {local_path}"
            )

            with logfire.span("Vectorizing and Indexing"):

                # 5. Generate embeddings using Gemini
                embeddings = embed_texts(chunks)

                # 6. Prepare Pinecone documents
                documents = [
                    {
                        "_id": str(uuid.uuid5(
                            uuid.NAMESPACE_URL,
                            f"{source_type}/{filename}/{i}"
                        )),
                        "embedding": list(map(float, vector)),
                        "text": chunk,
                        "source": filename,
                        "source_type": source_type,
                        "chunk_id": i,
                    }
                    for i, (chunk, vector) in enumerate(
                        zip(chunks, embeddings, strict=True)
                    )
                ]

                # 7. Upload documents in batches
                for i in range(0, len(documents), BATCH_SIZE):

                    batch = documents[i:i + BATCH_SIZE]

                    index.documents.upsert(
                        documents=batch,
                        namespace=Settings.PINECONE_NAMESPACE
                    )

                logfire.info(
                    f"Indexed {len(documents)} documents "
                    f"to Pinecone from {filename}."
                )

            return True

        except Exception:

            logfire.exception(
                f"Failed to process {filename}."
            )

            return False


def process_directory(
    dir_path: str,
    source_type: str,
    index
):
    """
    Process every file in a directory.
    """

    failed_files = 0

    with logfire.span(
        "Scanning Directory",
        path=dir_path,
        source=source_type
    ):

        # Get all files excluding directories
        files = [
            f
            for f in os.listdir(dir_path)
            if os.path.isfile(os.path.join(dir_path, f))
        ]

        logfire.info(
            f"Found {len(files)} files in {dir_path}."
        )

        # Process each file
        for filename in files:

            file_path = os.path.join(
                dir_path,
                filename
            )

            result = process_file(
                file_path,
                filename,
                source_type,
                index
            )

            if result is False:
                failed_files += 1

    return failed_files


def run_universal_ingestion(
    base_dir: str,
    explicit_source_type: str | None = None,
    wipe: bool = False
):
    """
    Scan base_dir, map subfolders to source types,
    and ingest all documents.

    Pass --wipe to delete and recreate the entire
    Pinecone index before ingestion.
    """

    with logfire.span(
        "Universal Ingestion Started",
        base_directory=base_dir
    ):

        # 1. Validate base directory
        if not os.path.isdir(base_dir):

            raise FileNotFoundError(
                f"Directory does not exist: {base_dir}"
            )

        # 2. Find all subdirectories
        subdirs = [
            d
            for d in os.listdir(base_dir)
            if os.path.isdir(os.path.join(base_dir, d))
        ]

        # 3. Identify directories and source types
        directories = []

        if not subdirs:

            if explicit_source_type:

                source_type = explicit_source_type

            else:

                base_name = os.path.basename(
                    os.path.normpath(base_dir)
                ).lower()

                if "true" in base_name:
                    source_type = "true"

                elif "noisy" in base_name:
                    source_type = "noisy"

                else:
                    source_type = "general"

            if (
                os.path.basename(source_type) != source_type
                or source_type in (".", "..")
            ):
                raise ValueError("Invalid source type.")

            logfire.info(
                f"No subfolders found. Processing "
                f"'{base_dir}' as '{source_type}'."
            )

            directories.append(
                (base_dir, source_type)
            )

        else:

            for subdir in subdirs:

                if "true" in subdir.lower():
                    source_type = "true"

                elif "noisy" in subdir.lower():
                    source_type = "noisy"

                else:
                    source_type = subdir

                dir_path = os.path.join(
                    base_dir,
                    subdir
                )

                directories.append(
                    (dir_path, source_type)
                )

        # 4. Prevent wiping when there are no supported files
        supported_extensions = (
            ".pdf",
            ".html",
            ".htm",
            ".txt",
            ".docx",
            ".pptx",
        )

        if wipe:

            has_documents = any(
                filename.lower().endswith(supported_extensions)
                and os.path.isfile(os.path.join(path, filename))
                for path, _ in directories
                for filename in os.listdir(path)
            )

            if not has_documents:

                raise ValueError(
                    "No supported documents found. "
                    "Pinecone index will not be deleted."
                )

        # 5. Initialize Pinecone
        index = initialize_pinecone(wipe=wipe)

        # 6. Process directories
        failed_files = 0

        for dir_path, source_type in directories:

            failed_files += process_directory(
                dir_path,
                source_type,
                index
            )

        # 7. Report ingestion status
        if failed_files:

            raise RuntimeError(
                f"Ingestion finished with "
                f"{failed_files} failed files."
            )

        logfire.info(
            "Universal ingestion completed successfully."
        )


if __name__ == "__main__":

    # Usage:
    # python -m APP.ingestion.processor DATA
    # python -m APP.ingestion.processor DATA --wipe
    # python -m APP.ingestion.processor DATA/true_data true

    wipe_requested = "--wipe" in sys.argv

    clean_args = [
        arg for arg in sys.argv
        if arg != "--wipe"
    ]

    target_dir = (
        clean_args[1]
        if len(clean_args) > 1
        else "DATA"
    )

    explicit_type = (
        clean_args[2]
        if len(clean_args) > 2
        else None
    )

    if not os.path.isdir(target_dir):

        print(
            f"Error: directory '{target_dir}' does not exist."
        )

        sys.exit(1)

    run_universal_ingestion(
        target_dir,
        explicit_source_type=explicit_type,
        wipe=wipe_requested,
    )

    logfire.info("Ingestion job completed.")