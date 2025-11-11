# build_network.py
# --------------------------------------------
# Creates data/author_network.json from data_scopus.csv
# Works even if your CSV uses different header names.
# --------------------------------------------

import os, json, itertools
from collections import defaultdict, Counter

import pandas as pd

CSV_PATH = "data_scopus.csv"
OUT_DIR = "data"
OUT_PATH = os.path.join(OUT_DIR, "author_network.json")

# ---- utils -------------------------------------------------------------

def pick_column(df, candidates, contains_any=None):
    """
    Try exact name match (case-insensitive), then fuzzy 'contains' search.
    candidates: list of preferred exact names (any case)
    contains_any: list of substrings to look for in lower-cased headers
    returns: the actual DataFrame column name (case preserved) or None
    """
    cols = list(df.columns)
    lower_map = {c.lower(): c for c in cols}

    # 1) exact (case-insensitive)
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]

    # 2) fuzzy contains
    if contains_any:
        for c in cols:
            lc = c.lower()
            if any(sub in lc for sub in contains_any):
                return c

    return None


def split_authors(s):
    """Split author cell into names. Handles ';' or ',' with a simple heuristic."""
    if pd.isna(s):
        return []
    s = str(s).strip()
    if not s:
        return []
    # Prefer ';' if present (Scopus often uses ;)
    if ";" in s:
        parts = [p.strip() for p in s.split(";")]
    else:
        # Replace ' and ' with ',' then split by ','
        s2 = s.replace(" and ", ",")
        parts = [p.strip() for p in s2.split(",")]
    # remove empties
    parts = [p for p in parts if p]
    return parts


# ---- load data ---------------------------------------------------------

if not os.path.exists(CSV_PATH):
    raise FileNotFoundError(f"Couldn't find {CSV_PATH}. Make sure it sits in the same folder as build_network.py")

df = pd.read_csv(CSV_PATH, low_memory=False)

# Try to detect typical Scopus headers
authors_col = pick_column(
    df,
    candidates=["Authors", "Author(s)", "Author Names", "Author(s) Name", "Authors Name"],
    contains_any=["author"]
)

affil_col = pick_column(
    df,
    candidates=["Affiliation Country", "Affiliation Countries", "Country", "Affiliations", "Affiliation"],
    contains_any=["affil", "country"]
)

year_col = pick_column(
    df,
    candidates=["Year", "Publication Year", "Cover Date Year"],
    contains_any=["year"]
)

print("---- Column detection ----")
print(f"Authors column  : {authors_col}")
print(f"Affiliation col : {affil_col}")
print(f"Year column     : {year_col}")
print("--------------------------")

missing = [name for name, val in [("authors", authors_col), ("affiliation/country", affil_col)] if val is None]
if missing:
    print("\n⚠️  I couldn't detect these required columns:", ", ".join(missing))
    print("Here are your CSV headers — pick the right ones and set them manually at the top:")
    print(", ".join(df.columns))
    raise SystemExit(1)

# ---- clean & build graph ----------------------------------------------

# Drop rows missing either authors or affiliation/country
df_clean = df.dropna(subset=[authors_col, affil_col]).copy()

# Build coauthor edges (undirected, weighted by number of shared papers)
edge_weights = Counter()

# We'll also collect author -> country tallies
author_country_counts = defaultdict(Counter)

for _, row in df_clean.iterrows():
    authors = split_authors(row[authors_col])
    if not authors:
        continue

    # Country: take first token if multiple; take last part after comma for cases like "Dept, USA"
    raw_country = str(row[affil_col]).strip()
    country_simple = raw_country.split(";")[0].split(",")[-1].strip() if raw_country else "Unknown"

    # Count affiliation per author
    for a in authors:
        author_country_counts[a][country_simple] += 1

    # Edges from this paper
    uniq = sorted(set(authors))
    for a, b in itertools.combinations(uniq, 2):
        edge = (a, b) if a < b else (b, a)
        edge_weights[edge] += 1

# Final author -> best country
author_country = {a: cnt.most_common(1)[0][0] if cnt else "Unknown"
                  for a, cnt in author_country_counts.items()}

# Neighbor sets for degree
neighbors = defaultdict(set)
for (a, b), w in edge_weights.items():
    neighbors[a].add(b)
    neighbors[b].add(a)

all_authors = set(author_country.keys()) | set(neighbors.keys())
degrees = {a: len(neighbors.get(a, set())) for a in all_authors}

# Top-10 countries by number of authors
country_counts = Counter(author_country.get(a, "Unknown") for a in all_authors)
top10 = {c for c, _ in country_counts.most_common(10)}

# Build nodes and links
nodes = []
for a in sorted(all_authors):
    c = author_country.get(a, "Unknown")
    nodes.append({
        "id": a,
        "name": a,
        "country": c if c in top10 else "Other",
        "raw_country": c,
        "degree": degrees.get(a, 0)
    })

links = [{"source": a, "target": b, "weight": w} for (a, b), w in edge_weights.items()]

graph = {"nodes": nodes, "links": links}

# ---- save --------------------------------------------------------------

os.makedirs(OUT_DIR, exist_ok=True)
with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(graph, f, indent=2, ensure_ascii=False)

print(f"\n✅ Done! Created {OUT_PATH}")
print(f"   Nodes: {len(nodes)} | Links: {len(links)}")

