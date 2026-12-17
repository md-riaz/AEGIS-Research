# Editing the review thesis book

The [Word document](../../AEGIS_Thesis_Final_Md_Riaz.docx) is the editable source. Edit the needed paragraphs or tables in Word and commit that file; there is no Python build step for a wording change. Keep the first five formal pages unchanged. Record material revisions in the [changelog](../../THESIS_BOOK_CHANGELOG.md).

The contents, figure list and table list use Word page-reference fields. After changes that move pages, select the document and update fields (Ctrl+A, then F9 in Word). If a heading or caption is renamed, update its list entry text as well. It is fine to leave the PDF at the last review snapshot for working commits; re-export it when sharing a new review copy. Do not run the [older full thesis generator](../thesis_book_generator/README.md) over this DOCX.

## Export a review PDF

Word's PDF export works for a normal review copy. Check pagination, captions, and the five approved front pages before replacing the published copy. If exporting with LibreOffice and the formal pages must look exactly like the current approved PDF, use the optional helper below. It does not save or modify the DOCX. The explicit preserve option is for body-only edits; it keeps the first five approved PDF pages and rejects a detected text difference, but cannot detect all changes in typography or images.

Requirements: Python, PyMuPDF (`python -m pip install pymupdf`) and LibreOffice. Provide `--soffice` if LibreOffice is not on PATH. From the repository root:

```powershell
python docs/scripts/thesis_review/export_review_pdf.py docs/AEGIS_Thesis_Final_Md_Riaz.docx docs/AEGIS_Thesis_Final_Md_Riaz.pdf --preserve-formal-from docs/AEGIS_Thesis_Final_Md_Riaz.pdf
```

Run the export only when the edited DOCX is ready for review. Inspect the resulting pages and commit the matching PDF with the Word file or as the next review-snapshot commit.
