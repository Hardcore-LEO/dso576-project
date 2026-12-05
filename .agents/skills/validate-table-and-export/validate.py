#!/usr/bin/env python3
"""Read-only source/embedded-data/actual-export validator; does not automate UI.

Dependencies: pandas, numpy, openpyxl. See SKILL.md for browser responsibilities.
"""
import argparse
import hashlib
import json
import re
import sys
from io import StringIO
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ['release', 'AREA', 'OCC_CODE']
SOURCE = KEY + ['area_class', 'AREA_TITLE', 'OCC_TITLE', 'job_exposure',
                'claude_usage_pct', 'TOT_EMP', 'A_MEAN', 'employment_change_pct']
NUMERIC = ['job_exposure', 'claude_usage_pct', 'TOT_EMP', 'A_MEAN',
           'employment_change_pct']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def embedded(path):
    text = Path(path).read_text(encoding='utf-8')
    match = re.search(r'<script\b[^>]*\bid=["\']embedded-data["\'][^>]*>(.*?)</script>',
                      text, re.S)
    if not match:
        raise ValueError('No embedded-data JSON found in the supplied HTML')
    payload = json.loads(match.group(1))
    table = pd.DataFrame(payload['rows'], columns=payload['columns'])
    for col in KEY:
        table[col] = table[col].astype('string')
    return table, payload.get('config', {})


def normalized_title(frame):
    title = frame['OCC_TITLE'].astype('string').copy()
    approved = (frame['OCC_CODE'] == '15-2051') & (title == 'Data Scientists')
    return title.mask(approved, 'Data Scientist')


def record(checks, name, passed, detail):
    checks.append({'check': name, 'status': 'PASS' if passed else 'FAIL',
                   'detail': detail})


def compare(checks, expected, actual, columns, prefix):
    """Compare keyed content, retaining identifier types and missingness."""
    missing = sorted(set(KEY + columns) - set(actual.columns))
    record(checks, prefix + ': required columns', not missing, {'missing': missing})
    if missing:
        return
    duplicates = int(actual.duplicated(KEY).sum())
    record(checks, prefix + ': unique record keys', duplicates == 0,
           {'duplicates': duplicates})
    if duplicates or expected.duplicated(KEY).any():
        return
    joined = expected.merge(actual, on=KEY, how='outer', suffixes=('_e', '_a'),
                            indicator=True, validate='one_to_one')
    counts = {str(k): int(v) for k, v in joined['_merge'].value_counts().items()}
    record(checks, prefix + ': exact key coverage',
           bool((joined['_merge'] == 'both').all()),
           {'expected_rows': len(expected), 'actual_rows': len(actual), **counts})
    both = joined.loc[joined['_merge'] == 'both'].copy()
    for col in columns:
        if col in KEY:
            continue
        left, right = both[col + '_e'], both[col + '_a']
        if pd.api.types.is_bool_dtype(expected[col]):
            a = left.astype('string').str.lower()
            b = right.astype('string').str.lower()
            ok = ((a.isna() & b.isna()) | (a == b).fillna(False)).to_numpy()
        elif col in NUMERIC or pd.api.types.is_numeric_dtype(expected[col]):
            a = pd.to_numeric(left, errors='coerce').to_numpy(dtype=float)
            b = pd.to_numeric(right, errors='coerce').to_numpy(dtype=float)
            invalid = right.notna().to_numpy() & np.isnan(b)
            ok = np.isclose(a, b, rtol=1e-12, atol=1e-12, equal_nan=True) & ~invalid
        else:
            # String comparison preserves false versus missing and code leading zeros.
            ok = ((left.isna() & right.isna()) |
                  (left.astype('string') == right.astype('string')).fillna(False)).to_numpy()
        mismatch = int((~ok).sum())
        record(checks, prefix + ': ' + col, mismatch == 0, {'mismatches': mismatch})


def select_source(frame, occupations=(), areas=(), minimum=None, maximum=None):
    mask = pd.Series(True, index=frame.index)
    if occupations:
        mask &= frame['OCC_CODE'].isin(occupations)
    if areas:
        mask &= frame['AREA'].isin(areas)
    if minimum is not None:
        mask &= frame['TOT_EMP'].ge(minimum)
    if maximum is not None:
        mask &= frame['TOT_EMP'].le(maximum)
    return frame.loc[mask].copy()


