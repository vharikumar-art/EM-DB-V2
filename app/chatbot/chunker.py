# from langchain_core.documents import Document
# from langchain_text_splitters import RecursiveCharacterTextSplitter

# def Split_documents( documents : list[Document],
#                     chunk_size: int = 800,
#                     chunk_overlap: int = 150,
#                     ) -> list[Document]:
#     """
#     Split documents into smaller chunks while preserving metadata.
#     """

#     if chunk_overlap >= chunk_size:
#         raise ValueError("chunk_overlap must be smaller than chunk_size.")

#     splitter = RecursiveCharacterTextSplitter(
#         chunk_size=chunk_size,
#         chunk_overlap=chunk_overlap,
#         separator=["\n\n", "\n", " ", ""],
#         add_start_index=True,
#     )
#     chunks = splitter.split_documents(documents)
#     for chunk_index, chunk in enumerate(chunks):
#         chunk.metadata["chunk_index"]=chunk_index
#     return chunks

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(
    documents: list[Document],
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> list[Document]:

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
        add_start_index=True,
    )

    chunks = splitter.split_documents(documents)

    for chunk_index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = chunk_index

    return chunks