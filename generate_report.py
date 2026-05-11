import xml.etree.ElementTree as ET
from datetime import datetime

ns_atom = 'http://www.w3.org/2005/Atom'
ns_os   = 'http://a9.com/-/spec/opensearch/1.1/'

def parse_feed(filepath):
    with open(filepath, 'r') as f:
        data = f.read()
    root = ET.fromstring(data)
    total = root.find(f'{{{ns_os}}}totalResults')
    entries = root.findall(f'{{{ns_atom}}}entry')
    return total.text if total is not None else "?", entries

def entry_to_dict(entry):
    title     = entry.find(f'{{{ns_atom}}}title').text.strip().replace('\n', ' ')
    published = entry.find(f'{{{ns_atom}}}published').text.strip()
    link      = entry.find(f'{{{ns_atom}}}id').text.strip()
    summary   = entry.find(f'{{{ns_atom}}}summary').text.strip().replace('\n', ' ')[:500]
    all_auth  = entry.findall(f'{{{ns_atom}}}author')
    authors   = [a.find(f'{{{ns_atom}}}name').text for a in all_auth]
    cats      = [c.get('term') for c in entry.findall(f'{{{ns_atom}}}category')]
    return {
        'title': title,
        'published': published,
        'year': published[:4],
        'link': link,
        'summary': summary,
        'authors': authors,
        'categories': cats
    }

# Load both feeds
t1, e1 = parse_feed('/root/Hermes-Agent/arxiv_pp_fe.xml')
t2, e2 = parse_feed('/root/Hermes-Agent/arxiv_ai_fep.xml')

all_entries = [entry_to_dict(e) for e in e1] + [entry_to_dict(e) for e in e2]

# Deduplicate by URL
seen = set()
unique = []
for e in all_entries:
    if e['link'] not in seen:
        seen.add(e['link'])
        unique.append(e)

# Filter to 2024-2025 (+ 2026 bonus)
recent = [e for e in unique if e['year'] in ('2024', '2025', '2026')]
recent.sort(key=lambda x: x['published'], reverse=True)

# All entries sorted
all_sorted = sorted(unique, key=lambda x: x['published'], reverse=True)

lines = []
lines.append("# arXiv Search Report: Predictive Processing & Free Energy Principle")
lines.append(f"\n**Generated**: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
lines.append(f"\n**Queries run**:")
lines.append(f"- `abs:\"predictive processing\" AND abs:\"free energy\"` — Total results on arXiv: **{t1}**")
lines.append(f"- `abs:\"active inference\" AND abs:\"free energy principle\"` — Total results on arXiv: **{t2}**")
lines.append(f"\n**Papers retrieved (combined, deduplicated)**: {len(unique)}")
lines.append(f"**Papers from 2024–2026**: {len(recent)}")
lines.append("")

lines.append("---\n")
lines.append("## 🔬 Recent Papers (2024–2026)\n")

for i, e in enumerate(recent, 1):
    author_str = ", ".join(e['authors'][:4])
    if len(e['authors']) > 4:
        author_str += f" et al. (+{len(e['authors'])-4} more)"
    lines.append(f"### [{i}] {e['title']}")
    lines.append(f"- **Published**: {e['published'][:10]}")
    lines.append(f"- **Authors**: {author_str}")
    lines.append(f"- **Categories**: {', '.join(e['categories'])}")
    lines.append(f"- **URL**: {e['link']}")
    lines.append(f"- **Abstract**: {e['summary']}...")
    lines.append("")

lines.append("---\n")
lines.append("## 📚 All Retrieved Papers (Full List)\n")

for i, e in enumerate(all_sorted, 1):
    author_str = ", ".join(e['authors'][:3])
    lines.append(f"**[{i}]** [{e['title']}]({e['link']})  ")
    lines.append(f"*{author_str}{'...' if len(e['authors'])>3 else ''}* | {e['published'][:10]} | {', '.join(e['categories'])}")
    lines.append("")

report = "\n".join(lines)
with open('/root/Hermes-Agent/arxiv_predictive_processing_report.md', 'w') as f:
    f.write(report)

print(f"Report written. Recent papers (2024-2026): {len(recent)}, Total unique: {len(unique)}")
for e in recent:
    print(f"  [{e['year']}] {e['title']}")