def self_test():
    fixture = pd.DataFrame({
        'release': ['r'] * 4, 'AREA': ['0600003', '31080', '31080', '31080'],
        'OCC_CODE': ['a', 'a', 'b', 'c'], 'TOT_EMP': [10., 20., np.nan, 30.],
        'priority_score': [80., 70., np.nan, 60.], 'global_rank': [42., 60., np.nan, 90.],
        'missing_job_exposure': [False, False, True, False]})
    assert len(select_source(fixture, ['a', 'b'])) == 3
    assert len(select_source(fixture, ['a', 'b'], ['31080'])) == 2
    assert len(select_source(fixture, minimum=10, maximum=20)) == 2
    assert len(select_source(fixture, minimum=10, maximum=10)) == 1
    assert len(select_source(fixture)) == 4
    checks = []
    compare(checks, fixture, fixture.copy(), ['TOT_EMP', 'global_rank'], 'good fixture')
    assert all(c['status'] == 'PASS' for c in checks)
    # Synthetic serializer fixture only: not a browser export or UI evidence.
    serialized = fixture.to_csv(index=False).replace('False', 'false').replace('True', 'true')
    reread = pd.read_csv(StringIO(serialized), dtype='string', keep_default_na=False,
                         na_values=[''])
    checks = []
    compare(checks, fixture, reread,
            ['TOT_EMP', 'priority_score', 'global_rank', 'missing_job_exposure'], 'CSV fixture')
    assert all(c['status'] == 'PASS' for c in checks)
    checks = []
    compare(checks, fixture, fixture.iloc[:-1], ['global_rank'], 'dropped row')
    assert any(c['status'] == 'FAIL' for c in checks)
    corrupted = fixture.copy()
    corrupted.loc[0, 'global_rank'] = 1
    checks = []
    compare(checks, fixture, corrupted, ['global_rank'], 'changed rank')
    assert any(c['status'] == 'FAIL' for c in checks)
    corrupted = fixture.copy()
    corrupted.loc[0, 'AREA'] = '600003'
    checks = []
    compare(checks, fixture, corrupted, ['TOT_EMP'], 'lost leading zero')
    assert any(c['status'] == 'FAIL' for c in checks)
    print('PASS: hand-checked selection boundaries; good comparison; detects dropped row, changed rank, and lost leading zero.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--html', type=Path)
    parser.add_argument('--csv', type=Path, help='Actual CSV downloaded from the app')
    parser.add_argument('--occupation', action='append', default=[])
    parser.add_argument('--area', action='append', default=[])
    parser.add_argument('--employment-min', type=int)
    parser.add_argument('--employment-max', type=int)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.source or not args.html:
        parser.error('--source and --html are required unless --self-test is used')
    if any(v is not None and v < 0 for v in [args.employment_min, args.employment_max]):
        parser.error('Employment bounds must be nonnegative whole numbers')
    if (args.employment_min is not None and args.employment_max is not None
            and args.employment_min > args.employment_max):
        parser.error('Minimum exceeds maximum')
    source = pd.read_excel(args.source, sheet_name='cleaned_data',
                           dtype={c: 'string' for c in KEY})
    if not set(SOURCE).issubset(source.columns):
        raise ValueError('Workbook is missing required source fields')
    app, config = embedded(args.html)
    checks = []
    record(checks, 'Source: unique record keys', not source.duplicated(KEY).any(),
           {'duplicates': int(source.duplicated(KEY).sum())})
    raw_title = source['OCC_TITLE'].astype('string')
    source['OCC_TITLE'] = normalized_title(source)
    compare(checks, source, app, SOURCE, 'Workbook to embedded records')
    expected = select_source(source, args.occupation, args.area,
                             args.employment_min, args.employment_max)
    if args.csv:
        actual = pd.read_csv(args.csv, dtype='string', encoding='utf-8-sig',
                             keep_default_na=False, na_values=[''])
        compare(checks, expected, actual, SOURCE, 'Actual CSV to selected workbook')
        baseline = app.merge(expected[KEY], on=KEY, how='inner', validate='one_to_one')
        compare(checks, baseline, actual, [c for c in app.columns if c not in KEY],
                'Actual CSV preserves full embedded baseline')
    else:
        checks.append({'check': 'Actual CSV export', 'status': 'NOT VERIFIED',
                       'detail': 'No actual browser CSV supplied; source checks do not test the download.'})
    report = {
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'scope': 'Source reconciliation and optional actual-export comparison; browser UI is separate.',
        'inputs': {'source_file': args.source.name, 'source_sha256': sha(args.source),
                   'html_file': args.html.name, 'html_sha256': sha(args.html),
                   'csv_file': args.csv.name if args.csv else None,
                   'csv_sha256': sha(args.csv) if args.csv else None},
        'app_config': config,
        'selection': {'occupations': args.occupation, 'areas': args.area,
                      'minimum': args.employment_min, 'maximum': args.employment_max},
        'summary': {'source_rows': len(source), 'embedded_rows': len(app),
                    'expected_selected_rows': len(expected),
                    'scored_rows': int(app['score_status'].eq('Scored').sum()),
                    'unscored_rows': int(app['score_status'].ne('Scored').sum()),
                    'approved_title_normalizations': int((raw_title != source['OCC_TITLE']).sum()),
                    'missing_employment': int(source['TOT_EMP'].isna().sum())},
        'checks': checks}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + '\n', encoding='utf-8')
    print(text)
    return 1 if any(c['status'] == 'FAIL' for c in checks) else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(f'INPUT ERROR: {exc}', file=sys.stderr)
        sys.exit(2)
