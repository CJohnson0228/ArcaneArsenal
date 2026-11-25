# Source documents

Openly licensed rules documents that the converters in `tools/` read. Committed on purpose:
both licences allow redistribution with attribution.

| File | Licence | Attribution |
|---|---|---|
| `SRD_CC_v5.2.1.pdf` | CC-BY-4.0 | This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode. |
| `srd-5.2.1-markdown/` | CC-BY-4.0 | The SRD 5.2.1 (attribution above) as Markdown, converted by the community project [downfallx/dnd-5e-srd-markdown](https://github.com/downfallx/dnd-5e-srd-markdown), pinned at the commit in `COMMIT`. Unmodified copy. |
| `BasicRoleplaying-ORC-Content-Document.{pdf,rtf}` | ORC License | Basic Roleplaying: Universal Game Engine ORC Content Document, © 2023 Chaosium Inc. Licensed under the ORC License (www.chaosium.com/orclicense). "Basic Roleplaying" and the Chaosium logo are trademarks of Chaosium Inc. |

**Which SRD file is read.** The D&D converter (`tools/srd-convert`) reads the Markdown: it
was cleaned by hand and is more accurate than extracting text from the PDF's layout. The PDF
is the official text, so the converter also reads it independently and reports every entry
where the two disagree (`uv run python -m srd.crosscheck`); each difference is checked against
the PDF and either fixed in the annotations or recorded as reviewed.

To update the Markdown, copy the files from a newer commit, update `COMMIT`, rerun the
converter and review the cross-check report.

Purchased rulebooks (PHB, DMG) are used as rules reference only. They are git-ignored and must never be committed.
