# Tests for doc_store.py
#   Written by Claude (Claude Opus 5.5) on 01 Dec, 2026, for Alex Larkin.
#   Copyright © 2026 SIL Global
#   SPDX-License-Identifier: MIT

import doc_store
from doc_store import FAILED_SIZE, DocStore
from history import Entry
from make_fixtures import write_pdf
from pdf_doc import PdfDoc


def _entries(tmp_path, names, pages=1):
    return [Entry(write_pdf(tmp_path / n, pages), float(i)) for i, n in enumerate(names)]


def test_sync_opens_each_path_once(tmp_path, monkeypatch):
    opened = []
    real_open = PdfDoc.open

    def counting_open(path):
        opened.append(path)
        return real_open(path)
    monkeypatch.setattr(doc_store.PdfDoc, 'open', staticmethod(counting_open))
    a, b, c = _entries(tmp_path, ['a.pdf', 'b.pdf', 'c.pdf'])
    store = DocStore()
    store.sync([a, b])
    store.sync([b, c])
    assert opened == [a.path, b.path, c.path]
    assert [d.path for d in store.docs] == [b.path, c.path]
    assert store.index_of(c.path) == 1
    store.close()


def test_sync_closes_dropped(tmp_path):
    a, b = _entries(tmp_path, ['a.pdf', 'b.pdf'])
    store = DocStore()
    store.sync([a, b])
    dropped = store.docs[0]
    store.sync([b])
    assert dropped.pdf._doc is None          # PdfDoc.close() was called
    store.close()


def test_failed_doc_is_one_page_card(tmp_path):
    bad = tmp_path / 'bad.pdf'
    bad.write_bytes(b'junk')
    store = DocStore()
    store.sync([Entry(str(bad), 1.0)])
    doc = store.docs[0]
    assert doc.failed and doc.sizes == [FAILED_SIZE]
    assert store.index_of(str(bad).upper()) == 0     # Windows paths compare case-insensitively
    store.close()


def test_sizes_come_from_pdf(tmp_path):
    (e,) = _entries(tmp_path, ['a.pdf'], pages=3)
    store = DocStore()
    store.sync([e])
    assert store.docs[0].sizes == [(226, 600)] * 3
    store.close()


def test_sync_reopens_failed_or_changed(tmp_path):
    path = tmp_path / 'late.pdf'
    path.write_bytes(b'still uploading')
    store = DocStore()
    store.sync([Entry(str(path), 1.0)])
    assert store.docs[0].failed
    write_pdf(path, 3)                                    # OneDrive finishes the file
    store.sync([Entry(str(path), 1.0)])                   # failed docs are retried
    assert not store.docs[0].failed and store.docs[0].page_count == 3
    write_pdf(path, 1)                                    # replaced with fewer pages
    store.sync([Entry(str(path), 2.0)])                   # a new mtime means reopen
    assert store.docs[0].page_count == 1
    store.close()
