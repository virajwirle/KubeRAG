import logfire


def chunk_text(text: str, chunk_size: int = 1500) -> list[str]:
    """
    Split text by paragraphs and ensure that
    no chunk exceeds the configured chunk size.
    """

    if not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    paragraphs = text.split("\n\n")

    chunks = []

    current_chunk = ""

    for p in paragraphs:

        p = p.strip()

        if not p:
            continue

        # Handle oversized paragraphs
        if len(p) > chunk_size:

            if current_chunk.strip():

                chunks.append(current_chunk.strip())

                current_chunk = ""

            # Split large paragraphs into smaller chunks
            while len(p) > chunk_size:

                split_at = p.rfind(" ", 0, chunk_size + 1)

                if split_at <= 0:
                    split_at = chunk_size

                chunks.append(p[:split_at].strip())

                p = p[split_at:].strip()

            current_chunk = p

        else:

            combined_chunk = (
                current_chunk + "\n\n" + p
                if current_chunk
                else p
            )

            if len(combined_chunk) <= chunk_size:

                current_chunk = combined_chunk

            else:

                if current_chunk.strip():

                    chunks.append(current_chunk.strip())

                current_chunk = p

    # Add remaining chunk
    if current_chunk.strip():

        chunks.append(current_chunk.strip())

    # Remove empty chunks
    valid_chunks = [
        c for c in chunks if c.strip()
    ]

    logfire.info(
        f"Generated {len(valid_chunks)} chunks."
    )

    return valid_chunks