import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from pipeline.identities import expand_tag, prepare_register, tags_in_text
from pipeline.pha_study_flattener import PhaStudyFlattener
from pipeline.rdb_builder import RelationalDBBuilder
from pipeline.graphdb_builder import GraphDBBuilder
from pipeline.gap_analyzer import GapAnalyzer
from pipeline.hazop_flattener import HazopFlattener


class IdentityTests(unittest.TestCase):
    def test_canonical_hazop_preserves_variants_and_source_numbering(self):
        rows = pd.DataFrame([
            {'Node_ID': 'Node 4', 'Deviation_ID': '4.1', 'Deviation_Text': 'Low flow',
             'Cause_ID': '4.1.4', 'Cause_Text': 'Pump stops', 'Consequence_ID': '4.1.5.1',
             'Consequence_Text': 'Loss of feed', 'Safeguard_ID': '1', 'Safeguard_Text': text}
            for text in ['Alarm PI90000001', 'Alarm PI90000002']
        ])
        normalized = HazopFlattener('', '').normalize_identities(rows)
        self.assertEqual(normalized.Consequence_Source_ID.tolist(), ['4.1.5.1', '4.1.5.1'])
        self.assertTrue(all(value.startswith('4.1.4.') for value in normalized.Consequence_ID))
        self.assertEqual(normalized.Safeguard_ID.nunique(), 2)
    def test_grouped_identifiers_preserve_full_loop_and_equipment_members(self):
        self.assertEqual(expand_tag('PI', '90000100', '/90000101'), ['PI90000100', 'PI90000101'])
        self.assertEqual(expand_tag('PM', '90000100', 'A/B/C'), ['PM90000100A', 'PM90000100B', 'PM90000100C'])
        self.assertEqual(tags_in_text('PI90000100/90000101'), ['PI90000100', 'PI90000101'])
        self.assertEqual(tags_in_text('TK90000100-24/25'), ['TK90000100-24', 'TK90000100-25'])

    def test_register_preserves_multiple_conditions_and_modes(self):
        frame = pd.DataFrame([
            {'Signal/Instrument Tag': 'PI90000001', 'LOOP': '90000001', 'Type': kind,
             'Alarm Tag / Extension': 'PI90000001.' + kind}
            for kind in ['HI', 'LO', 'HI']
        ])
        records = prepare_register(frame)
        self.assertEqual(len(records), 3)
        self.assertEqual(records.Alarm_ID.nunique(), 3)
        self.assertEqual(records.Instrument_ID.nunique(), 1)

    def test_incompatible_intent_and_different_measurement_do_not_force_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pd.DataFrame([{'Extracted_Tag_Clean': 'PI90000001', 'Alarm_Type': 'HI',
                           'Cause_Text': 'Pressure rise', 'Consequence_Text': 'Pressure limit', 'S': '3'}]).to_csv(root / 'pha.csv', index=False)
            pd.DataFrame([{'Signal/Instrument Tag': tag, 'LOOP': '90000001', 'Type': kind,
                           'Alarm Tag / Extension': tag + '.' + kind, 'Severity': 'MINOR',
                           'Assessed Priority': 'Low', 'Potential Cause': '', 'Potential Consequence': ''}
                          for tag, kind in [('PI90000001', 'LO'), ('TI90000001', 'HI')]]).to_csv(root / 'ar.csv', index=False)
            GapAnalyzer(str(root / 'pha.csv'), str(root / 'ar.csv'), str(root / 'gap.csv')).run()
            result = pd.read_csv(root / 'gap.csv')
            self.assertFalse(bool(result.iloc[0].Match_Status))
            self.assertEqual(result.iloc[0].AR_Alarm_IDs, '[]')

    def test_case_and_zero_equipment_sections_do_not_inherit_prior_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = [[''] * 23 for _ in range(4)]
            rows[0][0], rows[0][16], rows[0][17] = '9. Node 9: feed', 'PM90000001', 'Pump'
            rows[1][0], rows[1][16], rows[1][17] = '10. NODE 17153: separator', 'TK90000002', 'Tank'
            rows[2][0] = '18. NODE 95513: empty equipment list'
            rows[3][0] = '46. Global'
            pd.DataFrame(rows).to_csv(root / 'study.csv', index=False, header=False)
            PhaStudyFlattener(str(root / 'study.csv'), str(root / 'equipment.csv')).run()
            equipment = pd.read_csv(root / 'equipment.csv')
            catalog = pd.read_csv(root / 'PSM_Process_Nodes.csv')
            self.assertEqual(equipment.Node_ID.tolist(), ['Node 9', 'Node 10'])
            self.assertEqual(set(catalog.Node_ID), {'Node 9', 'Node 10', 'Node 18', 'Node 46'})
            self.assertEqual(catalog.set_index('Node_ID').loc['Node 46', 'Scope_Kind'], 'Global')

    def test_relational_and_graph_outputs_preserve_alarm_grain_and_scopes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pd.DataFrame([{'Node_ID': 'Node 1', 'Node_Text': 'Synthetic feed', 'P&ID': '',
                           'Equipment_Tag': 'PM90000001', 'Equipment_Description': 'Pump',
                           'Design_Conditions': ''}]).to_csv(root / 'equipment.csv', index=False)
            pd.DataFrame([{'Node_ID': node, 'Node_Text': node, 'Scope_Kind': kind}
                          for node, kind in [('Node 1', 'Process'), ('Node 18', 'Process'), ('Node 46', 'Global')]]).to_csv(root / 'PSM_Process_Nodes.csv', index=False)
            pd.DataFrame([{'Consequence_ID': '1.1.1.1', 'Consequence_Source_ID': '1.1.1.1',
                           'Node_ID': 'Node 1', 'Deviation_ID': '1.1', 'Deviation_Text': 'Low flow',
                           'Cause_ID': '1.1.1', 'Cause_Text': 'PM90000001 stops',
                           'Consequence_Text': 'Loss of feed', 'Safeguard_ID': '1',
                           'Safeguard_Source_ID': '1', 'Safeguard_Text': 'PI90000002 alarm',
                           'S': '3', 'L': '2', 'R': '6'}]).to_csv(root / 'pha.csv', index=False)
            pd.DataFrame([{'Signal/Instrument Tag': 'PI90000002', 'LOOP': '90000002', 'Type': kind,
                           'Alarm Tag / Extension': 'PI90000002.' + kind, 'Tag/Signal Description': 'Synthetic pressure',
                           'Mode of Operation (Blank = Normal)': mode, 'Unit/Equip': 'PM90000001',
                           'REVISED Unit/Equp': ''}
                          for kind, mode in [('HI', ''), ('LO', ''), ('HI', 'Startup')]]).to_csv(root / 'ar.csv', index=False)
            RelationalDBBuilder(str(root / 'pha.csv'), str(root / 'equipment.csv'), str(root / 'ar.csv'),
                                str(root / 'absent-gap.csv'), str(root / 'test.db')).run()
            with sqlite3.connect(root / 'test.db') as connection:
                self.assertEqual(connection.execute('SELECT COUNT(*) FROM AR_Master').fetchone()[0], 3)
                self.assertEqual(connection.execute('SELECT COUNT(*) FROM Nodes').fetchone()[0], 3)
            connection.close()
            GraphDBBuilder(None, None, str(root / 'test.db')).run()
            import networkx as nx
            graph = nx.read_graphml(root / 'test.graphml')
            self.assertEqual(sum(data.get('type') == 'Alarm' for _, data in graph.nodes(data=True)), 3)
            self.assertTrue(graph.has_edge('1', 'INST:PI90000002'))
            self.assertTrue(graph.has_edge('INST:PI90000002', 'PM90000001'))
            self.assertFalse(graph.has_edge('CAU_1.1.1', 'PI90000002'))
            self.assertTrue(all('type' in data for _, data in graph.nodes(data=True)))


if __name__ == '__main__':
    unittest.main()
