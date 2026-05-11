import xml.etree.ElementTree as ET

with open('/root/Hermes-Agent/arxiv_pp_fe.xml', 'r') as f:
    data = f.read()

root = ET.fromstring(data)
ns_atom = 'http://www.w3.org/2005/Atom'
ns_arxiv = 'http://arxiv.org/schemas/atom'
ns_os = 'http://a9.com/-/spec/opensearch/1.1/'

total = root.find(f'{{{ns_os}}}totalResults')
print(f'Total results matching query: {total.text if total is not None else "?"}')
print('='*90)

entries = root.findall(f'{{{ns_atom}}}entry')
print(f'Results in this page: {len(entries)}')
print('='*90)

for i, entry in enumerate(entries, 1):
    title = entry.find(f'{{{ns_atom}}}title').text.strip()
    published = entry.find(f'{{{ns_atom}}}published').text.strip()
    link = entry.find(f'{{{ns_atom}}}id').text.strip()
    summary = entry.find(f'{{{ns_atom}}}summary').text.strip()[:350]
    authors = [a.find(f'{{{ns_atom}}}name').text for a in entry.findall(f'{{{ns_atom}}}author')][:4]
    cats = [c.get('term') for c in entry.findall(f'{{{ns_atom}}}category')]
    year = published[:4]
    print(f'[{i}] {title}')
    print(f'    Authors  : {", ".join(authors)}{"..." if len(entry.findall(f"{{{ns_atom}}}author")) > 4 else ""}')
    print(f'    Published: {published}  ({year})')
    print(f'    Categories: {", ".join(cats)}')
    print(f'    URL      : {link}')
    print(f'    Abstract : {summary}...')
    print()

