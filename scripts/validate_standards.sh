#!/usr/bin/env bash
set -euo pipefail

BUNDLE_DIR="${1:?Usage: $0 <audit-empirical-bundle-dir>}"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "=== 1. Croissant 1.1 + RAI 1.0 Validation (isolated --no-project env) ==="
uv run --no-project --with mlcroissant python -c "
import mlcroissant as mlc
ds = mlc.Dataset(jsonld='${BUNDLE_DIR}/croissant_dataset.json')
print('mlcroissant loaded:', ds.metadata.name, '| distributions:', len(ds.metadata.distribution))
"

echo "=== 2. Croissant Tasks JSON-LD + SHACL Graph Parse (isolated --no-project env) ==="
uv run --no-project --with pyshacl --with rdflib python -c "
import rdflib
from pyshacl import validate
g = rdflib.Graph().parse('${BUNDLE_DIR}/croissant_tasks.json', format='json-ld')
print('croissant_tasks triples:', len(g))
shapes = rdflib.Graph().parse(data='''
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix crt: <http://mlcommons.org/croissant/tasks/> .
@prefix schema: <https://schema.org/> .
[] a sh:NodeShape ;
   sh:targetClass crt:TaskProblem ;
   sh:property [ sh:path schema:name ; sh:minCount 1 ] ;
   sh:property [ sh:path crt:input ; sh:minCount 1 ] ;
   sh:property [ sh:path crt:splitRule ; sh:minCount 1 ] ;
   sh:property [ sh:path crt:metrics ; sh:minCount 1 ] .
''', format='turtle')
conforms, _, results_text = validate(g, shacl_graph=shapes, inference='rdfs')
assert conforms, results_text
print('pyshacl conforms:', conforms)
"

echo "=== 3. EpiDoc TEI-XML Validation ==="
uv run --no-project --with lxml python -c "
from pathlib import Path
from lxml import etree
doc = etree.parse('${BUNDLE_DIR}/epidoc_sample.xml')
print('XML well-formed:', doc.getroot().tag)
rng_path = Path('${ROOT_DIR}/schemas/tei-epidoc.rng')
if rng_path.is_file():
    rng = etree.RelaxNG(etree.parse(str(rng_path)))
    rng.assertValid(doc)
    print('RelaxNG tei-epidoc.rng valid: True')
else:
    print('RelaxNG tei-epidoc.rng: NOT VERIFIED (schema file absent)')
"
