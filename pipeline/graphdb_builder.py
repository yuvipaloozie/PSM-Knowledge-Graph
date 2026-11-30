import sqlite3
import pandas as pd
import networkx as nx
import pickle
from pipeline.identities import tags_in_text

class GraphDBBuilder:
    def __init__(self, pha_path, nodes_path, sqlite_path):
        self.sqlite_path = sqlite_path

    def run(self):
        print("Starting Graph Database Build (SQL-to-Graph Extraction)...")

        conn = sqlite3.connect(self.sqlite_path)

        df_nodes = pd.read_sql_query("SELECT * FROM Nodes", conn)
        df_equip = pd.read_sql_query("SELECT * FROM Equipment", conn)
        df_draw = pd.read_sql_query("SELECT * FROM Drawings", conn)
        df_ne_map = pd.read_sql_query("SELECT * FROM Node_Equipment_Map", conn)
        df_nd_map = pd.read_sql_query("SELECT * FROM Node_Drawing_Map", conn)
        df_haz = pd.read_sql_query("SELECT * FROM Hazard_Scenarios", conn)
        df_safe = pd.read_sql_query("SELECT * FROM Safeguards", conn)
        df_ss_map = pd.read_sql_query("SELECT * FROM Scenario_Safeguard_Map", conn)
        df_ar = pd.read_sql_query('SELECT * FROM AR_Master', conn)
        df_instruments = pd.read_sql_query('SELECT * FROM Instruments', conn)
        df_ie = pd.read_sql_query('SELECT * FROM Instrument_Equipment_Map', conn)
        df_sa = pd.read_sql_query('SELECT * FROM Safeguard_Alarm_Map', conn)
        df_in = pd.read_sql_query('SELECT * FROM Instrument_Node_Map', conn)

        conn.close()

        G = nx.DiGraph()

        # 1. Build Foundational Nodes
        for _, row in df_nodes.iterrows():
            G.add_node(row['Node_ID'], type="Node", label=row['Node_ID'], title=row['Node_Text'], scope_kind=row.get('Scope_Kind', 'Process'))

        for _, row in df_equip.iterrows():
            G.add_node(row['Equipment_Tag'], type="Equipment", label=row['Equipment_Tag'], title=row['Equipment_Description'])

        for _, row in df_draw.iterrows():
            G.add_node(row['PID_Number'], type="Drawing", label=row['PID_Number'], title=row['PID_Number'])

        # 2. Build Foundational Edges
        for _, row in df_ne_map.iterrows():
            if row['Node_ID'] in G and row['Equipment_Tag'] in G:
                G.add_edge(row['Node_ID'], row['Equipment_Tag'], relation="CONTAINS")

        for _, row in df_nd_map.iterrows():
            if row['Node_ID'] in G and row['PID_Number'] in G:
                G.add_edge(row['Node_ID'], row['PID_Number'], relation="APPEARS_ON")

        valid_tags = df_equip['Equipment_Tag'].dropna().unique().tolist()
        aliases = {}
        for tag in valid_tags:
            for alias in tags_in_text(tag):
                aliases.setdefault(alias, set()).add(tag)

        def extract_nlp_equipment(text, valid_tags_list):
            # Identity links are exact normalized aliases, never fuzzy guesses.
            return {tag for alias in tags_in_text(text) for tag in aliases.get(alias, set())}

        # 3. Build HAZOP Logic (Deviation -> Cause -> Consequence)
        for _, row in df_haz.iterrows():
            node_id = row['Node_ID']
            dev_id = f"DEV_{row['Deviation_ID']}"
            cau_id = f"CAU_{row['Cause_ID']}"
            con_id = f"CON_{row['Consequence_ID']}"

            if dev_id not in G:
                G.add_node(dev_id, type="Deviation", label=row['Deviation_Text'], title=row['Deviation_Text'])
                if node_id in G:
                    G.add_edge(node_id, dev_id, relation="EXPERIENCES")

            if cau_id not in G:
                cause_text = str(row['Cause_Text'])
                G.add_node(cau_id, type="Cause", label="Cause", title=cause_text)
                G.add_edge(dev_id, cau_id, relation="CAUSED_BY")

                # Extract Reference
                if valid_tags:
                    found_tags = extract_nlp_equipment(cause_text, valid_tags)
                    for t_upper in found_tags:
                        if t_upper in G:
                            G.add_edge(cau_id, t_upper, relation="REFERENCES_EQUIPMENT")

            if con_id not in G:
                con_text = str(row['Consequence_Text'])
                G.add_node(con_id, type="Consequence", label=f"Risk: {row['R']}", title=con_text, severity=row['S'], likelihood=row['L'], risk=row['R'])
                G.add_edge(cau_id, con_id, relation="RESULTS_IN")

                # Extract Reference
                if valid_tags:
                    found_tags = extract_nlp_equipment(con_text, valid_tags)
                    for t_upper in found_tags:
                        if t_upper in G:
                            G.add_edge(con_id, t_upper, relation="REFERENCES_EQUIPMENT")

        # 4. Build Safeguards
        for _, row in df_safe.iterrows():
            sg_id = row['Safeguard_ID']
            raw_safeguard = str(row['Safeguard_Text'])
            G.add_node(sg_id, type="Safeguard", label="Safeguard", title=raw_safeguard)

            # Extract Reference
            if valid_tags:
                found_tags = extract_nlp_equipment(raw_safeguard, valid_tags)
                for t_upper in found_tags:
                    if t_upper in G:
                        G.add_edge(sg_id, t_upper, relation="REFERENCES_EQUIPMENT")

        # Connect Safeguards to Consequences via M:N Map
        for _, row in df_ss_map.iterrows():
            con_id = f"CON_{row['Consequence_ID']}"
            sg_id = row['Safeguard_ID']
            if sg_id in G and con_id in G:
                G.add_edge(sg_id, con_id, relation="MITIGATES")

        # Register definitions, instruments and loops retain distinct, namespaced identities.
        for _, row in df_instruments.iterrows():
            instrument = 'INST:' + row.Instrument_ID
            loop = 'LOOP:' + row.Loop_ID
            G.add_node(instrument, type='Instrument', label=row.Instrument_ID, title=row.Instrument_ID,
                       register_status='In register')
            G.add_node(loop, type='Loop', label=loop, title=loop)
            G.add_edge(instrument, loop, relation='IN_LOOP', source_table='Instruments')
        for _, row in df_ar.iterrows():
            alarm = row.Alarm_ID
            G.add_node(alarm, type='Alarm', label=row.Alarm_Tag___Extension,
                       title=row.Tag_Signal_Description, condition=row.Alarm_Condition,
                       mode=row.Mode_of_Operation, source_row=int(row.Source_Row))
            G.add_edge('INST:' + row.Instrument_ID, alarm, relation='HAS_ALARM_DEFINITION', source_table='AR_Master')
            if row.PID_Number and row.PID_Number in G:
                G.add_edge(alarm, row.PID_Number, relation='APPEARS_ON', source_table='AR_Master')
        for _, row in df_ie.iterrows():
            G.add_edge('INST:' + row.Instrument_ID, row.Equipment_Tag,
                       relation='REGISTER_REFERS_TO_EQUIPMENT', source_table='Instrument_Equipment_Map')
        for _, row in df_in.iterrows():
            G.add_edge(row.Node_ID, 'INST:' + row.Instrument_ID, relation='DOCUMENTED_INSTRUMENT_CANDIDATE',
                       source_table='Instrument_Node_Map', review_status='Candidate')
        for _, row in df_sa.iterrows():
            G.add_edge(row.Safeguard_ID, row.Alarm_ID, relation='CANDIDATE_ALARM_REFERENCE',
                       source_table='Safeguard_Alarm_Map', review_status='Candidate', match_basis=row.Match_Basis)
        known_instruments = set(df_instruments.Instrument_ID)
        for _, row in df_safe.iterrows():
            for tag in tags_in_text(row.Safeguard_Text):
                if tag in known_instruments:
                    G.add_edge(row.Safeguard_ID, 'INST:' + tag, relation='REFERENCES_INSTRUMENT', source_table='Safeguards')

        graph_path = self.sqlite_path.replace('.db', '.graphml')
        nx.write_graphml(G, graph_path)
        with open(self.sqlite_path.replace('.db', '.gpickle'), 'wb') as handle:
            pickle.dump(G, handle, protocol=pickle.HIGHEST_PROTOCOL)

        print(f"[OK] Graph DB Built with {G.number_of_nodes()} Nodes and {G.number_of_edges()} Edges.")
        print(f"Graph Saved to: {graph_path}")
