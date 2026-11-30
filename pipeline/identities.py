"""Exact synthetic identities shared by parsers, reconciliation and graph construction."""
import hashlib
import re

TAG_PATTERN = re.compile(r'\b([A-Z]{1,6})[-_ ]?(\d{2,12})((?:/\d{2,12})+[A-Z]?|[A-Z]?(?:/[A-Z]+)*)\b', re.I)


def clean_tag(value):
    return re.sub(r'[^A-Z0-9]', '', str(value).upper())


def expand_tag(prefix, number, suffix=''):
    prefix, suffix = prefix.upper(), suffix.upper()
    if re.match(r'/\d', suffix):
        tags = [prefix + number]
        for part in suffix.split('/')[1:]:
            match = re.match(r'(\d+)([A-Z]?)', part)
            numeric, letter = match.groups()
            tags.append(prefix + number[:-len(numeric)] + numeric + letter)
        return tags
    if '/' in suffix:
        return [prefix + number + letter for letter in suffix.split('/')]
    return [prefix + number + suffix]


def tags_in_text(text):
    text = str(text)
    found = set()
    for match in TAG_PATTERN.finditer(text):
        tags = expand_tag(*match.groups())
        # Numeric asset suffixes identify separate tanks/units, not interchangeable aliases.
        tail = re.match(r'-(\d+)((?:/\d+)*)\b', text[match.end():])
        if tail:
            tags = [tag + '-' + suffix for tag in tags for suffix in [tail[1]] + tail[2].split('/')[1:]]
        found.update(tags)
    return sorted(found)


def stable_id(prefix, *values):
    return prefix + hashlib.sha256('\x1f'.join(map(str, values)).encode()).hexdigest()[:16]


def alarm_id(row_number):
    return f'ALM_{row_number:06d}'


def prepare_register(frame):
    """Preserve every source record; row identity is distinct from an instrument identity."""
    result = frame.fillna('').copy()
    result['Alarm_ID'] = [alarm_id(i + 1) for i in range(len(result))]
    result['Source_Row'] = list(range(2, len(result) + 2))
    result['Instrument_ID'] = result['Signal/Instrument Tag'].map(clean_tag)
    result['Loop_ID'] = result['LOOP'].map(str)
    result['Alarm_Condition'] = result['Type'].map(lambda value: str(value).strip().upper())
    blank = result.Alarm_Condition == ''
    result.loc[blank, 'Alarm_Condition'] = result.loc[blank, 'Alarm Tag / Extension'].str.rsplit('.', n=1).str[-1]
    return result
