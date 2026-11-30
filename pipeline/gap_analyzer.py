import os
import pandas as pd
import numpy as np
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import json
from pipeline.identities import prepare_register

class GapAnalyzer:
    def __init__(self, pha_file, ar_file, output_csv):
        self.pha_file = pha_file
        self.ar_file = ar_file
        self.output_csv = output_csv

        self.SYSTEM_AND_STATE_BLOCKS = {'IOP', 'IOPALM', 'MC', 'RST', 'SO', 'VLV', 'OVR', 'VEL', 'CL', 'CALC', 'ESTP'}
        self.FUNCTIONAL_INTENT_MAP = {
            'HI': {'allowed': {'HI', 'H', 'ALM', 'SWAH', 'HA', 'STAH', 'HTRP', 'HIHI', 'HH', 'HHALM', 'TRP', 'TRIP'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS.union({'L', 'LO', 'LL', 'LOLO', 'LTRP', 'SWAL', 'STAL'})},
            'HIHI': {'allowed': {'HIHI', 'HH', 'HTRP', 'TRP', 'TRIP', 'HHALM'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS.union({'L', 'LO', 'LL', 'LOLO', 'LTRP', 'SWAL', 'STAL'})},
            'LO': {'allowed': {'LO', 'L', 'ALM', 'SWAL', 'LA', 'STAL', 'LTRP', 'LOLO', 'LL', 'LLALM', 'TRP', 'TRIP'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS.union({'H', 'HI', 'HH', 'HIHI', 'HTRP', 'SWAH', 'STAH'})},
            'LOLO': {'allowed': {'LOLO', 'LL', 'LTRP', 'TRP', 'TRIP', 'LLALM'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS.union({'H', 'HI', 'HH', 'HIHI', 'HTRP', 'SWAH', 'STAH'})},
            'TRP': {'allowed': {'HTRP', 'LTRP', 'TRP', 'TRIP', 'ESTP'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS.union({'ALM', 'H', 'HI', 'L', 'LO', 'SWAH', 'SWAL', 'STAH', 'STAL'})},
            'ALM': {'allowed': {'ALM', 'H', 'HI', 'L', 'LO', 'HH', 'LL', 'SWAH', 'SWAL', 'STAH', 'STAL', 'HTRP', 'LTRP', 'TRP'}, 'forbidden': self.SYSTEM_AND_STATE_BLOCKS}
        }
        self.SEV_MAP = {'SEVERE': 5, 'MAJOR': 4, 'MINOR': 3, 'NEGLIGIBLE': 2, 'NEG': 2, 'NONE': 0, 'NAN': 0}

    def clean_tag(self, text):
        if pd.isna(text): return ""
        return re.sub(r'[^A-Z0-9]', '', str(text).upper())

    def get_prefix_and_loop(self, tag):
        match = re.match(r'^([A-Z]+)(\d+)', str(tag))
        if match: return match.group(1), match.group(2)
        return tag, ""

    def is_alarm_specific(self, prefix):
        if len(prefix) < 2: return False
        return 'A' in prefix[1:]

    def get_max_tfidf_similarity(self, ar_text, pha_concatenated):
        if pd.isna(ar_text) or pd.isna(pha_concatenated) or str(ar_text).strip() == "" or str(pha_concatenated).strip() == "":
            return 0.0

        pha_entries = [item.strip() for item in str(pha_concatenated).split('|') if len(item.strip()) > 5]
        if not pha_entries:
            return 0.0

        corpus = [str(ar_text)] + pha_entries

        try:
            vectorizer = TfidfVectorizer(stop_words='english')
            tfidf_matrix = vectorizer.fit_transform(corpus)
            cosine_scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:]).flatten()
            return round(float(np.max(cosine_scores)), 3)
        except ValueError:
            return 0.0

    def perform_gap_analysis(self, pha, lookup, by_loop):
        results = []
        for _, p_row in pha.iterrows():
            p_tag = self.clean_tag(p_row['Extracted_Tag_Clean'])
            p_mnemonic = self.clean_tag(p_row['Alarm_Type'])
            p_prefix, p_loop = self.get_prefix_and_loop(p_tag)
            intent = self.FUNCTIONAL_INTENT_MAP.get(p_mnemonic, {'allowed': {p_mnemonic}, 'forbidden': {'IOP', 'IOPALM'}})

            match_found = False
            category = "GAP: NO MATCH"
            ref_tag = "N/A"

            if p_tag in lookup:
                available_exts = lookup[p_tag]
                if self.is_alarm_specific(p_prefix):
                    match_found, category, ref_tag = True, "MATCH: Tier 1 (Alarm-Specific)", p_tag
                elif intent['allowed'].intersection(available_exts):
                    matched_ext = list(intent['allowed'].intersection(available_exts))[0]
                    match_found, category, ref_tag = True, "MATCH: Tier 1 (Instrument Config)", f"{p_tag}.{matched_ext}"

            if not match_found and p_loop in by_loop:
                loop_mates = sorted(by_loop[p_loop], key=len)
                for mate in loop_mates:
                    mate_prefix, _ = self.get_prefix_and_loop(mate)
                    if not p_prefix or not mate_prefix or p_prefix[0] != mate_prefix[0]: continue

                    valid_exts = intent['allowed'].intersection(lookup[mate])
                    if valid_exts:
                        matched_ext = list(valid_exts)[0]
                        match_found, category, ref_tag = True, f"MATCH: Tier 2 (Loop-Mate {mate}.{matched_ext})", f"{mate}.{matched_ext}"
                        break

                if not match_found:
                    for mate in loop_mates:
                        mate_prefix, _ = self.get_prefix_and_loop(mate)
                        if not p_prefix or not mate_prefix or p_prefix[0] != mate_prefix[0]: continue
                        forbidden_found = intent['forbidden'].intersection(lookup[mate])
                        if forbidden_found:
                            category, ref_tag = f"FUNCTIONAL GAP: Found {mate}.{list(forbidden_found)[0]} but lacks valid process alarm.", mate
                            break

            if not match_found and category == "GAP: NO MATCH" and p_tag in lookup:
                category, ref_tag = f"PARTIAL GAP: Base {p_tag} exists, missing {p_mnemonic}", p_tag

            res = p_row.to_dict()
            res['Match_Status'], res['Gap_Category'], res['AR_Reference'] = match_found, category, ref_tag
            results.append(res)
        return pd.DataFrame(results)

    def audit_risk(self, row):
        raw_s = row.get('S')
        if pd.isna(raw_s) or str(raw_s).strip() == '': pha_s = 0
        else:
            try: pha_s = int(float(str(raw_s).strip()))
            except ValueError: pha_s = 0

        ar_sev_raw = row.get('AR_Severity')
        if pd.isna(ar_sev_raw) or str(ar_sev_raw).strip() == '' or str(ar_sev_raw).upper().strip() == 'NAN':
            ar_sev = 'NONE'
            ar_sev_raw = 'Missing'
        else:
            ar_sev = str(ar_sev_raw).strip().upper()

        ar_s_num = 0
        for key, val in self.SEV_MAP.items():
            if key in ar_sev:
                ar_s_num = val
                break

        if pd.isna(row.get('AR_Reference')) or row.get('AR_Reference') == 'N/A': return "N/A (No AR Match)"
        if pha_s == 0: return "NOT ASSESSED: PHA severity missing"
        if ar_s_num == 0: return f"UNRATIONALIZED: PHA S={pha_s} vs AR Sev=Missing"

        if pha_s >= 4 and ar_s_num <= 3: return f"CRITICAL MISMATCH: PHA S={pha_s} vs AR Sev={ar_sev_raw}"
        elif pha_s > ar_s_num: return f"UNDER-RATIONALIZED: PHA S={pha_s} > AR Sev={ar_sev_raw}"
        return "Aligned"

    def run(self):
        print('Starting Gap Analysis Engine...')
        pha = pd.read_csv(self.pha_file, dtype=str).fillna('')
        register = prepare_register(pd.read_csv(self.ar_file, dtype=str, low_memory=False).fillna(''))
        exact = {key: rows for key, rows in register.groupby('Instrument_ID', sort=True)}
        loops = {key: rows for key, rows in register.groupby('Loop_ID', sort=True)}
        results = []
        for _, row in pha.iterrows():
            tag = self.clean_tag(row['Extracted_Tag_Clean'])
            prefix, loop = self.get_prefix_and_loop(tag)
            intent = self.FUNCTIONAL_INTENT_MAP.get(row['Alarm_Type'], {'allowed': {row['Alarm_Type']}})['allowed']
            candidates = register.iloc[:0]
            tier = ''
            if tag in exact:
                candidates = exact[tag][exact[tag].Alarm_Condition.isin(intent)]
                tier = 'Exact instrument and compatible intent'
            if candidates.empty and loop in loops:
                same_measurement = loops[loop].Instrument_ID.str.startswith(prefix[:1])
                candidates = loops[loop][same_measurement & loops[loop].Alarm_Condition.isin(intent)]
                tier = 'Loop-mate and compatible intent'
            candidates = candidates.sort_values('Alarm_ID')
            record = row.to_dict()
            record['Match_Status'] = not candidates.empty
            record['Candidate_Count'] = len(candidates)
            record['AR_Alarm_IDs'] = json.dumps(candidates.Alarm_ID.tolist())
            record['AR_Signal_Tags'] = ' | '.join(sorted(candidates.Instrument_ID.unique()))
            record['Gap_Category'] = ('MATCH: ' + tier) if not candidates.empty else ('UNRESOLVED: NO TAG' if tag == 'NOTAGFOUND' else 'GAP: NO COMPATIBLE DEFINITION')
            record['AR_Reference'] = ' | '.join(sorted(candidates['Alarm Tag / Extension'].unique())) if not candidates.empty else 'N/A'
            for source, target in [('Severity', 'AR_Severity'), ('Assessed Priority', 'AR_Priority'), ('Potential Cause', 'AR_Potential_Cause'), ('Potential Consequence', 'AR_Potential_Consequence')]:
                record[target] = ' | '.join(sorted(set(candidates[source]) - {''}))
            if len(candidates) == 1:
                record['Risk_Integrity_Audit'] = self.audit_risk(record)
            else:
                record['Risk_Integrity_Audit'] = 'NOT ASSESSED: multiple candidate definitions' if len(candidates) else 'N/A (No AR Match)'
            record['Cause_Similarity_Score'] = self.get_max_tfidf_similarity(record['AR_Potential_Cause'], record.get('Cause_Text', '')) if len(candidates) else 0.0
            record['Conseq_Similarity_Score'] = self.get_max_tfidf_similarity(record['AR_Potential_Consequence'], record.get('Consequence_Text', '')) if len(candidates) else 0.0
            record['Strong_Text_Match'] = max(record['Cause_Similarity_Score'], record['Conseq_Similarity_Score']) > 0.4
            results.append(record)
        pd.DataFrame(results).to_csv(self.output_csv, index=False)
        matched = sum(record['Match_Status'] for record in results)
        print(f'[OK] Gap report: {len(results)} candidates checked, {matched} with compatible definitions.')
