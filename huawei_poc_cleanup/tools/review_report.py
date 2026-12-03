#!/usr/bin/env python3
"""Read a local plan/report and show a summary. No SDK and no network."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(data):
    resources=data.get('resources',[])
    return {'sample_only':bool(data.get('sample_only')), 'created_at':data.get('created_at'),
            'resource_count':len(resources),'resources_by_kind':dict(sorted(Counter(r['kind'] for r in resources).items())),
            'unverified_queries':len(data.get('errors',[])),
            'execution_failures':len(data.get('execution_failures',[])),
            'subscriptions_listed':len(data.get('billing',{}).get('subscriptions',[])),
            'rms_unmatched':len(data.get('reconciliation',{}).get('rms_unmatched',[])),
            'billing_unmatched':len(data.get('reconciliation',{}).get('billing_unmatched',[])),
            'zero_cost_certified':data.get('zero_cost_certified',False),
            'known_coverage_gaps':data.get('known_coverage_gaps',[])}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('file');args=p.parse_args()
    data=json.loads(Path(args.file).read_text(encoding='utf-8'))
    print(json.dumps(summarize(data),indent=2,ensure_ascii=False))

if __name__=='__main__':main()
