# data/

| File | What | Source |
|---|---|---|
| `pUC19.fasta` | pUC19 cloning vector, complete sequence, 2686 bp, circular | New England Biolabs, `puc19fsa.txt` (version 09-MAY-2008), downloaded 2026-12-19 from https://www.neb.com/-/media/nebus/page-images/tools-and-resources/interactive-tools/dna-sequences-and-maps/text-documents/puc19fsa.txt — byte-for-byte as served |

Feature coordinates used by the project (1-based, from NEB's GenBank file `puc19gbk.txt`):
`bla` (β-lactamase, ampicillin resistance) `complement(1626..2486)`; multiple cloning site
`396..452`; pMB1 origin `complement(867..1455)`.

The sequence's SHA-256 (uppercase, line breaks removed) is
`8a205af08518dae1b0045c7b098986dca18824ef654e75233603602ab89cad04`;
`tests/test_primers.py` checks it, so an edited copy fails the suite.
