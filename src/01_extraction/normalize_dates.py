"""
Normalize 'date collected' column to year-only (YYYY) format.
- Converts DD-Mon-YY H:MM, DD-Mon-YY, DD/MM/YY formats → YYYY
- Deletes rows with '########' (corrupted) or DD-Mon (no year info)
- Modifies files in-place.
"""
import pandas as pd
import re

def extract_year(val):
    """Extract a 4-digit year from various date formats. Returns None if unresolvable."""
    s = str(val).strip()

    # Already year-only
    if re.match(r'^\d{4}$', s):
        return s

    # DD-Mon-YY H:MM  or  DD-Mon-YY  (e.g. '16-Dec-05 6:30', '05-Jan-06')
    m = re.match(r'^\d{1,2}-[A-Za-z]{3}-(\d{2})\b', s)
    if m:
        yy = int(m.group(1))
        return str(2000 + yy) if yy < 50 else str(1900 + yy)

    # DD/MM/YY or DD/MM/YYYY  (e.g. '14/1/05', '28/4/04')
    m = re.match(r'^\d{1,2}/\d{1,2}/(\d{2,4})$', s)
    if m:
        year_str = m.group(1)
        if len(year_str) == 2:
            yy = int(year_str)
            return str(2000 + yy) if yy < 50 else str(1900 + yy)
        return year_str

    # DD-Mon (no year, e.g. '17-Jan') or '########' → unresolvable
    return None


datasets = [
    ('HYBRID',    'data/0_raw_ground_truth/dataset_3_hybrid/raw_dataset_hybrid'),
    ('ON-GROUND', 'data/0_raw_ground_truth/dataset_1_onground/raw_on_ground.csv'),
]

for name, path in datasets:
    df = pd.read_csv(path)
    original_len = len(df)

    # Attempt year extraction
    df['_year'] = df['date collected'].apply(extract_year)

    resolved_mask = df['_year'].notna()
    n_resolved = resolved_mask.sum()
    n_dropped = (~resolved_mask).sum()

    # Show what's being dropped
    dropped = df.loc[~resolved_mask, 'date collected']
    print(f'\n{"="*60}')
    print(f'  {name}  ({original_len} rows)')
    print(f'{"="*60}')
    print(f'  Resolved to YYYY:  {n_resolved}')
    print(f'  Dropping (no year): {n_dropped}')
    if n_dropped > 0:
        print(f'  Dropped values:')
        for v in sorted(dropped.unique(), key=str):
            print(f'    {repr(str(v)):>20s}  (n={(dropped == v).sum()})')

    # Keep only resolved rows, replace date collected with year
    df = df[resolved_mask].copy()
    df['date collected'] = df['_year']
    df.drop(columns=['_year'], inplace=True)

    # Save back
    df.to_csv(path, index=False)

    # Verify
    df2 = pd.read_csv(path)
    print(f'\n  After cleanup: {len(df2)} rows')
    print(f'  Unique years: {sorted(df2["date collected"].dropna().unique())}')
    all_yyyy = df2['date collected'].dropna().apply(lambda x: bool(re.match(r'^\d{4}$', str(x).strip()))).all()
    print(f'  All dates are YYYY: {all_yyyy}')

print('\n✅ Done. All dates normalized to YYYY. Unresolvable rows deleted.')
