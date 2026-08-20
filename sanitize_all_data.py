import pandas as pd
import re
import os
import hashlib
import time

def get_hash(s, size=90000, offset=10000):
    return int(hashlib.md5(s.encode('utf-8')).hexdigest(), 16) % size + offset

# Literal replacements
LITERAL_RULES = [
    (re.compile(r'(?i)galena\s+park'), 'Facility Alpha'),
    (re.compile(r'(?i)\bgalena\b'), 'Facility Alpha'),
    (re.compile(r'(?i)kinder\s+morgan'), 'PSM Operator'),
    (re.compile(r'(?i)\bkinder\b'), 'Operator'),
    (re.compile(r'(?i)\bkm\s*gp\b'), 'PSM'),
    (re.compile(r'(?i)\bkmgp\b'), 'PSM'),
    (re.compile(r'(?i)\bwood\s+group\b'), 'Engineering Consultant'),
    (re.compile(r'(?i)\bwood\b'), 'Engineering Consultant'),
    (re.compile(r'(?i)splitter\s*1\s*(?:and|or|/)\s*2'), 'Process Unit 101/102'),
    (re.compile(r'(?i)splitter\s*1'), 'Process Unit 101'),
    (re.compile(r'(?i)splitter\s*2'), 'Process Unit 102'),
    (re.compile(r'(?i)\bsplitter\b'), 'Process Unit 100'),
    (re.compile(r'(?i)25134\s+tank\s+farm\s+project'), 'Tank Storage System PRJ-01'),
    (re.compile(r'(?i)\b25134\b'), 'PRJ-01'),
    (re.compile(r'(?i)\btank\s+5\b'), 'Storage Tank T-501'),
    (re.compile(r'(?i)\btank\s+0?4\b'), 'Storage Tank T-401'),
    (re.compile(r'(?i)\btank\s+0?3\b'), 'Storage Tank T-301'),
    (re.compile(r'(?i)\btank\s+0?2\b'), 'Storage Tank T-201'),
    (re.compile(r'(?i)\btank\s+0?1\b'), 'Storage Tank T-101'),
    (re.compile(r'\b2024-08-28\b'), '2024-Q3'),
    (re.compile(r'\b08/28/2024\b'), '2024-Q3'),
    (re.compile(r'\b8/28/2024\b'), '2024-Q3')
]

RX_PID = re.compile(r'\b\d{2}-[A-Za-z0-9]+-\d+\b')
RX_INST = re.compile(r'\b([A-Z]{2,5})\s*[-_]?\s*(\d{4,5})((?:/\d{2,5})*)\s*([A-Z])?\b')
RX_EQUIP = re.compile(r'\b([A-Za-z]{1,4})[- ]?(\d{2,5})((?:/[A-Za-z0-9]+)*)([A-Za-z]?)\b')

def mask_pid(match):
    val = match.group(0)
    h = get_hash(val, size=9000, offset=1000)
    return f"99-DWG-{h}"

def mask_inst(match):
    inst = match.group(0)
    prefix, loop, slashes, suffix = match.groups()
    sep = inst[len(prefix):match.start(2) - match.start(0)]
    new_loop = str(get_hash(loop))
    new_slashes = ""
    if slashes:
        for s in slashes.strip('/').split('/'):
            if s:
                new_slashes += "/" + str(get_hash(s))
    suffix_str = suffix if suffix else ""
    return f"{prefix.upper()}{sep}{new_loop}{new_slashes}{suffix_str}"

IGNORED_WORDS = {'NODE', 'TABLE', 'PAGE', 'REV', 'NOTE', 'STEP', 'CAT', 'HAZOP', 'LOPA', 'PSM', 'PHA', 'DWG', 'PRJ', 'LEL', 'DCS', 'SIS', 'ESD', 'SIL', 'TDH', 'GPM', 'MAWP', 'PSIG', 'DEGF'}

def mask_equip(match):
    eq = match.group(0)
    groups = match.groups()
    prefix = groups[0] if len(groups) > 0 else ""
    sep = groups[1] if len(groups) > 1 else ""
    num = groups[2] if len(groups) > 2 else ""
    slashes = groups[3] if len(groups) > 3 and groups[3] else ""
    suffix = groups[4] if len(groups) > 4 and groups[4] else ""
    if prefix.upper() in IGNORED_WORDS or eq.isdigit():
        return eq
    new_num = str(get_hash(num))
    return f"{prefix.upper()}{sep}{new_num}{slashes}{suffix}"

def sanitize_text(text):
    if not isinstance(text, str) or not text:
        return text
    
    # 1. Apply literal replacements
    res = text
    for rx, repl in LITERAL_RULES:
        res = rx.sub(repl, res)
    
    # 2. Single-pass regex substitutions
    res = RX_PID.sub(mask_pid, res)
    res = RX_INST.sub(mask_inst, res)
    res = RX_EQUIP.sub(mask_equip, res)
    
    return res

def process_file(file_path):
    t0 = time.time()
    print(f"Sanitizing: {os.path.basename(file_path)}...")
    try:
        df = pd.read_csv(file_path, dtype=str)
        has_header = True
    except Exception:
        df = pd.read_csv(file_path, header=None, dtype=str)
        has_header = False

    for col in df.columns:
        df[col] = df[col].apply(sanitize_text)

    if has_header:
        df.to_csv(file_path, index=False)
    else:
        df.to_csv(file_path, index=False, header=False)
    print(f"  Completed in {time.time() - t0:.2f}s")

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(base_dir, 'CSV Inputs')

    raw_files = [
        os.path.join(input_dir, 'PSM PHA Full Table CSV.csv'),
        os.path.join(input_dir, 'PSM PHA Study Table CSV.csv'),
        os.path.join(input_dir, 'PSM Final AR Matrix CSV - Splitter.csv')
    ]

    for f in raw_files:
        if os.path.exists(f):
            process_file(f)

    # Rename Splitter CSV if present
    old_ar_file = os.path.join(input_dir, 'PSM Final AR Matrix CSV - Splitter.csv')
    new_ar_file = os.path.join(input_dir, 'PSM Final AR Matrix CSV - Process Unit 100.csv')
    if os.path.exists(old_ar_file):
        if os.path.exists(new_ar_file):
            os.remove(new_ar_file)
        os.rename(old_ar_file, new_ar_file)
        print(f"Renamed: {os.path.basename(old_ar_file)} -> {os.path.basename(new_ar_file)}")

    print("\nSanitization finished successfully.")

if __name__ == '__main__':
    main()
