"""Deterministic R3 knowledge-table graph and RRF (standard library only).

Retrieval operates on the question text and table, never on golden answers,
gold evidence, question type, or the golden record's project field.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import datetime as dt
import json
from pathlib import Path
import re

from g_rag_common import read_jsonl


PROJECT_RE = re.compile(r'PJ-\d{3}')
RRF_K = 60
DEFAULT_ROWS = Path('/home/orca/work/qwen-prep/kt-bootcamp-v2/rows.jsonl')


def terms(text):
    """Words plus within-word Hangul syllable bigrams, as in G2."""
    words = set(re.findall(r'[^\W_]+', text.casefold()))
    bigrams = {
        run[i:i + 2]
        for run in re.findall(r'[가-힣]+', text)
        for i in range(len(run) - 1)
    }
    return {('word', token) for token in words} | {('bigram', token) for token in bigrams}


def document(source):
    path = str(source).lstrip('/')
    return path if path.startswith('documents/') else 'documents/' + path


class KnowledgeGraph:
    """Typed entity nodes connected to row nodes; rows connected to sources.

    The value index also supplies row-to-row links through shared values.
    Row IDs are one-based line numbers in the immutable input JSONL.
    """

    FIELDS = ('project', 'item', 'value', 'date', 'source')

    def __init__(self, path=DEFAULT_ROWS):
        self.rows = {
            i: {**r, 'source': document(r['source'])}
            for i, r in enumerate(read_jsonl(path), 1)
        }
        self.node_rows = {field: defaultdict(list) for field in self.FIELDS}
        for i, row in self.rows.items():
            for field in self.FIELDS:
                if row[field] is not None and row[field] != '':
                    self.node_rows[field][row[field]].append(i)
        self.item_terms = {item: terms(item) for item in self.node_rows['item']}
        self.date_rank = {
            i: dt.date.fromisoformat(row['date']).toordinal() if row['date'] else 0
            for i, row in self.rows.items()
        }

    def stats(self):
        return {
            'rows': len(self.rows),
            'entity_nodes': {k: len(v) for k, v in self.node_rows.items()},
            'row_entity_edges': {
                k: sum(len(ids) for ids in v.values())
                for k, v in self.node_rows.items()
            },
        }

    def expand(self, question):
        """Identify PJ IDs and exact values (>= 2 characters), up to 3 projects."""
        explicit = list(dict.fromkeys(PROJECT_RE.findall(question)))
        # A value is a literal substring (no fuzzy matching). Project IDs are
        # removed from this scan so their numeric suffix is not a separate value.
        value_text = PROJECT_RE.sub(' ', question)
        values = sorted(
            (v for v in self.node_rows['value'] if len(v) >= 2 and v in value_text),
            key=lambda v: (-len(v), v),
        )
        value_project_matches = defaultdict(set)
        for value in values:
            for i in self.node_rows['value'][value]:
                value_project_matches[self.rows[i]['project']].add(value)
        by_value = sorted(value_project_matches, key=lambda p: (
            -len(value_project_matches[p]),
            -sum(len(v) for v in value_project_matches[p]), p))
        projects = list(dict.fromkeys(
            [p for p in explicit if p in self.node_rows['project']] + by_value
        ))[:3]

        # Follow project -> row -> source; rank rows by lexical item overlap,
        # then newest ISO date, then a stable path/item/value/row-ID tie break.
        qterms = terms(question)
        candidate_ids = {
            i for p in projects for i in self.node_rows['project'][p]
        }
        overlap = {i: len(qterms & self.item_terms[self.rows[i]['item']])
                   for i in candidate_ids}
        row_ids = sorted(candidate_ids, key=lambda i: (
            -overlap[i], -self.date_rank[i], self.rows[i]['source'],
            self.rows[i]['item'], self.rows[i]['value'], i))
        ranked_rows = [
            {'row_id': i, 'item_overlap': overlap[i], 'date': self.rows[i]['date'],
             'source': self.rows[i]['source']}
            for i in row_ids
        ]
        # Rank each source once, at the position of its best-ranked row.
        graph_docs = list(dict.fromkeys(r['source'] for r in ranked_rows))
        return {
            'entities': {'projects': explicit, 'values': values},
            'projects': projects,
            'ranked_rows': ranked_rows,
            'graph_docs': graph_docs,
        }

    def lookup(self, entity, limit=12):
        """For an optional Agent tool: bounded rows and their original sources."""
        expanded = self.expand(entity)
        return {
            'entities': expanded['entities'], 'projects': expanded['projects'],
            'matched_rows': len(expanded['ranked_rows']),
            'rows': [
                {'row_id': r['row_id'], **self.rows[r['row_id']]}
                for r in expanded['ranked_rows'][:limit]
            ],
            'source_documents': expanded['graph_docs'][:limit],
        }


def rrf(agent_docs, graph_docs, k=RRF_K):
    """Rank unique sources by reciprocal-rank fusion of two ranked lists."""
    a = {d: i for i, d in enumerate(dict.fromkeys(agent_docs), 1)}
    g = {d: i for i, d in enumerate(dict.fromkeys(graph_docs), 1)}
    scores = {
        d: sum(1 / (k + rank) for rank in (a.get(d), g.get(d)) if rank is not None)
        for d in a.keys() | g.keys()
    }
    docs = sorted(scores, key=lambda d: (
        -scores[d], a.get(d, float('inf')), g.get(d, float('inf')), d))
    return [
        {'doc': d, 'score': scores[d], 'agent_rank': a.get(d), 'graph_rank': g.get(d)}
        for d in docs
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--rows', type=Path, default=DEFAULT_ROWS)
    p.add_argument('--lookup', required=True)
    p.add_argument('--limit', type=int, default=12)
    a = p.parse_args()
    if not 1 <= a.limit <= 20:
        p.error('--limit must be 1..20')
    print(json.dumps(KnowledgeGraph(a.rows).lookup(a.lookup, a.limit),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
