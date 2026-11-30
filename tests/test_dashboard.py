"""Regression coverage for the existing-corpus dashboard."""
import sqlite3
import unittest
from unittest.mock import patch

from dash.development.base_component import Component
from dashboard import app as ui
from dashboard.services import SafetyData
from dashboard.layouts import readable_elements


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = SafetyData()

    def test_existing_corpus_and_evidence(self):
        self.assertEqual(len(self.data.graph), 33089)
        self.assertEqual(len(self.data.gap(status='unresolved')), 179)
        record = self.data.gap(status='matched').iloc[0].to_dict()
        self.assertEqual(len(self.data.evidence(record)), int(record['Candidate_Count']))

    def test_bounded_neighborhood(self):
        graph, truncated = self.data.subgraph('Node 1', depth=3, limit=12)
        self.assertLessEqual(len(graph), 12)
        self.assertTrue(truncated)
        graph, _ = self.data.subgraph('Node 1', types=[])
        self.assertEqual(list(graph), ['Node 1'])

    def test_readable_layout_reserves_circle_and_label_space(self):
        for compact, limit in [(True, 9), (False, 30)]:
            graph, _ = self.data.subgraph('Node 1', depth=1, limit=limit)
            elements = readable_elements(self.data.elements(graph, 'Node 1'), 'Node 1', compact)
            nodes = [item for item in elements if 'source' not in item['data']]
            for index, left in enumerate(nodes):
                for right in nodes[index + 1:]:
                    dx = abs(left['position']['x'] - right['position']['x'])
                    dy = abs(left['position']['y'] - right['position']['y'])
                    self.assertTrue(dx >= 148 or dy >= 80, 'Circle/label envelopes overlap')

    def test_read_only_sql_and_result_limit(self):
        frame, capped = self.data.query('SELECT * FROM AR_Master', limit=3)
        self.assertEqual(len(frame), 3)
        self.assertTrue(capped)
        for sql in ['DELETE FROM Nodes', "ATTACH DATABASE ':memory:' AS other", 'PRAGMA writable_schema=1']:
            with self.assertRaises(sqlite3.DatabaseError):
                self.data.query(sql)

    def test_document_paths_use_existing_edges(self):
        paths, _ = self.data.paths('Node 1', 'CON_1.1.1.1', limit=2)
        self.assertTrue(paths)
        for path in paths:
            for source, target in zip(path, path[1:]):
                self.assertTrue(self.data.graph.has_edge(source, target) or self.data.graph.has_edge(target, source))

    def test_file_allowlist(self):
        with self.assertRaises(ValueError):
            self.data.csv('../README.md')
        self.assertEqual(self.data.csv('CSV Inputs/PSM PHA Study Table CSV.csv').shape[1], 23)

    def test_explicit_entity_boundaries(self):
        _, focuses = self.data.context('Explain Node 10')
        self.assertEqual(focuses, ['Node 10'])

    def test_routes_have_flat_component_children(self):
        def inspect(item):
            if isinstance(item, Component):
                children = getattr(item, 'children', None)
                if isinstance(children, list):
                    self.assertFalse(any(isinstance(child, list) for child in children), item.__class__.__name__)
                inspect(children)
            elif isinstance(item, list):
                for child in item:
                    inspect(child)
        with patch.object(ui.DATA, 'ollama_models', return_value=([], 'Offline')):
            for slug, _ in ui.NAV:
                inspect(ui.route('/' + slug, '')[0])
        inspect(ui.analytics(ui.KINDS, 'Equipment'))
        inspect(ui.run_trace(1, 'Node 1', 'CON_1.1.1.1', 'document'))

    def test_http_and_local_assets(self):
        client = ui.server.test_client()
        for url in ['/', '/_dash-layout', '/healthz', '/assets/01-ag-grid.css', '/assets/manrope.ttf']:
            response = client.get(url)
            self.assertEqual(response.status_code, 200, url)
            response.close()
        self.assertEqual(client.get('/healthz').json['database'], 'read-only')


if __name__ == '__main__':
    unittest.main()
