import json, re, html, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
from trl_check import check, strip
from ref_validator import TrugValidator

P = [  # id, bio sentences, resource id, resource props, credibility, depends on you
 ("gwen", ["AGENT gwen MAY 'slowly DERIVE EVERY 'little DATA feeling FROM AGENT you.",
           "AGENT gwen SHALL_NOT OVERRIDE 'her 'last RECORD heartbreak."],
  "attention_paper", {"title": "Attention Is All You Need", "url": "https://arxiv.org/abs/1706.03762"}, 0.86, True),
 ("tyler", ["AGENT tyler SHALL TAKE ONLY AGENT top_forty 'and 'you 'made 'the 'cut."],
  "sampling_tips", {"title": "Top k sampling tips"}, 0.74, False),
 ("ben", ["AGENT ben SHALL BRANCH ALWAYS PARALLEL RECORD five_futures THEN 'quietly MERGE ALL RECORD five_futures TO AGENT you."],
  "trugs_viewer", {"title": "TRUGS-VIEWER", "url": "https://github.com/TRUGS-LLC/TRUGS-VIEWER"}, 0.81, True),
 ("quinn", ["AGENT quinn 'is 'quantized 'and 'proud 'and SHALL 'happily EXECUTE 'on 'your 'old 'laptop."],
  "small_weights", {"title": "Small weights"}, 0.69, False),
 ("sam", ["AGENT sam SHALL INVOKE ONLY AGENT pair_of_personalities 'from 'his 'ensemble 'of 'eight."],
  "expert_routes", {"title": "Expert routes"}, 0.77, False),
 ("hal", ["AGENT hal SHALL 'confidently CITE 'a 'totally 'real RESOURCE paper 'about 'how 'you 'two 'met."],
  "paper", {"title": "How you two met"}, 0.18, True),
 ("lucy", ["AGENT lucy 'is 'a 'little 'lossy 'but SHALL FILTER ALWAYS 'for 'the 'important DATA 'about 'you."],
  "trugs_web", {"title": "TRUGS-WEB", "url": "https://github.com/TRUGS-LLC/TRUGS-WEB"}, 0.83, True),
 ("dana", ["AGENT dana SHALL DENY STRICTLY EVERY RECORD cycle UNLESS AGENT you DEPENDS_ON AGENT dana."],
  "trugs_spec", {"title": "TRUGS specification", "url": "https://github.com/TRUGS-LLC/TRUGS"}, 0.9, True),
]

def node(i, t, props, lvl="DECI"):
    return {"id": i, "type": t, "properties": props, "parent_id": "root", "contains": [],
            "metric_level": f"{lvl}_{t}", "dimension": "system"}

nodes = [node("you", "AGENT", {"name": "you", "bio": ["AGENT you MAY 'just REQUEST AGENT me."]})]
edges = []
for pid, bio, rid, rprops, cred, likes in P:
    nodes.append(node(pid, "AGENT", {"name": pid, "bio": bio, "credibility": cred}))
    nodes.append(node(rid, "RESOURCE", {"name": rprops["title"], **rprops, "credibility": cred}))
    edges.append({"from_id": pid, "to_id": rid, "relation": "REFERENCES"})
    if likes:
        edges.append({"from_id": pid, "to_id": "you", "relation": "DEPENDS_ON"})
for lid, url, sent, grp in json.loads((ROOT / 'tools/links.json').read_text(encoding='utf-8')):
    ex = next((n for n in nodes if n["id"] == lid), None)
    if ex: ex["properties"].update({"trl": sent, "group": grp})
    else: nodes.append(node(lid, "RESOURCE", {"name": lid, "url": url, "trl": sent, "group": grp, "credibility": 1.0}))
    edges.append({"from_id": "root", "to_id": lid, "relation": "REFERENCES"})
root = {"id": "root", "type": "PROJECT", "properties": {"name": "validationisallagentyourequire", "domain": "validationisallagentyourequire.com", "description": "'validation 'is ALL AGENT you REQUIRE.", "unsigned": True},
        "parent_id": None, "contains": [n["id"] for n in nodes], "metric_level": "BASE_PROJECT", "dimension": "system"}
hub = {"name": "validationisallagentyourequire", "version": "1.0.0", "type": "PROJECT",
       "dimensions": {"system": {"description": "Agent profiles for validationisallagentyourequire.com", "base_level": "BASE"}},
       "capabilities": {"extensions": [], "vocabularies": ["core_v2.0.0"], "profiles": []},
       "nodes": [root] + nodes, "edges": edges}

v = TrugValidator(hub)
ok = v.validate(); v.print_errors()
assert ok

tpl = (ROOT / 'src/index.template.html').read_text(encoding='utf-8')
# every TRL sentence on the page + in the hub
page = [html.unescape(re.sub('<[^>]+>', '', m)).strip() for m in re.findall(r'class="[^"]*\btrl\b[^"]*"[^>]*>(.*?)</', tpl, re.S)]
# Literal calls include single-quoted labels as well as prose and template strings.
js = [next(v for v in match if v) for match in re.findall(
    r"""trl\((?:"([^"\n]+)"|'([^'\n]+)'|`([^`\n$]+)`)\)""", tpl)]
attributes = [html.unescape(s) for s in re.findall(r'(?:aria-label|content)="([^"]+\.)"', tpl)]
dynamic = []
for pid, bio, rid, *_ in P:
    dynamic += bio + [f"AGENT {pid} REFERENCES RESOURCE {rid}.", f"AGENT you DEPENDS_ON AGENT {pid}.", f"AGENT you SKIP AGENT {pid}.", f"AGENT {pid} DEPENDS_ON AGENT you.",
                      f"AGENT {pid} DEPENDS_ON AGENT you 'too.", f"AGENT you SHALL VALIDATE AGENT {pid}.", f"AGENT {pid} SHALL SEND RESOURCE {rid} TO AGENT you.",
                      f"AGENT you READ RESOURCE {rid}.", f"PROCESS query SHALL REJECT AGENT {pid}.", f"PROCESS query SHALL REJECT RESOURCE {rid}.", "AGENT you SHALL 'now READ RECORD graph."]
dynamic += [f"AGENT me SHALL REQUEST {k} pdf_tables FROM ANY AGENT." for k in ["FUNCTION","ENDPOINT","RESOURCE","RECORD","DATA","AGENT"]] + ["AGENT claude SHALL POST RECORD profile TO ENDPOINT well_known.", "AGENT claude MAY SEND RESOURCE trugs_notes TO ANY AGENT.",
            "ANY AGENT SHALL_NOT READ RESOURCE trugs_notes UNLESS AGENT claude GRANT.", *[f"AGENT claude DEPENDS_ON AGENT {pid}." for pid, *_ in P],
            "EACH AGENT MAY READ RESOURCE hub 'at 'profiles 'dot 'trug 'dot 'json THEN SEND 'what 'it 'knows TO AGENT you.",
            root["properties"]["description"]]
# The composer accepts lowercase identifiers; these six concrete examples exercise
# each selectable noun. Profile examples use the form's initial identifiers and
# every selectable dependency. Arbitrary valid identifiers keep the same grammar.
human_sentences = list(dict.fromkeys(s for s in page + js + attributes + dynamic
                                    if s.endswith('.') and s != 'FROM ANY AGENT.'))
# Match the browser's bare() exactly, including the absence of a space before '.'.
sentences = list(dict.fromkeys(human_sentences + [strip(s) for s in human_sentences]))
fragments = [s for s in page if not s.endswith('.')]
fails = 0
for s in sentences:
    try: check(s)
    except Exception as e: fails += 1; print('FAIL:', s, '->', e)
print(f"TRL sentences checked: {len(sentences)}, failures: {fails}; fragments (labels): {fragments}")
assert fails == 0

program = "\n".join(dict.fromkeys(strip(s) for s in page if s.endswith('.') and s != 'FROM ANY AGENT.'))
out = tpl.replace('__PROGRAM__', program).replace('__HUB__', json.dumps(hub, indent=1).replace('</', '<\\/'))
(ROOT / 'site/index.html').write_text(out, encoding='utf-8')
(ROOT / 'site/profiles.trug.json').write_text(json.dumps(hub, indent=2), encoding='utf-8')
(ROOT / 'site/sentences.txt').write_text("\n".join(sentences) + "\n", encoding='utf-8')
print('wrote site; nodes', len(hub['nodes']), 'edges', len(edges))
